import pytest
import networkx as nx
from shapely.geometry import Point, GeometryCollection
from fastapi.testclient import TestClient
from agents.safe_places import recommendation as r, catalog as c
from agents.safe_places.api import app

@pytest.fixture
def fixture(monkeypatch):
    cfg,areas=c.load_atlas()
    report={"event_id":"TEST-04","station_id":cfg["station_id"],"issued_at":"2026-12-07T12:00:00-03:00",
      "environment":"simulation","scenario":cfg,"selection_type":"demo_threshold_not_flood_extent",
      "selected_area_ids":[],"absolute_water_elevation_m":None,"physical_water_arrival_time_minutes":None,
      "is_hydraulic_flood_extent":False,"external_public_alert_permitted":False}
    coords={"start":(-47.06,-22.89),"a":(-47.059,-22.89),"b":(-47.058,-22.89),"c":(-47.057,-22.89)}
    g=nx.MultiDiGraph()
    for n,(lon,lat) in coords.items():
        x,y=c.PROJECT.transform(lon,lat); g.add_node(n,lon=lon,lat=lat,x=x,y=y)
    for u,v,k,ids in [("start","a","a",set()),("a","b","b",{1}),("b","c","c",set())]:
        g.add_edge(u,v,key=k,edge_id=k,length_m=100.,_area_set=frozenset(ids))
    candidates={n:{"geometry":{"type":"Point","coordinates":list(coords[n])},
        "properties":{"candidate_id":n,"name":n,"elevation_m":650}} for n in ("a","b","c")}
    sim={n:dict(candidate_id=n,available=True,capacity=50,occupancy=10,accessible=True,
        pets_allowed=True,source="synthetic_fixture_not_observed") for n in candidates}
    options={n:[{"graph_node_id":n,"connector_distance_m":10.}] for n in candidates}
    origin=Point(g.nodes["start"]["x"],g.nodes["start"]["y"])
    monkeypatch.setattr(c,"union_for",lambda areas,ids:GeometryCollection())
    monkeypatch.setattr(r,"bundle",lambda:(g,candidates,sim,options,origin.buffer(1),areas))
    req={"territorial_report":report,"origin":{"longitude":coords["start"][0],"latitude":coords["start"][1]},
         "profile":{"party_size":3,"mobility":"walking","needs_accessible_destination":False,"pets_count":1}}
    return req,sim,origin

def run(req):
    res=TestClient(app).post("/safe-places/recommend",json=req)
    assert res.status_code==200,res.text
    return res.json()

def test_two_paths(fixture):
    req,*_=fixture; d=run(req)
    assert d["principal"]["candidate_id"]!=d["alternative"]["candidate_id"]
    assert not d["principal"]["includes_unverified_connector"] and not d["safe_routes_confirmed"]

def test_dynamic_exclusion(fixture):
    req,*_=fixture; req["territorial_report"]["selected_area_ids"]=[1]
    d=run(req); assert d["principal"]["candidate_id"]=="a" and d["alternative"] is None

def test_capacity(fixture):
    req,sim,_=fixture; sim["a"]["capacity"]=sim["a"]["occupancy"]
    assert run(req)["principal"]["candidate_id"]!="a"

def test_pets(fixture):
    req,sim,_=fixture
    for row in sim.values(): row["pets_allowed"]=False
    assert run(req)["recommendation_status"]=="no_demonstrative_alternative"

@pytest.mark.parametrize("mobility",["wheelchair","reduced","unknown","assisted"])
def test_profile(fixture,mobility):
    req,*_=fixture; req["profile"]["mobility"]=mobility
    assert run(req)["recommendation_status"]=="route_profile_not_supported"

def test_missing_origin(fixture):
    req,*_=fixture; req["origin"]=None
    assert run(req)["recommendation_status"]=="origin_required"

def test_origin_inside(fixture,monkeypatch):
    req,_,origin=fixture
    req["territorial_report"]["selected_area_ids"]=[1]
    monkeypatch.setattr(c,"union_for",lambda areas,ids:origin.buffer(1))
    assert run(req)["recommendation_status"]=="origin_inside_restriction"

def test_unknown_profile(fixture):
    req,*_=fixture; req["profile"]["pets_count"]=None
    assert run(req)["recommendation_status"]=="profile_incomplete"

def test_real_event(fixture):
    req,*_=fixture; req["territorial_report"]["environment"]="real"
    assert TestClient(app).post("/safe-places/recommend",json=req).status_code==422

def test_missing_simulation():
    with pytest.raises(ValueError):
        r.simulation_records({"environment":"simulation","atlas_sha256":c.ATLAS_SHA256,"records":[]},["a"])

def test_wrong_hash(tmp_path):
    (tmp_path/"file").write_bytes(b"data")
    with pytest.raises(ValueError):
        r.checked_file(tmp_path,"file",{"bytes":4,"sha256":"wrong"})
