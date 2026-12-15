# -*- coding: utf-8 -*-
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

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

# Fonte única da verdade para todos os agentes (Monitoramento, Previsão, Territorial, Locais Seguros e Comunicação)
RIVER_REGISTRY: Dict[str, Dict[str, Any]] = {
    "quilombo": {
        "id": "quilombo",
        "name": "Ribeirão Quilombo",
        "station": "Estação Ponte Norte",
        "station_id": "PONTO_RIO_01",
        "city": "Campinas, SP",
        "cotas": {"Atenção": 2.50, "Alerta": 3.50, "Transbordamento": 4.50},
        "ruler_max": 6.5,
        "level_scale": 1.0,
        "default_scn": "Alerta",
        "sensor_fail_name": "Sensor Ponte Norte",
        "areas": [
            {"rua": "Rua das Paineiras", "bairro": "Jd. Margarida", "pop": 340, "crit": ["EMEF Prof. Alda Nogueira"], "vuln": 0},
            {"rua": "Av. Beira-Rio", "bairro": "Vila Ponte Nova", "pop": 520, "crit": [], "vuln": 14},
            {"rua": "Rua dos Ipês", "bairro": "Jd. Margarida", "pop": 210, "crit": ["UBS Jd. Margarida"], "vuln": 0},
            {"rua": "Travessa do Lavapés", "bairro": "Vila Ponte Nova", "pop": 180, "crit": [], "vuln": 0},
            {"rua": "Rua Tupinambás", "bairro": "Parque Várzea", "pop": 410, "crit": [], "vuln": 9},
            {"rua": "Rua Capitão Mor", "bairro": "Parque Várzea", "pop": 260, "crit": [], "vuln": 0},
            {"rua": "Av. Industrial", "bairro": "Distrito Sul", "pop": 150, "crit": [], "vuln": 3},
        ],
        "shelters": {
            "A": {
                "nome": "Ginásio Municipal Jardim Esperança",
                "end": "Av. Esperança, 500 - Jardim Esperança, Campinas - SP",
                "alt": 11.2,
                "lat": -22.9184,
                "lon": -47.0891,
            },
            "B": {
                "nome": "EMEF Prof. Carlos Drummond",
                "end": "Rua Rio Branco, 120 - Vila Ponte Nova, Campinas - SP",
                "alt": 9.0,
                "lat": -22.9125,
                "lon": -47.0824,
            },
        },
        "route": ["Rua das Paineiras", "Rua Tupinambás (subida)", "Av. Esperança"],
        "avoid": "Av. Beira-Rio (trecho baixo), Rua dos Ipês e Travessa do Lavapés (alagáveis)",
        "t_walk": 8,
        "t_car": 4,
    },
    "atibaia": {
        "id": "atibaia",
        "name": "Rio Atibaia",
        "station": "Estação Sousas • Ponte Férrea",
        "station_id": "PONTO_RIO_02",
        "city": "Campinas, SP",
        "cotas": {"Atenção": 3.00, "Alerta": 4.20, "Transbordamento": 5.40},
        "ruler_max": 7.5,
        "level_scale": 1.20,
        "default_scn": "Atenção",
        "sensor_fail_name": "Sensor Ponte Férrea",
        "areas": [
            {"rua": "Rua Maneco Rosa", "bairro": "Sousas", "pop": 410, "crit": ["Centro de Saúde Sousas"], "vuln": 11},
            {"rua": "Av. Isabelita Vieira", "bairro": "Joaquim Egídio", "pop": 290, "crit": [], "vuln": 7},
            {"rua": "Rua 13 de Maio", "bairro": "Sousas", "pop": 360, "crit": ["EE Thomaz Alves"], "vuln": 0},
            {"rua": "Estrada das Cabras (trecho baixo)", "bairro": "Joaquim Egídio", "pop": 190, "crit": [], "vuln": 4},
            {"rua": "Rua dos Expedicionários", "bairro": "Vila Santana", "pop": 240, "crit": [], "vuln": 0},
        ],
        "shelters": {
            "A": {
                "nome": "Ginásio Poliesportivo de Sousas",
                "end": "Rua Monsenhor Dr. Emílio José Salim, 110 - Sousas, Campinas - SP",
                "alt": 14.5,
                "lat": -22.8829,
                "lon": -46.9812,
            },
            "B": {
                "nome": "EE Prof. Normélio Pereira",
                "end": "Av. Antônio Carlos Couto de Barros, 840 - Sousas, Campinas - SP",
                "alt": 12.1,
                "lat": -22.8856,
                "lon": -46.9875,
            },
        },
        "route": ["Rua Maneco Rosa", "Av. Antônio Carlos Couto de Barros (subida)", "Rua Monsenhor Dr. Emílio José Salim"],
        "avoid": "Margem da Ponte Férrea, Rua 13 de Maio (trecho baixo) e Estrada das Cabras",
        "t_walk": 10,
        "t_car": 5,
    },
    "anhumas": {
        "id": "anhumas",
        "name": "Ribeirão Anhumas",
        "station": "Estação Parque Prado • Av. Norte-Sul",
        "station_id": "PONTO_RIO_03",
        "city": "Campinas, SP",
        "cotas": {"Atenção": 2.00, "Alerta": 2.80, "Transbordamento": 3.60},
        "ruler_max": 5.5,
        "level_scale": 0.80,
        "default_scn": "Normal",
        "sensor_fail_name": "Sensor Av. Norte-Sul",
        "areas": [
            {"rua": "Av. José de Souza Campos (Norte-Sul)", "bairro": "Cambuí / Taquaral", "pop": 620, "crit": [], "vuln": 12},
            {"rua": "Rua Dr. Sampaio Peixoto", "bairro": "Cambuí", "pop": 310, "crit": ["Pronto Atendimento Centro"], "vuln": 0},
            {"rua": "Av. Princesa d'Oeste (trecho baixo)", "bairro": "Jardim Proença", "pop": 480, "crit": ["EMEF Padre Melico"], "vuln": 15},
            {"rua": "Rua Vital Brasil", "bairro": "Taquaral", "pop": 270, "crit": [], "vuln": 6},
            {"rua": "Av. Orosimbo Maia", "bairro": "Vila Itapura", "pop": 390, "crit": [], "vuln": 0},
        ],
        "shelters": {
            "A": {
                "nome": "Ginásio do Taquaral (Portão 7)",
                "end": "Av. Dr. Heitor Penteado, 1671 - Taquaral, Campinas - SP",
                "alt": 9.8,
                "lat": -22.8744,
                "lon": -47.0493,
            },
            "B": {
                "nome": "Centro de Vivência Bosque",
                "end": "Rua Coronel Quirino, 910 - Cambuí, Campinas - SP",
                "alt": 8.4,
                "lat": -22.8932,
                "lon": -47.0538,
            },
        },
        "route": ["Av. Princesa d'Oeste", "Rua Coronel Quirino (subida)", "Av. Dr. Heitor Penteado"],
        "avoid": "Av. Norte-Sul (canal), Av. Orosimbo Maia e baixada da Princesa d'Oeste",
        "t_walk": 9,
        "t_car": 4,
    },
}


@lru_cache(maxsize=1)
def get_homologated_scenario() -> dict:
    """Lê o scenario.json oficial do Agente Territorial caso exista."""
    if SCENARIO_PATH.exists():
        return json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    return {"station_id": os.getenv("DEFAULT_STATION_ID", "PONTO_RIO_01")}


def _normalize_shelter(raw: Any, fallback: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return dict(fallback)
    nome = str(raw.get("nome") or raw.get("name") or raw.get("shelter_name") or "").strip()
    end = str(raw.get("end") or raw.get("address") or raw.get("endereco") or "").strip()
    if not nome or nome in {"A", "B", "A —", "B —"}:
        return dict(fallback)
    return {
        "nome": nome,
        "end": end or fallback.get("end", ""),
        "alt": raw.get("alt", fallback.get("alt", 10.0)),
        "lat": raw.get("lat", fallback.get("lat")),
        "lon": raw.get("lon", fallback.get("lon")),
    }


def _compute_local_territorial_and_shelters(
    river_cfg: Dict[str, Any],
    water_level_m: float,
    scn: str = "Normal",
) -> Dict[str, Any]:
    """Calcula impacto territorial e abrigos diretamente da base canônica do rio."""
    cotas = river_cfg["cotas"]
    c_att = float(cotas["Atenção"])
    c_ale = float(cotas["Alerta"])
    c_tra = float(cotas["Transbordamento"])

    # Determina quantas ruas entram em risco conforme a cota atual
    if scn == "Normal" and water_level_m < c_att:
        active_count = 0
        base_eta = None
    elif water_level_m < c_ale:
        active_count = 2
        base_eta = 45
    elif water_level_m < c_tra:
        active_count = 4
        base_eta = 24
    else:
        active_count = len(river_cfg["areas"])
        base_eta = 12

    areas_out: List[Dict[str, Any]] = []
    pop_total = 0
    vuln_total = 0
    critical_list: List[str] = []

    for idx, area in enumerate(river_cfg["areas"]):
        in_risk = idx < active_count
        eta = (base_eta + idx * 7) if (in_risk and base_eta is not None) else None
        if in_risk:
            pop_total += int(area.get("pop", 0))
            vuln_total += int(area.get("vuln", 0))
            critical_list.extend(area.get("crit", []))
        areas_out.append({
            "rua": area["rua"],
            "bairro": area["bairro"],
            "pop": int(area.get("pop", 0)),
            "crit": list(area.get("crit", [])),
            "vuln": int(area.get("vuln", 0)),
            "eta": eta,
        })

    main_sh = dict(river_cfg["shelters"]["A"])
    alt_sh = dict(river_cfg["shelters"]["B"])

    return {
        "areas": areas_out,
        "pop_total": pop_total,
        "vuln_total": vuln_total,
        "critical": critical_list,
        "main": main_sh,
        "alt": alt_sh,
        "route": list(river_cfg["route"]),
        "avoid": river_cfg["avoid"],
        "t_walk": river_cfg["t_walk"],
        "t_car": river_cfg["t_car"],
    }


def consultar_impacto_e_abrigos(
    river_id: str,
    water_level_m: float,
    origin_lat: Optional[float] = None,
    origin_lon: Optional[float] = None,
    profile: Optional[dict] = None,
    scn: str = "Normal",
) -> dict:
    """
    Consulta os microsserviços geoespaciais (8001 e 8002) usando o station_id
    específico de cada rio e mescla com o registro canônico para garantir
    dados consistentes e completos em todos os agentes.
    """
    river_cfg = RIVER_REGISTRY.get(river_id) or RIVER_REGISTRY["quilombo"]
    station_id = river_cfg["station_id"]
    fallback_data = _compute_local_territorial_and_shelters(river_cfg, water_level_m, scn=scn)

    territorial_report: Dict[str, Any] = {}
    safe_places_context: Dict[str, Any] = {}
    source = "canonical_atlas_local"

    try:
        resp_t = requests.post(
            f"{TERRITORIAL_URL}/territorial/v2/analyze",
            json={
                "station_id": station_id,
                "river_id": river_id,
                "water_level_m": float(water_level_m),
            },
            timeout=2.5,
        )
        if resp_t.ok:
            territorial_report = resp_t.json()

            sp_payload: Dict[str, Any] = {
                "territorial_report": territorial_report,
                "river_id": river_id,
                "station_id": station_id,
            }
            if origin_lat is not None and origin_lon is not None:
                sp_payload["origin"] = {"lat": origin_lat, "lon": origin_lon}

            resp_s = requests.post(
                f"{SAFEPLACES_URL}/safe-places/context",
                json=sp_payload,
                timeout=2.5,
            )
            if resp_s.ok:
                safe_places_context = resp_s.json()
                source = "microservices_live"
    except Exception:
        source = "canonical_atlas_local"

    # Mescla retorno dos microsserviços (se houver dados válidos) com o fallback canônico
    merged = dict(fallback_data)

    if isinstance(territorial_report, dict):
        ms_pop = territorial_report.get("pop_total") or territorial_report.get("exposed_population")
        if isinstance(ms_pop, (int, float)) and ms_pop > 0:
            merged["pop_total"] = int(ms_pop)
        ms_vuln = territorial_report.get("vuln_total") or territorial_report.get("vulnerable_count")
        if isinstance(ms_vuln, (int, float)) and ms_vuln > 0:
            merged["vuln_total"] = int(ms_vuln)
        if isinstance(territorial_report.get("areas"), list) and territorial_report["areas"]:
            merged["areas"] = territorial_report["areas"]

    if isinstance(safe_places_context, dict):
        candidates = (
            safe_places_context.get("recommended_shelters")
            or safe_places_context.get("shelters")
            or []
        )
        if isinstance(candidates, list) and len(candidates) >= 1:
            merged["main"] = _normalize_shelter(candidates[0], fallback_data["main"])
        elif isinstance(safe_places_context.get("main"), dict):
            merged["main"] = _normalize_shelter(safe_places_context["main"], fallback_data["main"])

        if isinstance(candidates, list) and len(candidates) >= 2:
            merged["alt"] = _normalize_shelter(candidates[1], fallback_data["alt"])
        elif isinstance(safe_places_context.get("alt"), dict):
            merged["alt"] = _normalize_shelter(safe_places_context["alt"], fallback_data["alt"])

    return {
        "source": source,
        "simulated_river_id": river_id,
        "homologated_station_id": station_id,
        "territorial": territorial_report,
        "safe_places": safe_places_context,
        "resolved": merged,
    }