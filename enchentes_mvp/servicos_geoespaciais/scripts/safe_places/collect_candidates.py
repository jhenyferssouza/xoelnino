"""Coleta de candidatos OSM; nenhuma confirmação de abrigo ou segurança."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import urllib.parse
import urllib.request
import urllib.error
import time
import http.client
from shapely.geometry import Point
from pyproj import Transformer
import rasterio
import math

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agents.safe_places import catalog as c

def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

def query_for(full):
    w,s,e,n = c.unproject(full.buffer(2000)).bounds
    bbox=f"{s:.7f},{w:.7f},{n:.7f},{e:.7f}"
    return f"""[out:json][timeout:90];
(
  nwr["amenity"~"^(school|college|university|community_centre|social_facility)$"]["name"]({bbox});
  nwr["leisure"~"^(sports_centre|sports_hall|stadium)$"]["name"]({bbox});
);
out center;"""

DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
FALLBACK_ENDPOINT = "https://overpass.private.coffee/api/interpreter"

def validate_response(raw_bytes):
    raw = json.loads(raw_bytes)
    if not isinstance(raw, dict) or "remark" in raw or not isinstance(raw.get("elements"), list):
        raise ValueError("Resposta Overpass parcial, invalida ou com erro")
    # A resposta deve vir de uma consulta OSM completa; nenhum fragmento e mesclado.
    if not isinstance(raw.get("osm3s"), dict) or not raw["osm3s"].get("timestamp_osm_base"):
        raise ValueError("Resposta sem timestamp da base OSM")
    if any(not isinstance(el, dict) for el in raw["elements"]):
        raise ValueError("Elementos OSM invalidos")
    return raw

def download(query, endpoint, attempts_log, *, fallback=True):
    """Tentativas sequenciais e limitadas; retorna bytes e endpoint efetivo."""
    endpoints = list(dict.fromkeys([endpoint, FALLBACK_ENDPOINT, DEFAULT_ENDPOINT]
                                   if fallback else [endpoint]))
    body = urllib.parse.urlencode({"data":query}).encode()
    attempts = [(url, 1) for url in endpoints] + [(url, 2) for url in endpoints]
    history = []
    for i, (url, cycle) in enumerate(attempts, 1):
        entry = {"attempt":i, "cycle":cycle, "endpoint":url,
                 "started_utc":datetime.now(timezone.utc).isoformat()}
        print(f"[OVERPASS] Attempt {i}/{len(attempts)}: {url}", flush=True)
        stop = False
        try:
            req = urllib.request.Request(url, data=body, headers={
                "User-Agent":"XoElNino-ResidenciaIA-Issue8/0.2 (academic candidate inventory)",
                "Accept":"application/json"})
            with urllib.request.urlopen(req, timeout=120) as f:
                raw_bytes = f.read()
            raw = validate_response(raw_bytes)
            entry.update(status="ok", source_elements=len(raw["elements"]),
                         osm_timestamp=raw["osm3s"]["timestamp_osm_base"])
            history.append(entry)
            write(attempts_log, history)
            print(f"[OK] Complete response: {len(raw['elements'])} elements", flush=True)
            return raw_bytes, url
        except urllib.error.HTTPError as exc:
            entry.update(status="http_error", http_status=exc.code, error=str(exc),
                         retry_after=exc.headers.get("Retry-After") if exc.headers else None)
            # Do not bypass server throttling or retry permanent client errors.
            stop = exc.code not in (500, 502, 503, 504, 408)
            if entry["retry_after"]:
                # Explicit server cooldown: stop instead of ignoring Retry-After.
                stop = True
            exc.close()
        except (urllib.error.URLError, TimeoutError, http.client.HTTPException,
                ConnectionError, ValueError, UnicodeError) as exc:
            entry.update(status="invalid_or_unavailable", error=str(exc))
        history.append(entry)
        write(attempts_log, history)
        print(f"[WARN] {entry['error']}", flush=True)
        if stop:
            raise RuntimeError("Overpass recusou a consulta ou solicitou espera. "
                               f"Consulte {attempts_log}; nao repetir imediatamente.")
        if i < len(attempts):
            time.sleep(10 if cycle == 1 else 20)
    raise RuntimeError(f"Nenhuma resposta completa Overpass. Consulte {attempts_log}")

def extract_altitude(ds, lon, lat, projector):
    x,y=projector.transform(lon,lat)
    row,col=ds.index(x,y)
    if not (0<=row<ds.height and 0<=col<ds.width):
        return None,"outside_raster"
    v=next(ds.sample([(x,y)],indexes=1,masked=True))[0]
    if getattr(v,"mask",False) or not math.isfinite(float(v)):
        return None,"nodata"
    return round(float(v),3),"sampled_unverified_vertical_reference"

def build(raw, full, ds, max_candidates=20):
    if "remark" in raw or not isinstance(raw.get("elements"),list):
        raise ValueError("Resposta Overpass parcial, inválida ou com erro")
    if not ds.crs:
        raise ValueError("Raster sem SRC")
    pr=Transformer.from_crs(4326,ds.crs,always_xy=True)
    rows=[];counts=Counter();seen=set()
    for el in raw["elements"]:
        t=el.get("tags",{});name=str(t.get("name","")).strip()
        pt=el if el.get("type")=="node" else el.get("center",{})
        try: lon,lat=float(pt["lon"]),float(pt["lat"])
        except (KeyError,TypeError,ValueError): counts["missing_coordinate"]+=1;continue
        if not name or not (-180<=lon<=180 and -90<=lat<=90):
            counts["invalid_name_or_coordinate"]+=1;continue
        p=c.project(Point(lon,lat));dist=p.distance(full)
        if dist>2000: counts["outside_buffer"]+=1;continue
        if full.intersects(p): counts["inside_static_atlas"]+=1;continue
        # Não confundir centro de uma geometria OSM com entrada do edifício.
        key=(name.casefold(),round(lon,5),round(lat,5))
        if key in seen: counts["exact_duplicate"]+=1;continue
        seen.add(key)
        alt,alt_status=extract_altitude(ds,lon,lat,pr)
        osm_type=el["type"];oid=el["id"]
        props=dict(candidate_id=f"osm-{osm_type}-{oid}", name=name,
                   category=t.get("amenity") or t.get("leisure") or "unknown",
                   osm_type=osm_type,osm_id=oid,source_url=f"https://www.openstreetmap.org/{osm_type}/{oid}",
                   coordinate_method="osm_node" if osm_type=="node" else "osm_center_not_entrance",
                   elevation_m=alt,elevation_status=alt_status,vertical_reference_confirmed=False,
                   distance_to_static_atlas_m=round(dist,2),official_shelter_confirmed=False,
                   availability=None,capacity=None,occupancy=None,accessible=None,pets_allowed=None,
                   operational_data_status="unknown",eligibility="not_assessed",
                   municipality_confirmed=False)
        rows.append({"type":"Feature","geometry":{"type":"Point","coordinates":[lon,lat]},"properties":props})
    # Diversificação espacial simples por quadrícula de 1 km; seleção não é ranking de segurança.
    rows.sort(key=lambda f:(f["properties"]["elevation_m"] is None,f["properties"]["distance_to_static_atlas_m"],f["properties"]["candidate_id"]))
    chosen=[];rest=[];cells=set()
    for f in rows:
        p=c.project(Point(*f["geometry"]["coordinates"]));cell=(math.floor(p.x/1000),math.floor(p.y/1000))
        if cell not in cells: cells.add(cell);chosen.append(f)
        else: rest.append(f)
    selected=(chosen+rest)[:max_candidates]
    counts["eligible_for_inventory"]=len(rows);counts["shortlisted"]=len(selected)
    counts["shortlisted_with_elevation"]=sum(f["properties"]["elevation_m"] is not None for f in selected)
    return selected,dict(counts)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--mdt",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--raw-osm",type=Path,help="Reutilizar JSON bruto de uma coleta anterior")
    ap.add_argument("--endpoint",default=DEFAULT_ENDPOINT)
    ap.add_argument("--no-fallback",action="store_true",help="Consultar apenas o endpoint selecionado")
    ap.add_argument("--max-candidates",type=int,default=20)
    a=ap.parse_args()
    if not 1<=a.max_candidates<=100: ap.error("max-candidates deve estar entre 1 e 100")
    cfg,areas=c.load_atlas()
    full=c.union_for(areas,areas)
    query=query_for(full)
    if a.output.exists(): raise FileExistsError("Use uma nova pasta de saída")
    a.output.mkdir(parents=True)
    (a.output/"osm_query.txt").write_text(query,encoding="utf-8")
    attempts_log=a.output/"overpass_attempts.json"
    if a.raw_osm:
        raw_bytes=a.raw_osm.read_bytes()
        effective_endpoint=None
        raw=validate_response(raw_bytes)
        write(attempts_log,[{"status":"raw_reused","source_file":a.raw_osm.name,
                             "osm_timestamp":raw["osm3s"]["timestamp_osm_base"]}])
    else:
        raw_bytes,effective_endpoint=download(query,a.endpoint,attempts_log,
                                               fallback=not a.no_fallback)
        raw=validate_response(raw_bytes)
    (a.output/"osm_candidates_raw.json").write_bytes(raw_bytes)
    with rasterio.open(a.mdt) as ds:
        feats,counts=build(raw,full,ds,a.max_candidates)
        raster_meta={"filename":a.mdt.name,"sha256":c.digest(a.mdt),"crs":str(ds.crs),"resolution":list(ds.res),
                     "vertical_reference_confirmed":False}
    if not feats: raise ValueError("Nenhum candidato obtido: verificar fonte e recorte; não interpretar como ausência de abrigos")
    fc={"type":"FeatureCollection","atlas_sha256":cfg["atlas_sha256"],"scenario_id":cfg["scenario_id"],
        "features":feats,"attribution":c.ATTRIBUTION,**c.FLAGS}
    write(a.output/"shelters.geojson",fc)
    # Simulação operacional separada dos atributos observados; nunca afirma vagas reais.
    demo={"environment":"simulation","description":"Atributos hipotéticos para testes; não cadastro operacional",
          "atlas_sha256":cfg["atlas_sha256"],"records":[
          {"candidate_id":f["properties"]["candidate_id"],"available":i%5!=4,"capacity":60+20*(i%4),
           "occupancy":15+10*(i%3),"accessible":i%3!=2,"pets_allowed":i%2==0,
           "source":"synthetic_fixture_not_observed"} for i,f in enumerate(feats)]}
    write(a.output/"operational_simulation.json",demo)
    (a.output/"shelters.qml").write_text((Path(__file__).with_name("shelters.qml")).read_text(encoding="utf-8"),encoding="utf-8")
    write(a.output/"relatorio_coleta_issue8.json",{"status":"candidate_inventory_completed_not_homologated",
          "generated_utc":datetime.now(timezone.utc).isoformat(),"atlas_sha256":cfg["atlas_sha256"],
          "osm_timestamp":raw.get("osm3s",{}).get("timestamp_osm_base"),"osm_endpoint":effective_endpoint, "overpass_attempts_file":attempts_log.name,
          "raw_sha256":hashlib.sha256(raw_bytes).hexdigest(),"source_elements":len(raw["elements"]),
          "candidate_geojson_sha256":c.digest(a.output/"shelters.geojson"),
          "counts":counts,"raster":raster_meta,"attribution":c.ATTRIBUTION,"limitations":c.LIMITS,**c.FLAGS})
    print(json.dumps(counts,ensure_ascii=False)); print(a.output)
if __name__=="__main__":main()
