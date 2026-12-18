from fastapi import FastAPI, HTTPException
from shapely.geometry import shape, Point
from . import catalog as c
from .models import ContextRequest
from .recommendation import router as recommendation_router, LIMITS as ROUTING_LIMITS

from .helpdesk import router as helpdesk_router

app = FastAPI(title="Agente de Locais Seguros — protótipo acadêmico", version="0.3.0")
app.include_router(recommendation_router)
app.include_router(helpdesk_router)

def data():
    try:
        cfg, areas = c.load_atlas()
        fc = c.load_candidates(cfg)
        return cfg, areas, fc
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise HTTPException(503, "Atlas ou catálogo indisponível/incompatível") from e

@app.get("/health")
def health():
    cfg, areas, fc = data()
    return {"status": "ok" if fc and fc["features"] else "degraded", "component": "safe_places",
            "atlas_ready": True, "catalog_ready": bool(fc and fc["features"]),
            "routing_ready": False, **c.FLAGS}

@app.get("/safe-places/summary")
def summary():
    cfg, areas, fc = data()
    return {"scenario_id": cfg["scenario_id"], "station_id": cfg["station_id"],
            "atlas_sha256": cfg["atlas_sha256"], "atlas_areas": len(areas),
            "candidate_count": len(fc["features"]) if fc else None,
            "catalog_status": "available" if fc and fc["features"] else "not_ready",
            "altitude_filter_status": "absolute_water_elevation_unavailable",
            "routing_status": "experimental_endpoint_available_check_routing_status", "help_queue_status": "experimental_endpoint_available_requires_local_token",
            "limitations": ROUTING_LIMITS, "attribution": c.ATTRIBUTION, **c.FLAGS}

@app.get("/safe-places/shelters")
def shelters():
    _, _, fc = data()
    if not fc:
        raise HTTPException(503, "Coleta de locais candidatos ainda não realizada")
    return {**fc, **c.FLAGS, "limitations": ROUTING_LIMITS}

@app.get("/safe-places/shelters/{candidate_id}")
def shelter(candidate_id: str):
    _, _, fc = data()
    if not fc:
        raise HTTPException(503, "Catálogo indisponível")
    for f in fc["features"]:
        if f["properties"]["candidate_id"] == candidate_id:
            return {"candidate": f, **c.FLAGS, "limitations": ROUTING_LIMITS}
    raise HTTPException(404, "Local candidato não encontrado")

@app.post("/safe-places/context")
def context(req: ContextRequest):
    cfg, areas, fc = data()
    r = req.territorial_report
    if (r.station_id != cfg["station_id"] or
        any(r.scenario.get(k) != cfg[k] for k in ("station_id", "scenario_id", "atlas_sha256", "environment")) or
        not set(r.selected_area_ids) <= set(areas)):
        raise HTTPException(422, "Evento territorial incompatível com o cenário/Atlas")
    extent = c.union_for(areas, r.selected_area_ids)
    full = c.union_for(areas, areas)
    origin = c.project(Point(req.origin.longitude, req.origin.latitude)) if req.origin else None
    if origin is not None and origin.distance(full) > 2000:
        raise HTTPException(422, "Origem fora do recorte piloto de 2 km")
    candidates = []
    for f in fc["features"] if fc else []:
        p = c.project(shape(f["geometry"]))
        candidates.append({"candidate_id": f["properties"]["candidate_id"],
                           "intersects_selected_areas": bool(not extent.is_empty and extent.intersects(p)),
                           "distance_to_selected_areas_m": round(p.distance(extent), 2) if not extent.is_empty else None,
                           "eligibility": "not_assessed"})
    return {"event_id": r.event_id, "station_id": r.station_id, "issued_at": r.issued_at,
            "scenario_id": cfg["scenario_id"], "selected_area_ids": r.selected_area_ids,
            "catalog_ready": bool(fc and fc["features"]), "origin": req.origin,
            "profile": req.profile,
            "origin_intersects_selected_areas": (bool(not extent.is_empty and extent.intersects(origin)) if origin is not None else None),
            "candidates": candidates, "recommendation_status": "context_only_use_recommend",
            "principal": None, "alternative": None, "limitations": ROUTING_LIMITS, **c.FLAGS}
