# -*- coding: utf-8 -*-
"""
Orquestrador Central — Xô El Niño
Conecta o Simulador -> MonitoringAgent -> ForecastingAgent ->
RiskAssessmentAgent -> Prévia de Comunicação (sem disparo automático).
"""
from dataclasses import asdict
from datetime import datetime
from typing import Any, Dict, List

from agentes.comunicacao import (
    AlertRecord,
    CommunicationAlertAgent,
    ConsolidatedInput,
    RiskLevel,
    SafeLocation,
    UserPreference,
)
from agentes.monitoramento import ConfigMonitoramento, MonitoringAgent
from agentes.forecastagente.previsao import ForecastingAgent
from agentes.risco import RiskAssessmentAgent


_ESTADO_TO_RISK = {
    "Normal": RiskLevel.OBSERVACAO,
    "Atencao": RiskLevel.ATENCAO,
    "Alerta": RiskLevel.ALERTA,
    "Emergencia": RiskLevel.EMERGENCIA,
}


def carregar_comm_agent(comm_store: Dict[str, Any]) -> CommunicationAlertAgent:
    """Reconstrói o CommunicationAlertAgent da colega a partir do JSON persistido."""
    agent = CommunicationAlertAgent()
    for uid, info in comm_store.get("user_history", {}).items():
        sent_at = info.get("sent_at")
        if isinstance(sent_at, str):
            sent_at = datetime.fromisoformat(sent_at)
        agent.user_history[uid] = {
            "risk_level": RiskLevel(info["risk_level"]),
            "sent_at": sent_at,
        }

    for item in comm_store.get("audit_log", []):
        rec = AlertRecord(
            alert_id=item["alert_id"],
            event_id=item["event_id"],
            user_id=item["user_id"],
            risk_level=RiskLevel(item["risk_level"]),
            status=item["status"],
            payloads=item.get("payloads", {}),
            channels=item.get("channels", []),
            reviewer_id=item.get("reviewer_id"),
            created_at=item.get("created_at", ""),
            audit_hash=item.get("audit_hash", ""),
        )
        agent.audit_log.append(rec)
        if rec.status == "PENDING_HUMAN_REVIEW":
            agent.pending_human_queue[rec.alert_id] = rec

    return agent


def salvar_comm_agent(agent: CommunicationAlertAgent, comm_store: Dict[str, Any]) -> None:
    """Serializa o estado interno do CommunicationAlertAgent de volta para o JSON."""
    comm_store["user_history"] = {
        uid: {
            "risk_level": info["risk_level"].value,
            "sent_at": info["sent_at"].isoformat()
            if isinstance(info["sent_at"], datetime)
            else str(info["sent_at"]),
        }
        for uid, info in agent.user_history.items()
    }
    comm_store["audit_log"] = [
        {**asdict(r), "risk_level": r.risk_level.value} for r in agent.audit_log
    ]
    comm_store["pending_human_queue"] = {
        aid: {**asdict(r), "risk_level": r.risk_level.value}
        for aid, r in agent.pending_human_queue.items()
    }


class OrquestradorHidrologico:
    def __init__(self) -> None:
        self.forecast_agent = ForecastingAgent()
        self.risk_agent = RiskAssessmentAgent()

    def executar_ciclo(
        self,
        river: Dict[str, Any],
        river_state: Dict[str, Any],
        comm_store: Dict[str, Any],
        event_id: str,
    ) -> Dict[str, Any]:
        cotas = river["cotas"]
        cfg = ConfigMonitoramento(
            ponto_id=f"PONTO_{river['id'].upper()}_01",
            nivel_max_valido_cm=round(river["ruler_max"] * 100.0, 1),
            limiar_atencao_cm=round(cotas["Atenção"] * 100.0, 1),
            limiar_alerta_cm=round(cotas["Alerta"] * 100.0, 1),
            limiar_emergencia_cm=round((cotas["Transbordamento"] - 0.15) * 100.0, 1),
        )

        # 1. AGENTE DE MONITORAMENTO
        mon_store = river_state.setdefault("wokwi_monitor", {})
        monitor_agent = MonitoringAgent(config=cfg, persisted_state=mon_store)

        modo_sim = "FALHA" if river_state.get("sim_fail") else "OK"
        saida_monitoramento = monitor_agent.processar_leitura(
            nivel_cm=round(river_state["sim_level"] * 100.0, 2),
            modo_simulacao=modo_sim,
            taxa_forcada_cm_min=river_state["sim_rate"],
        )
        river_state["wokwi_output"] = saida_monitoramento

        # 2. AGENTE DE PREVISÃO
        historico_diario_modelo = river_state.get("historico_diario_modelo")
        if historico_diario_modelo is not None:
            saida_monitoramento["historico_diario_modelo"] = historico_diario_modelo

        saida_previsao = self.forecast_agent.predict(
            river=river,
            dados_monitoramento=saida_monitoramento,
            sensor_fail=bool(river_state.get("sim_fail")),
            receding=bool(river_state.get("sim_receding")),
        )

        # 3. AGENTE DE RISCO TERRITORIAL
        saida_risco = self.risk_agent.evaluate(
            river=river,
            dados_monitoramento=saida_monitoramento,
            dados_previsao=saida_previsao,
        )

        # 4. PRÉVIA DE COMUNICAÇÃO (BLOQUEIO TOTAL DE DISPARO AUTOMÁTICO)
        # Apenas monta o payload de pré-visualização sem chamar process_event().
        # O envio real ocorre exclusivamente após autorização humana em defesa_civil.py.
        comm_agent = carregar_comm_agent(comm_store)
        estado_ponto = saida_monitoramento.get("estado_ponto", "Normal")
        risk_level = _ESTADO_TO_RISK.get(estado_ponto, RiskLevel.OBSERVACAO)

        area_principal = (
            saida_risco["areas"][0]["bairro"]
            if saida_risco.get("areas")
            else (river["areas"][0]["bairro"] if river.get("areas") else "Área Monitorada")
        )
        justificativa = (
            f"Nível atual: {saida_monitoramento.get('nivel_atual_cm')} cm "
            f"(taxa: {saida_monitoramento.get('taxa_subida_cm_min')} cm/min) | "
            f"Prob. transbordo: {saida_previsao.get('prob')}%."
        )

        target_user = UserPreference(
            user_id=f"citizen_{river['id']}_geral",
            area=area_principal,
            audience_profile="GERAL",
            channels=["push", "whatsapp"],
            accessibility_needs=["texto", "audio", "icones"],
        )

        c_input = ConsolidatedInput(
            event_id=event_id,
            risk_level=risk_level,
            affected_areas=[area_principal],
            safe_locations=[
                SafeLocation(
                    name=saida_risco["main"]["nome"],
                    address=saida_risco["main"]["end"],
                    accessibility=["rampa"],
                )
            ],
            recommended_routes=[" → ".join(saida_risco.get("route", []))],
            alert_justification=justificativa,
            target_users=[target_user],
        )

        preview_payload = comm_agent._build_message_content(c_input, target_user)
        saida_comunicacao: List[Dict[str, Any]] = [
            {
                "event_id": event_id,
                "risk_level": risk_level.value,
                "status": "BLOCKED_AWAITING_HUMAN_APPROVAL",
                "payloads": preview_payload,
            }
        ]

        return {
            "monitoramento": saida_monitoramento,
            "previsao": saida_previsao,
            "risco": saida_risco,
            "comunicacao": saida_comunicacao,
        }