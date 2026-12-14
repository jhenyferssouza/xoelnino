import json
import os
from pathlib import Path
from functools import lru_cache
import requests

TERRITORIAL_URL = os.getenv("TERRITORIAL_API_URL", "http://127.0.0.1:8001")
SAFEPLACES_URL = os.getenv("SAFEPLACES_API_URL", "http://127.0.0.1:8002")

SCENARIO_PATH = (
    Path(__file__).resolve().parents[3]
    / "servicos_geoespaciais"
    / "agents"
    / "territorial"
    / "atlas_v2_data"
    / "scenario.json"
)


@lru_cache(maxsize=1)
def get_homologated_scenario() -> dict:
    """Lê o scenario.json oficial do Agente Territorial para evitar divergência de station_id."""
    if SCENARIO_PATH.exists():
        return json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    return {"station_id": os.getenv("DEFAULT_STATION_ID", "PONTO_RIO_01")}


def consultar_impacto_e_abrigos(
    river_id: str,
    water_level_m: float,
    origin_lat: float | None = None,
    origin_lon: float | None = None,
    profile: dict | None = None,
) -> dict:
    """
    Encadeia a análise do Agente Territorial (8001) com o contexto geoespacial
    do Agente de Locais Seguros (8002) usando apenas os dados locais do Atlas.
    """
    scenario_cfg = get_homologated_scenario()
    station_id = scenario_cfg["station_id"]

    # 1. Consulta o Agente de Impacto Territorial (Porta 8001)
    resp_t = requests.post(
        f"{TERRITORIAL_URL}/territorial/v2/analyze",
        json={
            "station_id": station_id,
            "water_level_m": float(water_level_m),
        },
        timeout=4,
    )
    resp_t.raise_for_status()
    territorial_report = resp_t.json()

    # 2. Encadeia o relatório territorial no endpoint /safe-places/context (Porta 8002)
    resp_s = requests.post(
        f"{SAFEPLACES_URL}/safe-places/context",
        json={"territorial_report": territorial_report},
        timeout=4,
    )
    resp_s.raise_for_status()
    safe_places_context = resp_s.json()

    return {
        "source": "microservices_live",
        "simulated_river_id": river_id,
        "homologated_station_id": station_id,
        "territorial": territorial_report,
        "safe_places": safe_places_context,
    }