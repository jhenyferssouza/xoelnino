import copy
from pathlib import Path
import pytest

# Stage 4 validates the standalone facade; the legacy package initializer
# imports a missing forecasting module. Do not install a stub or mask that error.
from importlib.util import spec_from_file_location, module_from_spec

_facade_path = Path(__file__).resolve().parents[1] / 'src/agentes/territorial.py'
_spec = spec_from_file_location('_territorial_stage4_isolated', _facade_path)
if _spec is None or _spec.loader is None:
    raise ImportError(f'Cannot load facade: {_facade_path}')
_facade = module_from_spec(_spec)
_spec.loader.exec_module(_facade)
TerritorialAgent = _facade.TerritorialAgent
SCENARIO, STATION, ATLAS_HASH, FLAGS = (_facade.SCENARIO, _facade.STATION,
                                        _facade.ATLAS_HASH, _facade.FLAGS)

F = dict(event_id='EVT-TEST', station_id=STATION, environment='simulation',
         measurement_reference='relative_sensor_cm', issued_at='2026-12-10T08:00:00-03:00',
         points=[dict(horizon_minutes=0, level_cm=100),dict(horizon_minutes=60,level_cm=160)])
I = dict(event_id=F['event_id'], station_id=STATION, environment='simulation',
         scenario=dict(scenario_id=SCENARIO,station_id=STATION,environment='simulation',atlas_sha256=ATLAS_HASH),
         selection_type='demo_threshold_not_flood_extent', selected_area_ids=[1,2], population_estimate=10,
         absolute_water_elevation_m=None, physical_water_arrival_time_minutes=None,
         is_hydraulic_flood_extent=False,external_public_alert_permitted=False)
P = dict(event_id=F['event_id'], station_id=STATION, scenario_id=SCENARIO, selected_area_ids=[1,2],
         recommendation_status='demonstrative_paths_only', principal={'candidate_id':'test-A'},
         alternative={'candidate_id':'test-B'}, **FLAGS)

class Fake:
    def __init__(self, impact=None, places=None, fail=None):
        self.impact = copy.deepcopy(I if impact is None else impact)
        self.places = copy.deepcopy(P if places is None else places)
        self.calls=[]; self.fail=fail
    def __call__(self, port, path, body):
        self.calls.append((port,path,body))
        if self.fail == port: raise OSError('offline')
        return self.impact if port == 8006 else self.places

def run(fake, **kw):
    args=dict(scenario_id=SCENARIO, forecast=copy.deepcopy(F)); args.update(kw)
    r=TerritorialAgent(fake).analyze(**args)
    assert all(r[k] is False for k in FLAGS)
    return r

def test_pass_original_report_and_flags():
    f=Fake(); r=run(f, origin={'longitude':-47,'latitude':-22},profile={'mobility':'walking'})
    assert r['status']=='completed' and r['impacto']==I and r['locais_seguros']==P
    assert f.calls[1][2]['territorial_report']==I
    assert f.calls[0][:2]==(8006,'/territorial/v2/analyze')
    assert f.calls[1][:2]==(8008,'/safe-places/recommend')

@pytest.mark.parametrize('scenario', ['anhumas','quilombo','atibaia',None])
def test_outside(scenario):
    f=Fake(); assert run(f,scenario_id=scenario)['status']=='out_of_coverage'; assert not f.calls

@pytest.mark.parametrize('change',[{'environment':'real'},{'station_id':'OTHER'},{'measurement_reference':'meters'},
    {'issued_at':'2026-12-10T08:00:00'},{'points':[]},{'points':[{'horizon_minutes':1,'level_cm':1}]}])
def test_invalid(change):
    f=Fake(); assert run(f,forecast={**F,**change})['status']=='invalid_input'; assert not f.calls

def test_impact_offline():
    f=Fake(fail=8006); r=run(f); assert r['status']=='unavailable' and len(f.calls)==1 and r['locais_seguros'] is None

def test_places_offline():
    r=run(Fake(fail=8008)); assert r['status']=='partial' and r['impacto']==I and r['locais_seguros'] is None

@pytest.mark.parametrize('change',[{'event_id':'other'},{'external_public_alert_permitted':True},{'scenario':{**I['scenario'],'atlas_sha256':'wrong'}}])
def test_impact_mismatch(change):
    f=Fake(impact={**I,**change}); assert run(f)['status']=='unavailable'; assert len(f.calls)==1

@pytest.mark.parametrize('change',[{'event_id':'other'},{'safe_routes_confirmed':True},{'selected_area_ids':[1]},{'recommendation_status':'origin_required'}])
def test_places_mismatch(change):
    r=run(Fake(places={**P,**change})); assert r['status']=='partial' and r['locais_seguros'] is None

@pytest.mark.parametrize('status',['origin_required','route_profile_not_supported','profile_incomplete'])
def test_no_recommendation(status):
    r=run(Fake(places={**P,'recommendation_status':status,'principal':None,'alternative':None})); assert r['status']=='completed' and r['locais_seguros']['principal'] is None
