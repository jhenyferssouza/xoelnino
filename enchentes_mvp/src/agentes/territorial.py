"""Academic facade for the already validated geospatial engines.

Stage 4 accepts an explicitly normalized forecast. The monitor/forecast adapter
and migration of legacy consumers are deliberately separate stages.
"""
from datetime import datetime
import json
import math
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError

SCENARIO = 'serafim_proenca'
STATION = 'WOKWI-RIO-01'
ATLAS_HASH = '0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4'
FLAGS = dict(external_public_alert_permitted=False, safe_routes_confirmed=False,
             official_shelters_confirmed=False, operational_dispatch_enabled=False,
             is_hydraulic_flood_extent=False)

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(port, route, body):
    # Fixed loopback only, no proxy, no redirects, no credentials.
    req = Request(f'http://127.0.0.1:{port}{route}',
                  data=json.dumps(body, allow_nan=False).encode('utf-8'),
                  headers={'Content-Type': 'application/json'}, method='POST')
    with build_opener(ProxyHandler({}), _NoRedirect()).open(req, timeout=240) as response:
        return json.loads(response.read().decode('utf-8'))


def _valid_forecast(f):
    if not isinstance(f, dict) or f.get('environment') != 'simulation' or f.get('station_id') != STATION or f.get('measurement_reference') != 'relative_sensor_cm':
        return False
    if not isinstance(f.get('event_id'), str) or len(f['event_id']) < 3:
        return False
    try:
        if datetime.fromisoformat(f['issued_at']).utcoffset() is None:
            return False
    except (KeyError, TypeError, ValueError):
        return False
    points = f.get('points')
    if not isinstance(points, list) or not points:
        return False
    prior = -1
    for point in points:
        if not isinstance(point, dict):
            return False
        h, level = point.get('horizon_minutes'), point.get('level_cm')
        if type(h) not in (int, float) or type(level) not in (int, float):
            return False
        if not (math.isfinite(h) and math.isfinite(level) and 0 <= h <= 360 and h > prior and level >= 0):
            return False
        prior = h
    return points[0]['horizon_minutes'] == 0


def _matching_impact(r, f):
    if not isinstance(r, dict) or not isinstance(r.get('scenario'), dict):
        return False
    cfg = r['scenario']
    ids = r.get('selected_area_ids')
    return (r.get('environment') == 'simulation' and r.get('event_id') == f['event_id']
            and r.get('station_id') == STATION
            and r.get('selection_type') == 'demo_threshold_not_flood_extent'
            and cfg.get('scenario_id') == SCENARIO and cfg.get('station_id') == STATION
            and cfg.get('atlas_sha256') == ATLAS_HASH and cfg.get('environment') == 'simulation'
            and r.get('external_public_alert_permitted') is False
            and r.get('is_hydraulic_flood_extent') is False
            and 'absolute_water_elevation_m' in r and r['absolute_water_elevation_m'] is None
            and 'physical_water_arrival_time_minutes' in r and r['physical_water_arrival_time_minutes'] is None
            and isinstance(ids, list) and all(type(i) is int for i in ids)
            and len(ids) == len(set(ids)))


def _matching_places(r, impact):
    return (isinstance(r, dict) and r.get('event_id') == impact['event_id']
            and r.get('station_id') == STATION and r.get('scenario_id') == SCENARIO
            and r.get('selected_area_ids') == impact['selected_area_ids']
            and all(r.get(k) is False for k in ('safe_routes_confirmed', 'official_shelters_confirmed',
                                                'external_public_alert_permitted', 'operational_dispatch_enabled'))
            and isinstance(r.get('recommendation_status'), str)
            and 'principal' in r and 'alternative' in r
            and (r['recommendation_status'] == 'demonstrative_paths_only'
                 or (r['principal'] is None and r['alternative'] is None)))


class TerritorialAgent:
    def __init__(self, transport=None):
        self._transport = transport or _post

    def analyze(self, *, scenario_id, forecast, origin=None, profile=None,
                restriction_mode='event_selected', min_destination_distance_m=50):
        """Return original reports, without inventing legacy UI fields or sending alerts."""
        result = dict(status='not_started', scenario_id=scenario_id, environment='simulation',
                      impacto=None, locais_seguros=None, error_code=None, **FLAGS)
        if scenario_id != SCENARIO:
            return {**result, 'status': 'out_of_coverage', 'error_code': 'unsupported_scenario'}
        if not _valid_forecast(forecast):
            return {**result, 'status': 'invalid_input', 'error_code': 'invalid_simulation_forecast'}
        if origin is not None and not isinstance(origin, dict) or profile is not None and not isinstance(profile, dict):
            return {**result, 'status': 'invalid_input', 'error_code': 'invalid_origin_or_profile'}
        if restriction_mode not in ('event_selected', 'all_atlas') or type(min_destination_distance_m) not in (int, float) or not math.isfinite(min_destination_distance_m) or not 0 <= min_destination_distance_m <= 500:
            return {**result, 'status': 'invalid_input', 'error_code': 'invalid_restriction'}
        result['event_id'] = forecast['event_id']
        try:
            impact = self._transport(8006, '/territorial/v2/analyze', forecast)
        except (OSError, ValueError, TypeError, URLError):
            return {**result, 'status': 'unavailable', 'error_code': 'impact_service_error'}
        if not _matching_impact(impact, forecast):
            return {**result, 'status': 'unavailable', 'error_code': 'impact_contract_mismatch'}
        result['impacto'] = impact
        body = dict(territorial_report=impact, origin=origin, restriction_mode=restriction_mode,
                    min_destination_distance_m=min_destination_distance_m)
        if profile is not None:
            body['profile'] = profile
        try:
            places = self._transport(8008, '/safe-places/recommend', body)
        except (OSError, ValueError, TypeError, URLError):
            return {**result, 'status': 'partial', 'error_code': 'safe_places_service_error'}
        if not _matching_places(places, impact):
            return {**result, 'status': 'partial', 'error_code': 'safe_places_contract_mismatch'}
        return {**result, 'status': 'completed', 'locais_seguros': places}
