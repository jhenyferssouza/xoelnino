"""Local academic assistance queue; no actual dispatch, personal records or reservations."""
import os, json, sqlite3, hashlib, secrets
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field, model_validator
from . import catalog as c
from .models import TerritorialContext, UserProfile

FLAGS={**c.FLAGS,"real_dispatch_performed":False,"reservation_created":False,
       "priority_is_medical_triage":False}
router=APIRouter(prefix="/safe-places",tags=["Academic assistance"])
token_header=APIKeyHeader(name="X-Simulation-Token",auto_error=False)

def authorize(token: str | None=Security(token_header)):
    expected=os.environ.get("SAFE_PLACES_SIMULATION_TOKEN","")
    if len(expected)<32: raise HTTPException(503,"Token local nao configurado")
    if not token or not secrets.compare_digest(token.encode(),expected.encode()):
        raise HTTPException(401,"Token local invalido")

def now(): return datetime.now(timezone.utc).isoformat()
def canonical(obj): return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"))
def digest(obj): return hashlib.sha256(canonical(obj).encode()).hexdigest()

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")
    environment: Literal["simulation"]

class HelpRequest(Strict):
    client_request_id: UUID
    territorial_report: TerritorialContext
    profile: UserProfile
    urgency: Literal["low","medium","high"]
    reason: Literal["mobility_support","no_demonstrative_path","transport_support","other_simulated_need"]

class Transition(Strict):
    expected_version: int=Field(ge=1)
    status: Literal["in_progress","completed","cancelled"]

class OperationalUpdate(Strict):
    expected_version: int=Field(ge=0)
    available: bool=Field(strict=True)
    capacity: int=Field(ge=0,le=100000,strict=True)
    occupancy: int=Field(ge=0,le=100000,strict=True)
    @model_validator(mode="after")
    def valid_occupancy(self):
        if self.occupancy>self.capacity: raise ValueError("Ocupacao excede capacidade")
        return self

class GuidanceRequest(Strict):
    profile: UserProfile
    recommendation_status: Literal["demonstrative_paths_only","route_profile_not_supported","origin_required",
        "profile_incomplete","origin_inside_restriction","no_origin_approach","no_demonstrative_alternative"]

@contextmanager
def db():
    raw=os.environ.get("SAFE_PLACES_HELP_DB")
    if not raw: raise HTTPException(503,"SQLite local nao configurado")
    path=Path(raw)
    if not path.is_absolute(): raise HTTPException(503,"Caminho SQLite deve ser absoluto")
    # Prevent runtime data from being written under the repository.
    root=Path(__file__).resolve().parents[2]
    if path.resolve().is_relative_to(root): raise HTTPException(503,"SQLite deve ficar fora do repositorio")
    conn=None
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        conn=sqlite3.connect(path,timeout=10)
        conn.row_factory=sqlite3.Row
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS help_requests(
            id TEXT PRIMARY KEY, client_id TEXT UNIQUE NOT NULL, payload_hash TEXT NOT NULL,
            event_id TEXT NOT NULL, profile TEXT NOT NULL, urgency TEXT NOT NULL, reason TEXT NOT NULL,
            priority INTEGER NOT NULL, priority_reasons TEXT NOT NULL,
            status TEXT NOT NULL, version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS status_overrides(
            candidate_id TEXT PRIMARY KEY, fixture_hash TEXT NOT NULL,
            available INTEGER NOT NULL, capacity INTEGER NOT NULL, occupancy INTEGER NOT NULL,
            version INTEGER NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(
            seq INTEGER PRIMARY KEY AUTOINCREMENT, entity_id TEXT NOT NULL, action TEXT NOT NULL,
            payload TEXT NOT NULL, created_at TEXT NOT NULL);
        """)
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except (sqlite3.Error,OSError) as e:
        if conn: conn.rollback()
        raise HTTPException(503,"Persistencia demonstrativa indisponivel") from e
    except Exception:
        if conn: conn.rollback()
        raise
    finally:
        if conn: conn.close()

def audit(conn,entity,action,payload):
    conn.execute("INSERT INTO audit(entity_id,action,payload,created_at) VALUES(?,?,?,?)",
                 (entity,action,canonical(payload),now()))

def check_event(r):
    try: cfg,areas=c.load_atlas()
    except (OSError,ValueError,KeyError,TypeError) as e:
        raise HTTPException(503,"Atlas indisponivel") from e
    if (r.station_id!=cfg["station_id"] or any(r.scenario.get(k)!=cfg[k] for k in
        ("station_id","scenario_id","atlas_sha256","environment")) or not set(r.selected_area_ids)<=set(areas)):
        raise HTTPException(422,"Evento territorial incompativel")

def priority(profile,urgency):
    points={"low":10,"medium":30,"high":60}[urgency]
    reasons=[f"urgency_self_reported_{urgency}"]
    if profile.mobility in ("reduced","wheelchair","assisted"):
        points+=25; reasons.append("mobility_support")
    if profile.needs_accessible_destination is True:
        points+=10; reasons.append("accessible_destination_requested")
    return points,reasons

def public(row):
    d=dict(row)
    for k in ("payload_hash","client_id"): d.pop(k)
    for k in ("profile","priority_reasons"): d[k]=json.loads(d[k])
    return {**d,**FLAGS}

@router.post("/help-requests",dependencies=[Depends(authorize)],status_code=201)
def create_help(req:HelpRequest):
    check_event(req.territorial_report)
    event=req.territorial_report.event_id
    profile=req.profile.model_dump()
    # No coordinates, names, telephone, addresses, or full forecast persisted.
    signature=digest({"event_id":event,"station_id":req.territorial_report.station_id,
        "issued_at":req.territorial_report.issued_at.isoformat(),"selected_area_ids":sorted(req.territorial_report.selected_area_ids),
        "profile":profile,"urgency":req.urgency,"reason":req.reason})
    score,reasons=priority(req.profile,req.urgency)
    with db() as conn:
        old=conn.execute("SELECT * FROM help_requests WHERE client_id=?",(str(req.client_request_id),)).fetchone()
        if old:
            if old["payload_hash"]!=signature: raise HTTPException(409,"Chave de idempotencia reutilizada com outros dados")
            return {**public(old),"idempotent_replay":True}
        protocol=str(uuid4()); stamp=now()
        conn.execute("INSERT INTO help_requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (protocol,str(req.client_request_id),signature,event,canonical(profile),req.urgency,req.reason,
             score,canonical(reasons),"pending",1,stamp,stamp))
        audit(conn,protocol,"created",{"priority":score,"status":"pending"})
        row=conn.execute("SELECT * FROM help_requests WHERE id=?",(protocol,)).fetchone()
        return {**public(row),"idempotent_replay":False}

@router.get("/help-requests",dependencies=[Depends(authorize)])
def list_help(event_id:str|None=None,status:Literal["pending","in_progress","completed","cancelled"]|None=None,
              limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0)):
    clauses=[]; args=[]
    if event_id is not None: clauses.append("event_id=?"); args.append(event_id)
    if status is not None: clauses.append("status=?"); args.append(status)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    with db() as conn:
        count=conn.execute("SELECT count(*) FROM help_requests"+where,args).fetchone()[0]
        rows=conn.execute("SELECT * FROM help_requests"+where+
            " ORDER BY priority DESC, created_at ASC, id ASC LIMIT ? OFFSET ?",args+[limit,offset]).fetchall()
        return {**FLAGS,"total":count,"limit":limit,"offset":offset,"requests":[public(x) for x in rows]}

@router.get("/help-requests/{request_id}",dependencies=[Depends(authorize)])
def get_help(request_id:UUID):
    with db() as conn:
        row=conn.execute("SELECT * FROM help_requests WHERE id=?",(str(request_id),)).fetchone()
        if not row: raise HTTPException(404,"Protocolo inexistente")
        events=conn.execute("SELECT action,payload,created_at FROM audit WHERE entity_id=? ORDER BY seq",(str(request_id),)).fetchall()
        return {**public(row),"history":[{**dict(x),"payload":json.loads(x["payload"])} for x in events]}

@router.patch("/help-requests/{request_id}",dependencies=[Depends(authorize)])
def change_help(request_id:UUID,req:Transition):
    allowed={"pending":{"in_progress","cancelled"},"in_progress":{"completed","cancelled"},
             "completed":set(),"cancelled":set()}
    with db() as conn:
        row=conn.execute("SELECT * FROM help_requests WHERE id=?",(str(request_id),)).fetchone()
        if not row: raise HTTPException(404,"Protocolo inexistente")
        if row["version"]!=req.expected_version or req.status not in allowed[row["status"]]:
            raise HTTPException(409,"Versao ou transicao invalida")
        conn.execute("UPDATE help_requests SET status=?,version=version+1,updated_at=? WHERE id=?",
                     (req.status,now(),str(request_id)))
        audit(conn,str(request_id),"transition",{"from":row["status"],"to":req.status})
        return public(conn.execute("SELECT * FROM help_requests WHERE id=?",(str(request_id),)).fetchone())

def effective_rows(conn,sim):
    h=digest(sim)
    rows={cid:{**row,"status_version":0} for cid,row in sim.items()}
    for o in conn.execute("SELECT * FROM status_overrides"):
        if o["fixture_hash"]!=h or o["candidate_id"] not in rows:
            raise HTTPException(503,"Overrides pertencem a outra base; use novo SQLite")
        if not 0<=o["occupancy"]<=o["capacity"] or o["available"] not in (0,1):
            raise HTTPException(503,"Override operacional invalido")
        rows[o["candidate_id"]].update(available=bool(o["available"]),capacity=o["capacity"],
            occupancy=o["occupancy"],status_version=o["version"])
    return rows

def effective_simulation(sim):
    if not os.environ.get("SAFE_PLACES_HELP_DB"):
        return sim
    with db() as conn: return effective_rows(conn,sim)

def baseline():
    # Reuse exactly the validated routing bundle, never change its cached fixture.
    from .recommendation import bundle
    return bundle()[2]

@router.get("/operational-status",dependencies=[Depends(authorize)])
def operational_status():
    sim=baseline()
    with db() as conn:
        rows=effective_rows(conn,sim)
        return {**FLAGS,"operational_data_source":"synthetic_fixture_with_local_overrides",
            "effective_snapshot_sha256":digest(rows),"records":list(rows.values())}

@router.patch("/shelters/{candidate_id}/status",dependencies=[Depends(authorize)])
def change_operational(candidate_id:str,req:OperationalUpdate):
    sim=baseline()
    if candidate_id not in sim: raise HTTPException(404,"Candidato inexistente")
    with db() as conn:
        rows=effective_rows(conn,sim)
        if rows[candidate_id]["status_version"]!=req.expected_version:
            raise HTTPException(409,"Versao operacional desatualizada")
        version=req.expected_version+1
        conn.execute("""INSERT INTO status_overrides VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(candidate_id) DO UPDATE SET fixture_hash=excluded.fixture_hash,
            available=excluded.available,capacity=excluded.capacity,occupancy=excluded.occupancy,
            version=excluded.version,updated_at=excluded.updated_at""",
            (candidate_id,digest(sim),int(req.available),req.capacity,req.occupancy,version,now()))
        audit(conn,candidate_id,"simulated_status_updated",
            {"before":rows[candidate_id],"after":req.model_dump(),"version":version})
        updated=effective_rows(conn,sim)
        return {**FLAGS,"record":updated[candidate_id],"effective_snapshot_sha256":digest(updated)}

@router.post("/guidance",dependencies=[Depends(authorize)])
def guidance(req:GuidanceRequest):
    p=req.profile
    items=["Documentos e contatos essenciais","Medicamentos de uso habitual e receitas",
           "Agua potavel e itens basicos de higiene","Telefone e carregador"]
    access=["Siga orientacoes oficiais da Defesa Civil; nao use este prototipo para decidir um trajeto.",
            "Nao atravesse areas alagadas; nao atrase a busca de protecao para recolher objetos."]
    if p.mobility in ("reduced","wheelchair","assisted") or p.needs_accessible_destination is True:
        items+=["Dispositivos de apoio de uso habitual e seus acessorios"]
        access+=["Solicite apoio oficial e confirme transporte, acessos e destino acessiveis."]
    if p.pets_count:
        items+=["Guia ou caixa de transporte, agua e itens essenciais do animal"]
        access+=["Confirme com a autoridade responsavel as condicoes de acolhimento de animais."]
    if p.pets_count is None or p.needs_accessible_destination is None or p.mobility=="unknown":
        access+=["Perfil incompleto: confirme as necessidades antes de qualquer planejamento."]
    return {**FLAGS,"recommendation_status":req.recommendation_status,"items":items,"guidance":access,
        "offer_simulated_help_request":req.recommendation_status in
        ("route_profile_not_supported","origin_inside_restriction","no_origin_approach","no_demonstrative_alternative"),
        "automatic_help_request_created":False,"limitations":["Orientacoes gerais; sem despacho ou rota real.",
            "Em emergencia real, procure os canais oficiais de socorro."]}
