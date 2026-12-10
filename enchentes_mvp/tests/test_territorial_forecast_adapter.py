"""Stage 5A: isolated adapter tests, not a test of the forecasting model."""
import copy
from pathlib import Path
import runpy
import pytest

ROOT = Path(__file__).resolve().parents[1]
A = runpy.run_path(str(ROOT / 'src/agentes/territorial_forecast_adapter.py'))
normalize = A['normalize_forecast']
Error = A['ForecastAdapterError']
FACADE = runpy.run_path(str(ROOT / 'src/agentes/territorial.py'))


def args():
    return dict(river={'id':'serafim_proenca'},
                dados_monitoramento={'ponto_id':'PONTO_SERAFIM_PROENCA_01','leitura_valida':True,
                                     'diagnostico_sensor':'OK','nivel_atual_cm':100},
                dados_previsao={'mid':[1.6,2.3,2.35,2.35,2.35,2.35],
                                'lower':[1.5,2.2,2.2,2.2,2.2,2.2],
                                'upper':[1.7,2.4,2.5,2.5,2.5,2.5], 'prob':65},
                event_id='EVT-ADAPTER-001', issued_at='2026-12-10T08:00:00-03:00',
                environment='simulation', mapping_confirmed=True)


def test_units_horizons_and_contract():
    a = args(); original = copy.deepcopy(a); r = normalize(**a)
    assert a == original
    assert r['station_id'] == 'WOKWI-RIO-01' and r['environment'] == 'simulation'
    assert [p['horizon_minutes'] for p in r['points']] == [0,60,120,180,240,300,360]
    assert [p['level_cm'] for p in r['points']] == [100,160,230,235,235,235,235]
    assert r['points'][1]['low_level_cm'] == 150 and r['points'][1]['high_level_cm'] == 170
    assert not any('overflow_probability' in p for p in r['points'])
    assert FACADE['_valid_forecast'](r)


@pytest.mark.parametrize('key,value,code', [
    ('environment','real','simulation_required'),('mapping_confirmed',False,'mapping_not_confirmed'),
    ('river',{'id':'anhumas'},'out_of_coverage'),('river',{'id':'quilombo'},'out_of_coverage'),
    ('river',{'id':'atibaia'},'out_of_coverage'),('river',{},'out_of_coverage'),
    ('issued_at','2026-12-10T08:00:00','invalid_issued_at'),('issued_at',None,'invalid_issued_at'),
    ('event_id','  ','invalid_event_id'),('dados_previsao',None,'invalid_forecast')])
def test_reject_top(key,value,code):
    a=args(); a[key]=value
    with pytest.raises(Error,match=code): normalize(**a)


@pytest.mark.parametrize('key,value,code', [
    ('ponto_id','OTHER','unknown_monitor_point'),('leitura_valida',False,'invalid_monitor_reading'),
    ('diagnostico_sensor','Falha_Leitura_Ausente','invalid_monitor_reading'),
    ('nivel_atual_cm',None,'invalid_current_level'),('nivel_atual_cm',float('nan'),'invalid_current_level'),
    ('nivel_atual_cm',-1,'invalid_current_level'),('nivel_atual_cm',True,'invalid_current_level')])
def test_reject_monitor(key,value,code):
    a=args(); a['dados_monitoramento'][key]=value
    with pytest.raises(Error,match=code): normalize(**a)


@pytest.mark.parametrize('key,value,code', [
    ('mid',[1.0],'invalid_mid_length'),('lower',None,'invalid_lower_length'),('upper',[],'invalid_upper_length'),
    ('mid',[float('inf')]*6,'invalid_mid'),('mid',[-1]*6,'invalid_mid'),
    ('mid',[True]*6,'invalid_mid'),('upper',[0.1]*6,'invalid_forecast_interval'),
    ('lower',[10]*6,'invalid_forecast_interval')])
def test_reject_forecast(key,value,code):
    a=args(); a['dados_previsao'][key]=value
    with pytest.raises(Error,match=code): normalize(**a)


def test_zero_is_not_missing():
    a=args(); a['dados_monitoramento']['nivel_atual_cm']=0
    assert normalize(**a)['points'][0]['level_cm']==0
