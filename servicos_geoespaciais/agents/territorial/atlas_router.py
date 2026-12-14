"""Atlas estático do protótipo. Não calcula inundação, cota ou chegada da água."""
import json
from pathlib import Path
from fastapi import APIRouter

router = APIRouter(tags=["territorial-atlas"])
_DATA = Path(__file__).resolve().parent / "atlas_data"

@router.get("/territorial/atlas")
def atlas_summary():
    return json.loads((_DATA / "resumo_atlas.json").read_text(encoding="utf-8"))

@router.get("/territorial/atlas/areas")
def atlas_areas():
    obj = json.loads((_DATA / "atlas_suscetibilidade_v3.geojson").read_text(encoding="utf-8"))
    obj["tipo"] = "suscetibilidade_estatica_nao_previsao"
    obj["external_public_alert_permitted"] = False
    return obj
