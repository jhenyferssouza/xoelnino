import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import keras
import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)

ATRIBUTOS_PREDITORES = [
    "River level m",
    "taxa_subida",
    "level_lag_1",
    "level_lag_2",
    "media_movel_3d",
    "Rain mm",
    "chuva_acum_3d",
    "chuva_acum_7d",
    "Pressure hPa",
    "var_pressao_24h",
    "Humidity %",
    "Max wind km/h",
    "amplitude_termica",
]
JANELA_TEMPORAL = 5


class ForecastingAgent:
    def __init__(self) -> None:
        artifact_dir = Path(__file__).resolve().parent
        self.model_path = artifact_dir / "best_lstm_optimized.keras"
        self.scaler_x_path = artifact_dir / "scaler_X_lstm.pkl"
        self.scaler_y_path = artifact_dir / "scaler_y_lstm.pkl"
        self.feature_history_path = artifact_dir / "guaiba-dataset-feat.csv"
        self.feature_history = self._carregar_features_diarias()

        self.model: Optional[keras.Model] = None
        self.scaler_X: Any = None
        self.scaler_y: Any = None

        if self.model_path.is_file():
            self.model = keras.models.load_model(self.model_path, compile=False)
            self._validate_model_shape()
            logger.info("Modelo LSTM carregado de %s", self.model_path)
        else:
            logger.warning("Modelo LSTM não encontrado: %s", self.model_path)

        if self.scaler_x_path.is_file() and self.scaler_y_path.is_file():
            self.scaler_X = joblib.load(self.scaler_x_path)
            self.scaler_y = joblib.load(self.scaler_y_path)
        else:
            logger.warning(
                "Scalers do modelo não encontrados em %s e %s",
                self.scaler_x_path,
                self.scaler_y_path,
            )

    def _carregar_features_diarias(self) -> List[Dict[str, Any]]:
        if not self.feature_history_path.is_file():
            logger.warning(
                "CSV de features diárias não encontrado: %s",
                self.feature_history_path,
            )
            return []

        features = pd.read_csv(self.feature_history_path)
        colunas_necessarias = {"Date", *ATRIBUTOS_PREDITORES}
        faltantes = sorted(colunas_necessarias.difference(features.columns))
        if faltantes:
            raise ValueError(
                f"CSV de features diárias sem colunas obrigatórias: {', '.join(faltantes)}"
            )

        features["Date"] = pd.to_datetime(features["Date"], errors="coerce")
        if features["Date"].isna().any():
            raise ValueError("CSV de features diárias contém datas inválidas.")

        features = features.sort_values("Date").reset_index(drop=True)
        if features["Date"].duplicated().any():
            raise ValueError("CSV de features diárias contém datas duplicadas.")

        return features[["Date", *ATRIBUTOS_PREDITORES]].to_dict(orient="records")

    def _validate_model_shape(self) -> None:
        if self.model is None:
            return
        if tuple(self.model.input_shape) != (None, JANELA_TEMPORAL, len(ATRIBUTOS_PREDITORES)):
            raise ValueError(
                "Formato de entrada inesperado para o modelo: "
                f"{self.model.input_shape}; esperado "
                f"(None, {JANELA_TEMPORAL}, {len(ATRIBUTOS_PREDITORES)})."
            )
        if tuple(self.model.output_shape) != (None, 1):
            raise ValueError(
                f"Formato de saída inesperado para o modelo: {self.model.output_shape}; "
                "esperado (None, 1) para o delta diário."
            )

    def _prever_delta_diario(
        self, dados_monitoramento: Dict[str, Any]
    ) -> Tuple[Optional[float], Optional[str], Optional[str]]:
        if self.model is None:
            return None, "modelo Keras não carregado", None
        if self.scaler_X is None or self.scaler_y is None:
            return None, "scalers de treino ausentes", None

        if "historico_diario_modelo" in dados_monitoramento:
            historico = dados_monitoramento["historico_diario_modelo"]
            origem_features = "histórico diário fornecido pelo estado do rio"
        else:
            historico = self.feature_history
            ultima_data = (
                historico[-1]["Date"].strftime("%Y-%m-%d") if historico else "indisponível"
            )
            origem_features = (
                f"{self.feature_history_path.name}, dados até {ultima_data}"
            )

        if not isinstance(historico, list) or len(historico) < JANELA_TEMPORAL:
            return None, (
                f"historico_diario_modelo precisa de pelo menos "
                f"{JANELA_TEMPORAL} registros diários"
            ), None

        registros = historico[-JANELA_TEMPORAL:]
        if not all(isinstance(registro, dict) for registro in registros):
            return (
                None,
                "historico_diario_modelo deve conter registros em formato de dicionário",
                None,
            )

        datas = pd.to_datetime(
            [registro.get("Date") for registro in registros], errors="coerce"
        )
        if datas.isna().any():
            return (
                None,
                "cada registro diário precisa conter uma data válida no campo Date",
                None,
            )
        if not (datas[1:] - datas[:-1] == pd.Timedelta(days=1)).all():
            return None, "as cinco features precisam corresponder a dias consecutivos", None

        df_input = pd.DataFrame(registros)
        faltantes = [col for col in ATRIBUTOS_PREDITORES if col not in df_input.columns]
        if faltantes:
            return None, "features ausentes: " + ", ".join(faltantes), None

        df_input = df_input[ATRIBUTOS_PREDITORES].apply(pd.to_numeric, errors="coerce")
        features = df_input.to_numpy(dtype=float)
        if not np.isfinite(features).all():
            return None, "histórico contém features não numéricas ou inválidas", None

        features_scaled = np.asarray(self.scaler_X.transform(features), dtype=np.float32)
        expected_shape = (JANELA_TEMPORAL, len(ATRIBUTOS_PREDITORES))
        if features_scaled.shape != expected_shape:
            raise ValueError(
                f"Formato produzido pelo scaler X: {features_scaled.shape}; "
                f"esperado {expected_shape}."
            )

        prediction_scaled = np.asarray(
            self.model.predict(np.expand_dims(features_scaled, axis=0), verbose=0),
            dtype=float,
        )
        if prediction_scaled.shape != (1, 1):
            raise ValueError(
                f"Formato produzido pelo modelo: {prediction_scaled.shape}; esperado (1, 1)."
            )

        prediction = np.asarray(
            self.scaler_y.inverse_transform(prediction_scaled), dtype=float
        )
        if prediction.shape != (1, 1) or not np.isfinite(prediction).all():
            raise ValueError("O scaler Y retornou um delta diário inválido.")
        return float(prediction[0, 0]), None, origem_features

    def predict(
        self,
        river: Dict[str, Any],
        dados_monitoramento: Dict[str, Any],
        sensor_fail: bool = False,
        receding: bool = False,
        encerrado_label: str = "Encerrado (Pós-Inundação)",
    ) -> Dict[str, Any]:
        """Return six hourly estimates by evenly distributing the model's daily delta.

        For LSTM inference, dados_monitoramento must contain five daily feature rows
        under ``historico_diario_modelo`` using ``ATRIBUTOS_PREDITORES``.
        """
        nivel_cm = dados_monitoramento.get("nivel_atual_cm") or 0.0
        taxa_cm_min = dados_monitoramento.get("taxa_subida_cm_min") or 0.0
        level_m = float(nivel_cm) / 100.0
        taxa_m_min = float(taxa_cm_min) / 100.0
        c_tra = float(river["cotas"]["Transbordamento"])
        c_atencao = float(river["cotas"]["Atenção"])

        delta_diario, motivo_fallback, origem_features = self._prever_delta_diario(
            dados_monitoramento
        )
        modelo_usado = delta_diario is not None
        if modelo_usado:
            # O alvo do modelo é a variação de um dia; distribui-se uniformemente no horizonte exibido.
            delta_por_hora = delta_diario / 24.0
        else:
            delta_por_hora = taxa_m_min * 60.0

        if receding:
            delta_por_hora = -abs(delta_por_hora)

        encerrado = receding and taxa_cm_min <= 0 and level_m < c_atencao

        mid: List[float] = []
        upper: List[float] = []
        lower: List[float] = []
        margem_incerteza = 0.25 if sensor_fail else 0.12

        for hora in range(1, 7):
            proj_m = max(0.1, round(level_m + delta_por_hora * hora, 2))
            mid.append(proj_m)
            upper.append(round(proj_m + margem_incerteza * hora * 0.35, 2))
            lower.append(max(0.05, round(proj_m - margem_incerteza * hora * 0.35, 2)))

        if modelo_usado:
            prob = min(99, max(2, int((max(mid) / c_tra) * 100)))
            ttc = (
                "Sem risco iminente"
                if max(mid) < c_tra
                else "≈ 1h 30min (estimativa baseada no delta diário)"
            )
            factors = [
                "[LSTM] Modelo carregado; alvo previsto: variação diária.",
                f"[LSTM] Delta diário previsto: {delta_diario:.4f} m.",
                f"[LSTM] Features usadas: {origem_features}.",
                "[LSTM] Projeções de 1–6h interpolam o delta diário uniformemente.",
            ]
        else:
            prob = (
                min(99, max(2, int((max(mid) / c_tra) * 75)))
                if taxa_m_min >= 0
                else 5
            )
            ttc = (
                "Sem risco no horizonte"
                if max(mid) < c_tra
                else "≈ 2 h 15 min (estimativa linear)"
            )
            factors = [
                f"[Fallback] Nível recebido: {level_m:.2f} m",
                f"[Fallback] Taxa recebida: {taxa_m_min:.4f} m/min",
                f"[Fallback] LSTM não aplicada: {motivo_fallback}.",
            ]

        if receding:
            factors.append("[Estado] Recessão informada; as projeções não aumentam.")
        if encerrado:
            factors.append(f"[Estado] {encerrado_label}.")

        return {
            "mid": mid,
            "upper": upper,
            "lower": lower,
            "prob": prob,
            "ttc": ttc,
            "status": encerrado_label if encerrado else None,
            "factors": factors,
            "origem_dados_monitoramento": dados_monitoramento,
        }
