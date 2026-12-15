# -*- coding: utf-8 -*-
"""
Xô El Niño — API REST (FastAPI) desacoplada do Streamlit
Executar (dentro de enchentes_mvp): uvicorn api:app --port 8000
"""
import hashlib
import hmac
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Union

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agentes.telegram_notifier import send_telegram_alert
from simulacao import (
    CLOSURE_CARE,
    CSS,
    ENCERRADO,
    FREQ_LIMIT,
    RESCUE_STATUS_ORDER,
    RIVERS,
    RIVERS_BY_ID,
    SCN_COLOR,
    SEED_VISIBLE,
    STATE_FILE,
    URG,
    VIATURAS_DISPONIVEIS,
    VUL_PTS,
    agent1,
    agent2,
    agent3,
    agent4,
    agent5,
    build_chart,
    build_consolidated_input,
    get_comm_agent,
    load_state,
    log_river,
    maps_route_url,
    preset_values,
    q_label,
    q_score,
    ruler_html,
    salvar_comm_agent,
    save_state,
    sync_simulation_to_river,
)

WEB_DIR = BASE_DIR / "web"

_AUTH_HASH = hashlib.sha256(
    os.getenv("COAH_AUTH_PASSWORD", "1234").encode("utf-8")
).hexdigest()

app = FastAPI(title="Xô El Niño — API Operacional", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AuthorizePayload(BaseModel):
    password: str


class ScenarioPayload(BaseModel):
    scn: str


class SimulationPayload(BaseModel):
    level: Optional[float] = None
    rate: Optional[float] = None
    fail: Optional[bool] = None
    receding: Optional[bool] = None


class SensorFailPayload(BaseModel):
    fail: bool


class RescueRequestPayload(BaseModel):
    local: str
    urgencia: str
    pessoas: int = 1
    vulnerabilidades: List[str] = []


class DraftEditPayload(BaseModel):
    scn: str
    draft: Union[dict, str]


class DispatchPayload(BaseModel):
    viatura: str


_SNAPSHOT_CACHE = {"version": None, "payload": None}


def build_snapshot(force: bool = False):
    state = load_state()
    cur_ver = state.get("version", 1)

    if not force and _SNAPSHOT_CACHE["version"] == cur_ver and _SNAPSHOT_CACHE["payload"] is not None:
        return _SNAPSHOT_CACHE["payload"]

    rivers_out = []

    for river in RIVERS:
        rid = river["id"]
        rs = state["rivers"][rid]
        scn = rs["scn"]

        a1 = agent1(river, state)
        a2 = agent2(river, state)
        a3 = agent3(river, state)
        a4 = agent4(river, state)
        a5 = agent5(river, scn, rs["authorized"], state)

        a4_out = dict(a4)
        a4_out["maps_url"] = maps_route_url(a4)

        chart_json = None
        try:
            fig = build_chart(river, state, height=320)
            if fig is not None and hasattr(fig, "to_json"):
                chart_json = fig.to_json()
        except Exception:
            chart_json = None

        try:
            ruler = ruler_html(river, a1["level"])
        except Exception:
            ruler = ""

        visible_q = [r for r in rs.get("queue", []) if not r.get("seed") or scn in SEED_VISIBLE]
        ordered_q = sorted(
            visible_q,
            key=lambda r: (RESCUE_STATUS_ORDER.get(r.get("status", "Pendente"), 0), -q_score(r)),
        )
        queue_out = []
        for idx, item in enumerate(ordered_q, start=1):
            sc = q_score(item)
            lab, pcol = q_label(sc)
            queue_out.append({
                **item,
                "rank": idx,
                "score": sc,
                "prio_label": lab,
                "prio_color": pcol,
                "status": item.get("status", "Pendente"),
            })

        comm = get_comm_agent(state)
        event_id = rs.get("alert_id") or f"EVT-{rid.upper()}"
        comm.audit_log = [r for r in getattr(comm, "audit_log", []) if not isinstance(r, str)]
        try:
            raw_rep = comm.generate_civil_defense_report(event_id)
        except Exception:
            raw_rep = {}

        audit_report = {
            "event_id": event_id,
            "total_processed": raw_rep.get("total_processed", raw_rep.get("total_records", 0)),
            "sent_count": raw_rep.get("sent_count", raw_rep.get("dispatched_count", 0)),
            "pending_human_review": raw_rep.get("pending_human_review", raw_rep.get("retained_count", 0)),
            "suppressed_by_anti_fatigue": raw_rep.get("suppressed_by_anti_fatigue", raw_rep.get("suppressed_count", 0)),
            "audit_hashes": raw_rep.get("audit_hashes", [])[-5:],
        }

        rivers_out.append({
            "id": rid,
            "name": river["name"],
            "station": river.get("station", ""),
            "ruler_max": river.get("ruler_max", 5.0),
            "sensor_fail_name": river.get("sensor_fail_name", "Sensor secundário"),
            "cotas": river["cotas"],
            "areas_meta": river["areas"],
            "scn": scn,
            "scn_color": SCN_COLOR.get(scn, "#38BDF8"),
            "sim_level": rs.get("sim_level", a1.get("level", 1.5)),
            "sim_rate": rs.get("sim_rate", a1.get("rate", 0.0)),
            "sim_fail": bool(rs.get("sim_fail", False)),
            "sim_receding": bool(rs.get("sim_receding", False)),
            "authorized": rs["authorized"],
            "held": rs["held"],
            "fail": bool(rs.get("sim_fail", rs.get("fail", False))),
            "rescue_ok": rs.get("rescue_ok"),
            "custom_draft": rs.get("custom_drafts", {}).get(scn),
            "ruler_html": ruler,
            "chart_json": chart_json,
            "a1": a1,
            "a2": a2,
            "a3": a3,
            "a4": a4_out,
            "a5": a5,
            "queue": queue_out,
            "audit": rs.get("audit", [])[:25],
            "audit_report": audit_report,
        })

    payload = jsonable_encoder({
        "version": cur_ver,
        "base_css": CSS,
        "sent_count": state.get("sent_count", 0),
        "freq_limit": FREQ_LIMIT,
        "encerrado_label": ENCERRADO,
        "viaturas": VIATURAS_DISPONIVEIS,
        "urg_options": list(URG.keys()),
        "vul_options": list(VUL_PTS.keys()),
        "closure_care": CLOSURE_CARE,
        "rivers": rivers_out,
    })

    _SNAPSHOT_CACHE["version"] = cur_ver
    _SNAPSHOT_CACHE["payload"] = payload
    return payload


@app.get("/api/state")
def api_get_state():
    return build_snapshot()


@app.post("/api/reset")
def api_reset_state():
    if STATE_FILE.exists():
        STATE_FILE.unlink()
    _SNAPSHOT_CACHE["version"] = None
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/scenario")
def api_set_scenario(rid: str, payload: ScenarioPayload):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]

    target_scn = ENCERRADO if "Encerrado" in payload.scn else payload.scn
    if target_scn not in ("Normal", "Atenção", "Alerta", "Emergência", ENCERRADO):
        raise HTTPException(400, f"Cenário inválido: {payload.scn}")

    lvl, rate, fail, rec = preset_values(river, target_scn)
    rs["sim_level"] = lvl
    rs["sim_rate"] = rate
    rs["sim_fail"] = fail
    rs["sim_receding"] = rec
    rs["fail"] = fail
    rs["authorized"] = False
    rs["held"] = False

    # Não sobrescreve rs["scn"] antes de sync_simulation_to_river para disparar o log e alert_id
    sync_simulation_to_river(state, rid, source="Painel de Simulação", persist=False)
    rs["scn"] = target_scn
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/simulate")
def api_simulate_river(rid: str, payload: SimulationPayload):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    rs = state["rivers"][rid]
    if payload.level is not None:
        rs["sim_level"] = round(float(payload.level), 2)
    if payload.rate is not None:
        rs["sim_rate"] = round(float(payload.rate), 1)
    if payload.fail is not None:
        rs["sim_fail"] = bool(payload.fail)
        rs["fail"] = bool(payload.fail)
    if payload.receding is not None:
        rs["sim_receding"] = bool(payload.receding)
    sync_simulation_to_river(state, rid, source="Painel de Simulação", persist=True)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/sensor-fail")
def api_set_sensor_fail(rid: str, payload: SensorFailPayload):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    river = RIVERS_BY_ID[rid]
    state["rivers"][rid]["fail"] = payload.fail
    state["rivers"][rid]["sim_fail"] = payload.fail
    status_txt = "degradação simulada em 1 estação telemétrica" if payload.fail else "sensores normalizados"
    log_river(state, rid, "Monitorado", f"Telemetria ({river['name']}): {status_txt}.")
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/authorize")
def api_authorize_alert(rid: str, payload: Optional[AuthorizePayload] = None):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")

    pwd = (payload.password if payload else "") or ""
    provided_hash = hashlib.sha256(pwd.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(provided_hash, _AUTH_HASH):
        raise HTTPException(status_code=401, detail="Senha operacional incorreta. Assinatura rejeitada.")

    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    scn = rs["scn"]
    if scn == "Normal":
        raise HTTPException(400, "Cenário Normal não possui alerta para autorizar")

    rs["authorized"] = True
    rs["held"] = False
    state["sent_count"] = int(state.get("sent_count", 0)) + 1

    canal = "Cell Broadcast (Defesa Civil Alerta)" if scn == "Emergência" else "Notificação Push Oficial"
    custom = rs.get("custom_drafts", {}).get(scn, {})
    suffix = " (texto personalizado pelo operador)" if custom else ""

    log_river(state, rid, "Autorizado", f"Operador da Defesa Civil autorizou o alerta ({scn}) do {river['name']}{suffix}.")
    log_river(state, rid, "Enviado", f"Alerta ({scn}) disparado via {canal} aos moradores da bacia do {river['name']}.")

    comm = get_comm_agent(state)
    comm.audit_log = [r for r in getattr(comm, "audit_log", []) if not isinstance(r, str)]
    c_input = build_consolidated_input(river, scn, state)
    if isinstance(custom, dict) and custom.get("why"):
        c_input.alert_justification = custom["why"]

    records = comm.process_event(c_input)
    for rec in records:
        if rec.status == "PENDING_HUMAN_REVIEW":
            edited_full = custom.get("why") if isinstance(custom, dict) else None
            comm.approve_emergency_alert(rec.alert_id, reviewer_id="OPERADOR_COAH", edited_text=edited_full)

    salvar_comm_agent(comm, state["comm_agent"])

    a3_data = agent3(river, state)
    a4_data = dict(agent4(river, state))
    a4_data["maps_url"] = maps_route_url(a4_data)
    a5_data = agent5(river, scn, True, state)
    draft_final = dict(a5_data["draft"])
    if isinstance(custom, dict):
        draft_final.update(custom)

    tg_res = send_telegram_alert(
        river_name=river["name"],
        scn=scn,
        draft=draft_final,
        a4=a4_data,
        a3=a3_data,
    )
    if tg_res.get("ok"):
        log_river(
            state,
            rid,
            "Telegram Enviado",
            f"Alerta transmitido via Telegram Bot API (chat {tg_res['chat_id']} • msg_id #{tg_res['message_id']}).",
        )
    elif not tg_res.get("skipped"):
        log_river(
            state,
            rid,
            "Falha Telegram",
            f"Alerta autorizado na plataforma, mas houve falha no Telegram: {tg_res.get('reason')}",
        )

    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/hold")
def api_hold_alert(rid: str):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs["held"] = True
    log_river(state, rid, "Retido", f"Operador reteve a minuta ({rs['scn']}) do {river['name']}.")
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/revoke")
def api_revoke_alert(rid: str):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs["authorized"] = False
    log_river(state, rid, "Revogado", f"Operador suspendeu o alerta ativo ({rs['scn']}) do {river['name']}.")
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/draft")
def api_save_draft(rid: str, payload: DraftEditPayload):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs.setdefault("custom_drafts", {})[payload.scn] = payload.draft
    log_river(state, rid, "Gerado", f"Operador editou o texto da minuta ({payload.scn}) do {river['name']}.")
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/rescue")
def api_create_rescue(rid: str, payload: RescueRequestPayload):
    if rid not in RIVERS_BY_ID:
        raise HTTPException(404, "Rio não encontrado")
    state = load_state()
    lrs = state["rivers"][rid]
    req_id = f"R-{state['rescue_seq']:04d}"
    state["rescue_seq"] += 1

    lrs["queue"].append({
        "id": req_id,
        "hora": datetime.now().strftime("%H:%M"),
        "local": payload.local,
        "pessoas": int(payload.pessoas),
        "urg": URG.get(payload.urgencia, 2),
        "vuln": list(payload.vulnerabilidades),
        "obs": payload.urgencia,
        "origem": "Notificação do cidadão",
        "status": "Pendente",
    })

    visible = [r for r in lrs["queue"] if not r.get("seed") or lrs["scn"] in SEED_VISIBLE]
    ordered = sorted(visible, key=lambda r: -q_score(r))
    rank = [r["id"] for r in ordered].index(req_id) + 1
    lrs["rescue_ok"] = [req_id, rank]
    save_state(state)
    return jsonable_encoder({"request_id": req_id, "rank": rank, "state": build_snapshot(force=True)})


@app.post("/api/rivers/{rid}/rescue/{rescue_id}/dispatch")
def api_dispatch_rescue(rid: str, rescue_id: str, payload: DispatchPayload):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    agora = datetime.now().strftime("%H:%M")
    for item in state["rivers"][rid].get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Viatura Despachada"
            item["viatura"] = payload.viatura
            item["despachado_em"] = agora
            log_river(state, rid, "Despachado", f"Chamado {rescue_id} atribuído a {payload.viatura} às {agora} ({river['name']}).")
            break
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/rescue/{rescue_id}/complete")
def api_complete_rescue(rid: str, rescue_id: str):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    agora = datetime.now().strftime("%H:%M")
    for item in state["rivers"][rid].get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Resgate Concluído"
            item["concluido_em"] = agora
            log_river(state, rid, "Concluído", f"Resgate {rescue_id} concluído às {agora} ({river['name']}).")
            break
    save_state(state)
    return build_snapshot(force=True)


@app.post("/api/rivers/{rid}/rescue/{rescue_id}/reopen")
def api_reopen_rescue(rid: str, rescue_id: str):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    for item in state["rivers"][rid].get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Pendente"
            item["viatura"] = None
            item["despachado_em"] = None
            item["concluido_em"] = None
            log_river(state, rid, "Retido", f"Chamado {rescue_id} reaberto na fila de prioridade ({river['name']}).")
            break
    save_state(state)
    return build_snapshot(force=True)


@app.get("/")
@app.get("/usuario")
def page_usuario():
    return FileResponse(WEB_DIR / "usuario.html")


@app.get("/defesa-civil")
def page_defesa_civil():
    return FileResponse(WEB_DIR / "defesa_civil.html")


@app.get("/simulacao")
def page_simulacao():
    return FileResponse(WEB_DIR / "simulacao.html")


if WEB_DIR.exists():
    app.mount("/web", StaticFiles(directory=str(WEB_DIR)), name="web")