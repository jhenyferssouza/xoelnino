import json
from pathlib import Path
from fastapi.testclient import TestClient
from agents.territorial.api import app

client=TestClient(app)
BASE=Path(__file__).resolve().parents[1]
def forecast():
    return json.loads((BASE/"forecast_demo.json").read_text(encoding="utf-8"))
def post(p):
    return client.post("/territorial/v2/analyze",json=p)
def test_summary():
    r=client.get("/territorial/atlas/v2/summary")
    assert r.status_code==200
    assert r.json()["ubs_count"]==69
    assert r.json()["external_public_alert_permitted"] is False
def test_layers():
    assert len(client.get("/territorial/atlas/v2/streets").json()["features"])==905
    assert len(client.get("/territorial/atlas/v2/localities").json()["utb_intersections"]["features"])==245
    assert len(client.get("/territorial/atlas/v2/facilities").json()["education_candidates"]["features"])==18
    assert len(client.get("/territorial/atlas/v2/vulnerability").json()["features"])==171
def test_area_null():
    r=client.get("/territorial/atlas/v2/areas/8").json()
    assert r["demography"]["criancas_est_parcial"] is None
    assert client.get("/territorial/atlas/v2/areas/999999").status_code==404
def test_demo_selection():
    r=post(forecast())
    assert r.status_code==200
    d=r.json()
    assert len(d["selected_area_ids"])==112
    assert len(set(d["selected_area_ids"]))==112
    times=[x["threshold_crossing_minutes"] for x in d["areas"]]
    assert times==sorted(times)
    assert d["physical_water_arrival_time_minutes"] is None
    assert d["external_public_alert_permitted"] is False
    assert abs(d["population_estimate"]-6115.9)<1
def test_no_selection():
    p=forecast()
    for point in p["points"]: point["level_cm"]=80
    d=post(p).json()
    assert d["selected_area_ids"]==[]
    assert d["population_estimate"]==0
    assert d["children_0_4"]["estimate"] is None
    assert d["ubs_nearby_1km"]==[]
def test_full_selection():
    p=forecast()
    for point in p["points"]: point["level_cm"]=350
    d=post(p).json()
    assert len(d["selected_area_ids"])==171
    assert abs(d["population_estimate"]-13931.19)<0.01
    assert abs(d["children_0_4"]["estimate"]-603.24)<0.01
    assert abs(d["older_people_60_plus"]["estimate"]-2890.77)<0.01
    assert len(d["ubs_nearby_1km"])==8
def test_reject_unknown():
    p=forecast(); p["station_id"]="INVALID"
    assert post(p).status_code==422
def test_reject_real():
    p=forecast(); p["environment"]="real"
    assert post(p).status_code==422
