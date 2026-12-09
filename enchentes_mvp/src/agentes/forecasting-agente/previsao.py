# -*- coding: utf-8 -*-
"""
Agente 2 — Previsão Hidrológica (+1h a +6h)
[TODO - Colega Responsável]: Implementar modelo preditivo (Rede Neural / Regressão)
usando os dados vindos do MonitoringAgent.
"""
from typing import Any, Dict


class ForecastingAgent:
    def __init__(self) -> None:
        TODO: (/enchentes_mvp/src/agentes/forecasting-agente/best_lstm_optimized.keras)
        pass

    def predict(
        self,
        river: Dict[str, Any],
        dados_monitoramento: Dict[str, Any],
        sensor_fail: bool = False,
        receding: bool = False,
        encerrado_label: str = "Encerrado (Pós-Inundação)",
    ) -> Dict[str, Any]:
        """
        Recebe:
            river: Metadados do rio (cotas, nome, etc.)
            dados_monitoramento: Saída direta de MonitoringAgent.processar_leitura()
                - nivel_atual_cm (float | None)
                - taxa_subida_cm_min (float | None)
                - estado_ponto (str): 'Normal' | 'Atencao' | 'Alerta' | 'Emergencia'
                - leitura_valida (bool)
                - historico_recente (list[dict])
        Retorna:
            Dicionário padronizado para o Orquestrador e Agente de Risco.
        """
        nivel_cm = dados_monitoramento.get("nivel_atual_cm") or 0.0
        taxa_cm_min = dados_monitoramento.get("taxa_subida_cm_min") or 0.0
        level_m = nivel_cm / 100.0
        c_tra = river["cotas"]["Transbordamento"]

        # --- PLACEHOLDER LINEAR SIMPLES (Substituir pela Rede Neural) ---
        mid = []
        upper = []
        lower = []
        margem_incerteza = 0.25 if sensor_fail else 0.12

        for h in range(1, 7):
            proj_m = max(0.1, round(level_m + (taxa_cm_min * 0.60 * h), 2))
            mid.append(proj_m)
            upper.append(round(proj_m + margem_incerteza * h * 0.35, 2))
            lower.append(max(0.05, round(proj_m - margem_incerteza * h * 0.35, 2)))

        prob = min(99, max(2, int((max(mid) / c_tra) * 75))) if taxa_cm_min >= 0 else 5
        ttc = "Sem risco no horizonte" if max(mid) < c_tra else "≈ 2 h 15 min (estimativa stub)"

        return {
            "mid": mid,
            "upper": upper,
            "lower": lower,
            "prob": prob,
            "ttc": ttc,
            "factors": [
                f"[STUB Previsão] Nível recebido do monitoramento: {nivel_cm} cm",
                f"[STUB Previsão] Taxa recebida: {taxa_cm_min} cm/min",
                "Aguardando integração do modelo preditivo oficial.",
            ],
            "origem_dados_monitoramento": dados_monitoramento,
        }