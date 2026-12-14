import json, sqlite3
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agents.safe_places import helpdesk as h, recommendation as r, catalog as c
from agents.safe_places.api import app

@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv("SAFE_PLACES_HELP_DB",str(tmp_path/"test.sqlite"))
    monkeypatch.setenv("SAFE_PLACES_SIMULATION_TOKEN","t"*40)
    cfg,areas=c.load_atlas()
    report={"event_id":"TEST-05","station_id":cfg["station_id"],"issued_at":"2026-12-07T12:00:00-03:00",
        "environment":"simulation","scenario":cfg,"selection_type":"demo_threshold_not_flood_extent",
        "selected_area_ids":[],"absolute_water_elevation_m":None,"physical_water_arrival_time_minutes":None,
        "is_hydraulic_flood_extent":False,"external_public_alert_permitted":False}
    profile={"party_size":3,"mobility":"walking","needs_accessible_destination":False,"pets_count":1}
    request={"environment":"simulation","client_request_id":str(uuid4()),"territorial_report":report,
             "profile":profile,"urgency":"low","reason":"mobility_support"}
    sim={"a":{"candidate_id":"a","available":True,"capacity":20,"occupancy":5,"accessible":True,
             "pets_allowed":True,"source":"synthetic_fixture_not_observed"}}
    monkeypatch.setattr(h,"baseline",lambda:sim)
    client=TestClient(app,headers={"X-Simulation-Token":"t"*40})
    return client,request,sim,tmp_path

def create(client,request):
    res=client.post("/safe-places/help-requests",json=request)
    assert res.status_code==201,res.text
    return res.json()

def test_token(setup):
    assert TestClient(app).get("/safe-places/help-requests").status_code==401

def test_order_and_persistence(setup):
    client,req,_,path=setup
    a=create(client,req)
    req["client_request_id"]=str(uuid4());req["urgency"]="high";req["profile"]["mobility"]="reduced"
    b=create(client,req)
    rows=TestClient(app,headers={"X-Simulation-Token":"t"*40}).get("/safe-places/help-requests").json()["requests"]
    assert [x["id"] for x in rows]==[b["id"],a["id"]]
    assert b["priority"]==85 and not b["real_dispatch_performed"]
    assert (path/"test.sqlite").exists()

def test_idempotency(setup):
    client,req,*_=setup
    a=create(client,req);b=create(client,req)
    assert a["id"]==b["id"] and b["idempotent_replay"]
    req["urgency"]="high"
    assert client.post("/safe-places/help-requests",json=req).status_code==409
    assert client.get("/safe-places/help-requests").json()["total"]==1

def test_transition_and_audit(setup):
    client,req,*_=setup;a=create(client,req);url="/safe-places/help-requests/"+a["id"]
    def patch(status,v):return client.patch(url,json={"environment":"simulation","expected_version":v,"status":status})
    assert patch("completed",1).status_code==409
    assert patch("in_progress",1).json()["version"]==2
    assert patch("completed",1).status_code==409
    assert patch("completed",2).json()["status"]=="completed"
    assert patch("cancelled",3).status_code==409
    assert len(client.get(url).json()["history"])==3

def test_filter(setup):
    client,req,*_=setup;create(client,req)
    assert client.get("/safe-places/help-requests?status=pending&event_id=TEST-05").json()["total"]==1
    assert client.get("/safe-places/help-requests?status=completed").json()["total"]==0

def test_no_real_event_or_personal_fields(setup):
    client,req,*_=setup
    req["environment"]="real"
    assert client.post("/safe-places/help-requests",json=req).status_code==422
    req["environment"]="simulation";req["name"]="fictitious"
    assert client.post("/safe-places/help-requests",json=req).status_code==422

def test_mismatched_station(setup):
    client,req,*_=setup;req["territorial_report"]["station_id"]="different"
    assert client.post("/safe-places/help-requests",json=req).status_code==422

def test_status_overlay(setup):
    client,_,sim,_=setup
    url="/safe-places/shelters/a/status"
    body={"environment":"simulation","expected_version":0,"available":False,"capacity":20,"occupancy":20}
    res=client.patch(url,json=body);assert res.status_code==200,res.text
    assert sim["a"]["available"] and sim["a"]["occupancy"]==5
    effective=h.effective_simulation(sim)
    assert not effective["a"]["available"] and effective["a"]["occupancy"]==20
    assert r.operational_reason(effective["a"],h.UserProfile())=="simulated_unavailable"
    assert client.patch(url,json=body).status_code==409
    assert client.get("/safe-places/operational-status").json()["records"][0]["status_version"]==1

def test_invalid_occupancy(setup):
    client,*_=setup
    assert client.patch("/safe-places/shelters/a/status",json={"environment":"simulation",
        "expected_version":0,"available":True,"capacity":10,"occupancy":11}).status_code==422

def test_fixture_mismatch(setup):
    client,_,sim,_=setup
    assert client.patch("/safe-places/shelters/a/status",json={"environment":"simulation",
        "expected_version":0,"available":True,"capacity":20,"occupancy":10}).status_code==200
    sim["a"]["capacity"]=21
    assert client.get("/safe-places/operational-status").status_code==503

def test_guidance(setup):
    client,req,*_=setup;req["profile"]["mobility"]="wheelchair"
    res=client.post("/safe-places/guidance",json={"environment":"simulation","profile":req["profile"],
            "recommendation_status":"route_profile_not_supported"})
    assert res.status_code==200
    d=res.json();assert d["offer_simulated_help_request"] and not d["automatic_help_request_created"]
    assert len(d["items"])==6
    assert client.get("/safe-places/help-requests").json()["total"]==0

def test_db_missing(setup,monkeypatch):
    client,*_=setup;monkeypatch.delenv("SAFE_PLACES_HELP_DB")
    assert client.get("/safe-places/help-requests").status_code==503

def test_recommend_endpoint_reads_overrides(setup,monkeypatch):
    import networkx as nx
    from shapely.geometry import GeometryCollection,Point
    client,req,sim,_=setup
    cfg,areas=c.load_atlas()
    g=nx.MultiDiGraph()
    coords=[(-47.06,-22.89),(-47.059,-22.89)]
    for n,(lon,lat) in zip(["start","a"],coords):
        x,y=c.PROJECT.transform(lon,lat);g.add_node(n,lon=lon,lat=lat,x=x,y=y)
    g.add_edge("start","a",key="a",edge_id="a",length_m=100.,_area_set=frozenset())
    candidates={"a":{"geometry":{"type":"Point","coordinates":list(coords[1])},"properties":{"candidate_id":"a","name":"a","elevation_m":650}}}
    origin=Point(g.nodes["start"]["x"],g.nodes["start"]["y"])
    monkeypatch.setattr(c,"union_for",lambda *args:GeometryCollection())
    monkeypatch.setattr(r,"bundle",lambda:(g,candidates,sim,{"a":[{"graph_node_id":"a","connector_distance_m":10.}]},origin.buffer(1),areas))
    body={"territorial_report":req["territorial_report"],"origin":{"longitude":coords[0][0],"latitude":coords[0][1]},"profile":req["profile"]}
    assert client.post("/safe-places/recommend",json=body).json()["principal"]["candidate_id"]=="a"
    assert client.patch("/safe-places/shelters/a/status",json={"environment":"simulation",
        "expected_version":0,"available":False,"capacity":20,"occupancy":5}).status_code==200
    result=client.post("/safe-places/recommend",json=body).json()
    assert result["recommendation_status"]=="no_demonstrative_alternative"
    assert result["operational_data_source"]=="synthetic_fixture_with_local_overrides"
