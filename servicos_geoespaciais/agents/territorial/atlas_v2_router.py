"""Atlas V2: demonstracao academica, sem previsao hidraulica."""
from pathlib import Path
from functools import lru_cache
import json, hashlib
from fastapi import APIRouter, HTTPException
from pyproj import Transformer
from shapely import transform
from shapely.geometry import shape, Point
from shapely.ops import unary_union
from .models import ForecastRequest

router = APIRouter(prefix="/territorial", tags=["territorial-atlas-v2"])
BASE = Path(__file__).resolve().parent
DATA = BASE / "atlas_v2_data"
ATLAS = BASE / "atlas_data" / "atlas_suscetibilidade_v3.geojson"
LIMITS = [
    "Prototipo academico; estacao simulada e limiares propostos, sem calibracao.",
    "Suscetibilidade estatica nao representa inundacao ou bloqueio de vias.",
    "Horizonte de cruzamento do limiar nao e tempo fisico de chegada da agua.",
    "Populacao por interpolacao areal uniforme; demografia parcial sem imputacao.",
    "UTBs nao sao limites individuais de bairros; localidades CNEFE sao evidencias pontuais.",
    "Ensino CNEFE tem correspondencias INEP preliminares; UBS CNES nao implica acesso seguro.",
    "Cotas historicas, referencia vertical e cadastro voluntario indisponiveis."
]
FLAGS = dict(external_public_alert_permitted=False, is_hydraulic_flood_extent=False,
             physical_water_arrival_time_available=False, physical_water_arrival_time_minutes=None,
             absolute_water_elevation_m=None, historical_flood_elevations_available=False,
             voluntary_vulnerability_registry_available=False)
ATTRIBUTION = "© OpenStreetMap contributors https://www.openstreetmap.org/copyright"
def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))
def ids(f):
    val = f["properties"].get("area_ids", [])
    if isinstance(val, str):
        val = val.split(",") if val else []
    return {int(x) for x in val}
def fc(features):
    return {"type":"FeatureCollection","features":features,**FLAGS}
@lru_cache(maxsize=1)
def catalog():
    cfg = read("scenario.json")
    raw = ATLAS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != cfg["atlas_sha256"]:
        raise RuntimeError("Atlas V1 divergente; nao misturar versoes")
    areas = {int(f["properties"]["id_area"]):f for f in json.loads(raw)["features"]}
    if len(areas) != 171:
        raise RuntimeError("Esperados 171 IDs de area")
    c = {"areas":areas,"config":cfg}
    for key,name in {
        "streets":"ruas_suscetiveis_osm.geojson",
        "localities":"areas_localidades_cnefe.geojson",
        "utbs":"utbs_intersecoes.geojson",
        "schools":"ensino_cnefe_conferencia_inep.geojson",
        "ubs":"ubs_cnes_campinas_202609.geojson",
        "demography":"demografia_exposicao.geojson",
    }.items():
        c[key] = read(name)["features"]
    for key in ("localities","demography"):
        if {int(f["properties"]["id_area"]) for f in c[key]} != set(areas) or len(c[key]) != len(areas):
            raise RuntimeError("IDs divergentes: "+key)
    for key in ("streets","schools","ubs"):
        if any(not ids(f) <= set(areas) for f in c[key]):
            raise RuntimeError("ID desconhecido: "+key)
    return c

def props_by_id(key, area_id):
    return next(f["properties"] for f in catalog()[key] if int(f["properties"]["id_area"]) == area_id)

@router.get("/atlas/v2/summary")
def summary():
    c = catalog()
    return {"version":"v2","scenario":c["config"],"atlas_v1":json.loads((ATLAS.parent/"resumo_atlas.json").read_text(encoding="utf-8")),
        "coleta":read("relatorio_coleta_corrigido.json"),"complemento":read("relatorio_complemento.json"),
        "ubs_count":len(c["ubs"]), "limitations":LIMITS,"osm_attribution":ATTRIBUTION,**FLAGS}

@router.get("/atlas/v2/streets")
def streets():
    return {**fc(catalog()["streets"]),"attribution":ATTRIBUTION,"interpretation":"intersecao estatica; nao bloqueio"}

@router.get("/atlas/v2/localities")
def localities():
    c = catalog()
    return {"localities":fc(c["localities"]),"utb_intersections":fc(c["utbs"]),
            "utb_boundaries":fc(read("utbs_interessadas.geojson")["features"]),
            "official_individual_neighborhood_boundaries_available":False,**FLAGS}

@router.get("/atlas/v2/facilities")
def facilities():
    c = catalog()
    return {"education_candidates":fc(c["schools"]),"ubs_cnes_202609":fc(c["ubs"]),
            "school_geolocation_confirmed":False,"safe_facilities_confirmed":False,**FLAGS}

@router.get("/atlas/v2/vulnerability")
def vulnerability():
    return {**fc(catalog()["demography"]),"method":"estimativas parciais sem imputacao",
            "voluntary_registry":None}

@router.get("/atlas/v2/areas/{area_id}")
def area(area_id:int):
    c=catalog()
    if area_id not in c["areas"]:
        raise HTTPException(404, "ID de area desconhecido")
    return {"area":c["areas"][area_id],"demography":props_by_id("demography",area_id),
            "localities":props_by_id("localities",area_id),
            "utbs":[f["properties"] for f in c["utbs"] if int(f["properties"]["id_area"])==area_id],
            "streets":fc([f for f in c["streets"] if area_id in ids(f)]),
            "education_candidates":fc([f for f in c["schools"] if area_id in ids(f)]),
            "ubs_intersecting":fc([f for f in c["ubs"] if area_id in ids(f)]),
            "osm_attribution":ATTRIBUTION,**FLAGS}

def crossing(points, threshold):
    if points[0].level_cm >= threshold:
        return 0.0
    for before, after in zip(points, points[1:]):
        if before.level_cm < threshold <= after.level_cm:
            return round(before.horizon_minutes+(threshold-before.level_cm)*
                (after.horizon_minutes-before.horizon_minutes)/(after.level_cm-before.level_cm), 1)
    return None

def partial_total(selected, field):
    vals = [props_by_id("demography",i)[field] for i in selected]
    return {"estimate":sum(v for v in vals if v is not None) if any(v is not None for v in vals) else None,
            "areas_with_value":sum(v is not None for v in vals),"areas_selected":len(selected),
            "is_partial":True}

@router.post("/v2/analyze")
def analyze(forecast: ForecastRequest):
    c=catalog()
    cfg=c["config"]
    if forecast.environment != "simulation" or forecast.station_id != cfg["station_id"]:
        raise HTTPException(422,"Apenas estacao simulada explicitamente mapeada; previsao real rejeitada.")
    ts={k:crossing(forecast.points,v) for k,v in cfg["thresholds_cm"].items()}
    selected={i:ts[f["properties"]["Classe"]] for i,f in c["areas"].items()
              if ts[f["properties"]["Classe"]] is not None}
    ordered=sorted(selected,key=lambda i:(selected[i],-c["areas"][i]["properties"]["prioridade_susc"],i))
    def ranked(features, get_ids):
        result=[]
        for f in features:
            match=get_ids(f)&set(selected)
            if match:
                result.append({**f["properties"],"selected_area_ids":sorted(match),
                               "threshold_crossing_minutes":min(selected[i] for i in match)})
        return sorted(result,key=lambda p:p["threshold_crossing_minutes"])
    # The archived atlas has disjoint interiors to numerical precision. Sum unrounded
    # per-area population once per ID; no cross-feature counting.
    zones=[{"id_area":i,"susceptibility":c["areas"][i]["properties"]["Classe"],
            "threshold_level_cm":cfg["thresholds_cm"][c["areas"][i]["properties"]["Classe"]],
            "threshold_crossing_minutes":selected[i],"physical_water_arrival_time_minutes":None,
            "population_estimate":c["areas"][i]["properties"]["pop_est"],
            "demography":props_by_id("demography",i)} for i in ordered]
    nearby=[]
    if selected:
        projector=Transformer.from_crs(4326,31983,always_xy=True)
        def project(g): return transform(shape(g),projector.transform,interleaved=False)
        extent=unary_union([project(c["areas"][i]["geometry"]) for i in selected])
        for f in c["ubs"]:
            point=shape(f["geometry"])
            dist=Point(*projector.transform(point.x,point.y)).distance(extent)
            if dist<=1000:
                nearby.append({**f["properties"],"distance_to_selected_areas_m":round(dist,2),
                               "safe_access_confirmed":False})
        nearby.sort(key=lambda x:x["distance_to_selected_areas_m"])
    return {"version":"v2","environment":"simulation","event_id":forecast.event_id,"station_id":forecast.station_id,
            "issued_at":forecast.issued_at,"scenario":cfg,"selection_type":"demo_threshold_not_flood_extent",
            "selected_area_ids":ordered,"areas":zones,
            "population_estimate":sum(z["population_estimate"] for z in zones),
            "children_0_4":partial_total(ordered,"criancas_est_parcial"),
            "older_people_60_plus":partial_total(ordered,"idosos_est_parcial"),
            "streets":ranked(c["streets"],ids),"utb_intersections":ranked(c["utbs"],lambda f:{int(f["properties"]["id_area"])}),
            "localities":ranked(c["localities"],lambda f:{int(f["properties"]["id_area"])}),
            "education_candidates":ranked(c["schools"],ids),"ubs_nearby_1km":nearby,
            "forecast_points":[p.model_dump(mode="json") for p in forecast.points],
            "probability_rule":"informational_only","limitations":LIMITS,"osm_attribution":ATTRIBUTION,**FLAGS}
