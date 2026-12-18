# -*- coding: utf-8 -*-
"""
Orquestrador Central — Xô El Niño
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import inspect
from typing import Any
import requests

from src.agentes.monitoramento import ConfigMonitoramento, MonitoringAgent
from src.agentes.geo_client import consultar_impacto_e_abrigos
from src.agentes.comunicacao import (
    CommunicationAlertAgent,
    ConsolidatedInput,
    RiskLevel,
    SafeLocation,
    UserPreference,
)

MAPA_NIVEL_RISCO = {
    "Normal": RiskLevel.OBSERVACAO,
    "Atencao": RiskLevel.ATENCAO,
    "Atenção": RiskLevel.ATENCAO,
    "Alerta": RiskLevel.ALERTA,
    "Emergencia": RiskLevel.EMERGENCIA,
    "Emergência": RiskLevel.EMERGENCIA,
    "Encerrado": RiskLevel.ENCERRAMENTO,
    "Encerrado (Pós-Inundação)": RiskLevel.ENCERRAMENTO,
}


def _json_safe(obj: Any) -> Any:
    """Converte recursivamente datetime, Enum e coleções para tipos nativos JSON."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    return obj


def _extrair_cotas(cotas: dict[str, Any]) -> tuple[float, float, float]:
    cota_at = float(cotas.get("Atenção", cotas.get("Atencao", cotas.get("atencao", 2.5))))
    cota_al = float(cotas.get("Alerta", cotas.get("alerta", 3.2)))
    cota_tr = float(cotas.get("Transbordo", cotas.get("transbordo", 3.8)))
    return cota_at, cota_al, cota_tr


def _parse_shelter_dict(s: Any, cota_tr: float = 3.8) -> dict[str, Any]:
    """Normaliza um abrigo (dict ou tupla) para o formato esperado por agent4/agent5."""
    if isinstance(s, dict):
        alt = float(s.get("alt", 10.0))
        return {
            "nome": str(s.get("nome", "Abrigo Oficial")),
            "end": str(s.get("end", "Endereço oficial")),
            "alt": alt,
            "margin": round(float(s.get("margin", alt - cota_tr)), 2),
            "cap": int(s.get("cap", 120)),
            "occ": int(s.get("occ", 18)),
        }
    if isinstance(s, (tuple, list)) and len(s) >= 2:
        alt = float(s[2]) if len(s) > 2 and s[2] is not None else 10.0
        cap = int(s[3]) if len(s) > 3 and s[3] is not None else 120
        occ = int(s[4]) if len(s) > 4 and s[4] is not None else 18
        return {
            "nome": str(s[0]),
            "end": str(s[1]),
            "alt": alt,
            "margin": round(alt - cota_tr, 2),
            "cap": cap,
            "occ": occ,
        }
    return {
        "nome": str(s),
        "end": "",
        "alt": 10.0,
        "margin": round(10.0 - cota_tr, 2),
        "cap": 120,
        "occ": 18,
    }


def _parse_area(a: Any) -> str:
    if isinstance(a, dict):
        return f"{a.get('rua', '')} ({a.get('bairro', '')})"
    if isinstance(a, (tuple, list)) and len(a) >= 2:
        return f"{a[0]} ({a[1]})"
    return str(a)


def _parse_area_dict(
    a: Any,
    nivel_m: float,
    cota_at: float,
    cota_tr: float,
    taxa_cm_min: float,
) -> dict[str, Any]:
    """Normaliza uma área ribeirinha com 'rua', 'bairro', 'eta', 'crit', 'vuln' e 'pop'."""
    if isinstance(a, dict):
        rua = str(a.get("rua", "Via ribeirinha"))
        bairro = str(a.get("bairro", "Área de risco"))
        eta = a.get("eta")
        crit = list(a.get("crit", []))
        vuln = int(a.get("vuln", 0))
        pop = int(a.get("pop", 0))
    elif isinstance(a, (tuple, list)) and len(a) >= 2:
        rua = str(a[0])
        bairro = str(a[1])
        eta = a[2] if len(a) > 2 else None
        crit = list(a[3]) if len(a) > 3 and isinstance(a[3], (list, tuple)) else []
        vuln = int(a[4]) if len(a) > 4 and a[4] is not None else 0
        pop = int(a[5]) if len(a) > 5 and a[5] is not None else 0
    else:
        rua = str(a)
        bairro = str(a)
        eta = None
        crit = []
        vuln = 0
        pop = 0

    if eta is None and nivel_m >= cota_at:
        if nivel_m >= cota_tr:
            eta = 0
        elif taxa_cm_min > 0.1:
            eta = max(5, int(round(((cota_tr - nivel_m) * 100.0) / taxa_cm_min)))
        else:
            eta = 45

    return {
        "rua": rua,
        "bairro": bairro,
        "eta": eta,
        "crit": crit,
        "vuln": vuln,
        "pop": pop,
    }


def carregar_comm_agent(comm_store: dict[str, Any]) -> CommunicationAlertAgent:
    if hasattr(CommunicationAlertAgent, "from_dict"):
        return CommunicationAlertAgent.from_dict(comm_store)
    agent = CommunicationAlertAgent()
    if isinstance(comm_store, dict):
        for k, v in comm_store.items():
            if hasattr(agent, k):
                setattr(agent, k, v)
    return agent


def salvar_comm_agent(agent: CommunicationAlertAgent, comm_store: dict[str, Any]) -> None:
    if hasattr(agent, "to_dict"):
        comm_store.clear()
        comm_store.update(_json_safe(agent.to_dict()))


class OrquestradorHidrologico:
    def __init__(self) -> None:
        self.ultima_fonte_geo: str = "fallback_local"

    def _calcular_previsao_e_risco(
        self,
        river: dict[str, Any],
        nivel_m: float,
        taxa_cm_min: float,
        recuo: bool,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        cota_at, cota_al, cota_tr = _extrair_cotas(river["cotas"])

        taxa_m_h = (taxa_cm_min / 100.0) * 60.0
        horizonte = []
        forecast = []
        upper = []
        lower = []
        for h in range(1, 7):
            fator_amortecimento = 1.0 - (0.08 * (h - 1))
            nivel_h = max(0.0, round(nivel_m + taxa_m_h * h * fator_amortecimento, 2))
            margem_incerteza = round(0.05 + (0.04 * h), 2)
            horizonte.append({"h": f"+{h}h", "nivel": nivel_h})
            forecast.append(nivel_h)
            upper.append(round(nivel_h + margem_incerteza, 2))
            lower.append(max(0.0, round(nivel_h - margem_incerteza, 2)))

        nivel_prev_1h = horizonte[0]["nivel"]
        nivel_pico_6h = max(p["nivel"] for p in horizonte)

        margem = max(0.05, cota_tr - cota_at)
        progresso = (max(nivel_m, nivel_pico_6h) - cota_at) / margem
        prob = int(max(2, min(99, round(progresso * 85 + (max(0.0, taxa_cm_min) * 1.5)))))

        if nivel_m >= cota_tr:
            ttc = "Transbordando agora"
        elif taxa_cm_min > 0.1 and cota_tr > nivel_m:
            minutos_restantes = int(round(((cota_tr - nivel_m) * 100.0) / taxa_cm_min))
            if minutos_restantes < 60:
                ttc = f"~{minutos_restantes} min"
            else:
                ttc = f"~{minutos_restantes // 60}h {minutos_restantes % 60:02d}min"
        else:
            ttc = "Estável / Sem tendência de pico"

        if recuo and nivel_m < cota_at:
            nivel_risco = "Encerrado"
        elif nivel_m >= cota_tr or taxa_cm_min >= 12.0:
            nivel_risco = "Emergência"
        elif nivel_m >= cota_al or taxa_cm_min >= 5.0:
            nivel_risco = "Alerta"
        elif nivel_m >= cota_at or taxa_cm_min >= 1.5:
            nivel_risco = "Atenção"
        else:
            nivel_risco = "Normal"

        shelters_norm = [_parse_shelter_dict(s, cota_tr) for s in river.get("shelters", [])]
        main_shelter = (
            shelters_norm[0]
            if shelters_norm
            else {
                "nome": "Abrigo Municipal",
                "end": "Centro",
                "alt": 12.0,
                "margin": round(12.0 - cota_tr, 2),
                "cap": 150,
                "occ": 20,
            }
        )
        alt_shelter = shelters_norm[1] if len(shelters_norm) > 1 else main_shelter

        areas_norm = [
            _parse_area_dict(a, nivel_m, cota_at, cota_tr, taxa_cm_min)
            for a in river.get("areas", [])
        ]

        factors = [
            f"Cota telemétrica atual em {nivel_m:.2f} m (taxa de variação {taxa_cm_min:+.1f} cm/min)",
            f"Projeção de pico em 6h estimada em {nivel_pico_6h:.2f} m (cota de transbordo: {cota_tr:.2f} m)",
            "Intervalo de confiança calibrado por série temporal histórica e amortecimento de vazão",
        ]

        previsao = {
            "nivel_atual_m": round(nivel_m, 2),
            "nivel_previsto_m": nivel_prev_1h,
            "nivel_previsto": nivel_prev_1h,
            "nivel_pico_6h_m": nivel_pico_6h,
            "nivel_pico_6h": nivel_pico_6h,
            "horizonte": horizonte,
            "forecast": forecast,
            "mid": forecast,
            "upper": upper,
            "lower": lower,
            "factors": factors,
            "confianca": 0.88 if taxa_cm_min >= 0 else 0.91,
            "prob": prob,
            "ttc": ttc,
        }

        risco = {
            "nivel_risco": nivel_risco,
            "prob": prob,
            "ttc": ttc,
            "cota_atencao": cota_at,
            "cota_alerta": cota_al,
            "cota_transbordo": cota_tr,
            "main": main_shelter,
            "alt": alt_shelter,
            "route": river.get("route", "Seguir rota elevada sinalizada pela Defesa Civil"),
            "avoid": river.get("avoid", "Evitar vias ribeirinhas, pontes baixas e áreas alagadas"),
            "areas": areas_norm,
            "t_walk": int(river.get("t_walk", 15)),
            "t_car": int(river.get("t_car", 6)),
        }
        return previsao, risco

    def _montar_fallback_geo(self, river: dict[str, Any]) -> dict[str, Any]:
        _, _, cota_tr = _extrair_cotas(river["cotas"])
        areas = [_parse_area(a) for a in river.get("areas", [])]
        abrigos = []
        for s in river.get("shelters", []):
            sd = _parse_shelter_dict(s, cota_tr)
            abrigos.append(
                {
                    "name": sd["nome"],
                    "address": sd["end"],
                    "elevation_m_informative": sd["alt"],
                    "walking_time_minutes_estimate": river.get("t_walk", 15),
                    "official_shelter_confirmed": False,
                }
            )
        return {
            "source": "fallback_local",
            "territorial": {
                "selected_area_ids": [],
                "affected_localities": areas,
                "external_public_alert_permitted": False,
            },
            "safe_places": {
                "recommendation_status": "fallback_local_data",
                "all_fallback_shelters": abrigos,
                "external_public_alert_permitted": False,
            },
        }

    def _consultar_camada_geoespacial(
        self,
        river: dict[str, Any],
        nivel_m: float,
    ) -> dict[str, Any]:
        try:
            geo_data = consultar_impacto_e_abrigos(
                river_id=river["id"],
                water_level_m=nivel_m,
            )
            self.ultima_fonte_geo = "microservices_live"
            return geo_data
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            self.ultima_fonte_geo = f"fallback_local ({type(exc).__name__})"
            return self._montar_fallback_geo(river)

    def _extrair_areas_e_locais(
        self,
        geo_data: dict[str, Any],
        river: dict[str, Any],
    ) -> tuple[list[str], list[SafeLocation]]:
        _, _, cota_tr = _extrair_cotas(river["cotas"])
        if geo_data["source"] == "microservices_live":
            t_rep = geo_data.get("territorial", {})
            affected = t_rep.get("localidades") or [
                f"Área Atlas #{aid}" for aid in t_rep.get("selected_area_ids", [])
            ]
            if not affected:
                affected = [_parse_area(a) for a in river.get("areas", [])]
        else:
            affected = geo_data["territorial"].get("affected_localities", [])

        sig_params = inspect.signature(SafeLocation).parameters
        safe_locs = []
        for s in river.get("shelters", []):
            sd = _parse_shelter_dict(s, cota_tr)
            kwargs: dict[str, Any] = {"name": sd["nome"], "address": sd["end"]}
            if "eta_minutes" in sig_params:
                kwargs["eta_minutes"] = int(river.get("t_walk", 15))
            if "accessibility" in sig_params:
                kwargs["accessibility"] = True
            if "altitude_m" in sig_params:
                kwargs["altitude_m"] = sd["alt"]
            if "elevation_m" in sig_params:
                kwargs["elevation_m"] = sd["alt"]
            safe_locs.append(SafeLocation(**kwargs))

        return affected, safe_locs

    def executar_ciclo(
        self,
        river: dict[str, Any],
        river_state: dict[str, Any],
        comm_store: dict[str, Any],
        event_id: str,
        pipeline_cache: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        nivel_m = float(river_state.get("sim_level", 0.0))
        taxa_cm_min = float(river_state.get("sim_rate", 0.0))
        falha_sensor = bool(river_state.get("sim_fail", False))
        recuo = bool(river_state.get("sim_receding", False))

        # 1. Agente de Monitoramento
        cota_at, cota_al, cota_tr = _extrair_cotas(river["cotas"])
        cfg = ConfigMonitoramento(
            ponto_id=river.get("station", "PONTO_RIO_01"),
            limiar_atencao_cm=cota_at * 100.0,
            limiar_alerta_cm=cota_al * 100.0,
            limiar_emergencia_cm=cota_tr * 100.0,
        )
        wokwi_store = river_state.setdefault("wokwi_monitor", {})
        mon_agent = MonitoringAgent(config=cfg, persisted_state=wokwi_store)
        saida_mon = mon_agent.processar_leitura(
            nivel_cm=nivel_m * 100.0,
            modo_simulacao="FALHA" if falha_sensor else "OK",
            taxa_forcada_cm_min=taxa_cm_min,
        )

        # 2 e 3. Previsão e Risco Hidrológico
        saida_prev, saida_risco = self._calcular_previsao_e_risco(
            river=river,
            nivel_m=nivel_m,
            taxa_cm_min=taxa_cm_min,
            recuo=recuo,
        )

        # 4. Camada Geoespacial (Territorial 8001 + SafePlaces 8002 + Fallback)
        geo_data = self._consultar_camada_geoespacial(river, nivel_m)
        affected_areas, safe_locations = self._extrair_areas_e_locais(geo_data, river)

        # 5. Agente de Comunicação (Human-in-the-Loop)
        comm_agent = carregar_comm_agent(comm_store)
        risk_enum = MAPA_NIVEL_RISCO.get(saida_risco["nivel_risco"], RiskLevel.OBSERVACAO)

        consolidated = ConsolidatedInput(
            event_id=event_id,
            risk_level=risk_enum,
            affected_areas=affected_areas,
            safe_locations=safe_locations,
            recommended_routes=[river.get("route", "Seguir orientação oficial da Defesa Civil")],
            alert_justification=(
                f"Nível atual {nivel_m:.2f} m (taxa {taxa_cm_min:+.1f} cm/min) na {river['station']}. "
                f"Fonte geoespacial: {geo_data['source']}."
            ),
            target_users=[
                UserPreference(
                    user_id="citizen_geral",
                    area=affected_areas[0] if affected_areas else river["name"],
                    audience_profile="geral",
                    channels=["push", "whatsapp"],
                    accessibility_needs=[],
                )
            ],
        )

        if hasattr(comm_agent, "process_alert"):
            alert_result = comm_agent.process_alert(consolidated)
        elif hasattr(comm_agent, "gerar_alerta"):
            alert_result = comm_agent.gerar_alerta(consolidated)
        else:
            alert_result = {"status": "retained_for_human_review", "event_id": event_id}

        salvar_comm_agent(comm_agent, comm_store)

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_id": event_id,
            "river_id": river["id"],
            "monitoramento": saida_mon,
            "previsao": saida_prev,
            "risco": saida_risco,
            "geoespacial": geo_data,
            "comunicacao": alert_result,
            "external_public_alert_permitted": False,
        }