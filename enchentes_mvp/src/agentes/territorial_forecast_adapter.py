"""Adapter for the legacy six-hour forecast format, simulation only.

No model execution, no alert dispatch, no implicit station association.
The station mapping is proposed for the simulator and must be agreed by the team.
"""
from datetime import datetime
import math

SCENARIO = 'serafim_proenca'
MONITOR_POINT = 'PONTO_SERAFIM_PROENCA_01'
STATION = 'WOKWI-RIO-01'


class ForecastAdapterError(ValueError):
    """Rejected input: do not invoke TerritorialAgent for this cycle."""


def _number(value, name, maximum):
    if type(value) not in (float, int) or not 0 <= value <= maximum or not math.isfinite(value):
        raise ForecastAdapterError(f'invalid_{name}')
    return float(value)


def normalize_forecast(*, river, dados_monitoramento, dados_previsao, event_id,
                       issued_at, environment, mapping_confirmed=False):
    """Return ForecastRequest-compatible dict; raise on invalid input.

    Explicit mapping_confirmed=True is for the agreed simulated scenario only.
    Legacy prob is event-wide, uncalibrated and not attached to individual points.
    The caller must supply event_id and a timezone-aware timestamp.
    """
    if environment != 'simulation':
        raise ForecastAdapterError('simulation_required')
    if mapping_confirmed is not True:
        raise ForecastAdapterError('mapping_not_confirmed')
    if not isinstance(river, dict) or river.get('id') != SCENARIO:
        raise ForecastAdapterError('out_of_coverage')
    if not isinstance(dados_monitoramento, dict) or dados_monitoramento.get('ponto_id') != MONITOR_POINT:
        raise ForecastAdapterError('unknown_monitor_point')
    if dados_monitoramento.get('leitura_valida') is not True or dados_monitoramento.get('diagnostico_sensor') != 'OK':
        raise ForecastAdapterError('invalid_monitor_reading')
    if not isinstance(event_id, str) or len(event_id.strip()) < 3:
        raise ForecastAdapterError('invalid_event_id')
    try:
        timestamp = datetime.fromisoformat(issued_at) if isinstance(issued_at, str) else issued_at
        if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
            raise ValueError('timezone required')
    except (ValueError, TypeError, OverflowError):
        raise ForecastAdapterError('invalid_issued_at') from None
    level = _number(dados_monitoramento.get('nivel_atual_cm'), 'current_level', 100000)
    if not isinstance(dados_previsao, dict):
        raise ForecastAdapterError('invalid_forecast')
    # Legacy returns six hourly forecasts in metres. Do not resample or invent values.
    series = {}
    for key in ('mid', 'lower', 'upper'):
        values = dados_previsao.get(key)
        if not isinstance(values, (list, tuple)) or len(values) != 6:
            raise ForecastAdapterError(f'invalid_{key}_length')
        series[key] = [round(_number(x, key, 1000) * 100, 8) for x in values]
    points = [{'horizon_minutes': 0, 'level_cm': level}]
    for i, (mid, low, high) in enumerate(zip(series['mid'], series['lower'], series['upper']), 1):
        if not low <= mid <= high:
            raise ForecastAdapterError('invalid_forecast_interval')
        points.append(dict(horizon_minutes=i * 60, level_cm=mid, low_level_cm=low, high_level_cm=high))
    return dict(event_id=event_id, station_id=STATION, issued_at=timestamp.isoformat(),
                environment='simulation', measurement_reference='relative_sensor_cm', points=points)
