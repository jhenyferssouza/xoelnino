import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from agents.safe_places import catalog as c
from agents.safe_places.api import app

client=TestClient(app)
@pytest.fixture
def report(monkeypatch,tmp_path):
    monkeypatch.setattr(c,"CATALOG",tmp_path/"shelters.geojson")
    cfg,areas=c.load_atlas()
    return dict(event_id="EVT-DEMO-006", station_id=cfg["station_id"], issued_at="2026-11-25T10:00:00-03:00",
                environment="simulation",scenario=cfg,selection_type="demo_threshold_not_flood_extent",
                selected_area_ids=list(areas)[:2],absolute_water_elevation_m=None,
                physical_water_arrival_time_minutes=None,is_hydraulic_flood_extent=False,
                external_public_alert_permitted=False)

def test_health_before_collection(report):
    r=client.get("/health"); assert r.status_code==200
    assert r.json()["status"]=="degraded" and not r.json()["routing_ready"]
    assert client.get("/safe-places/shelters").status_code==503

def test_context_not_recommendation(report):
    r=client.post("/safe-places/context",json={"territorial_report":report})
    assert r.status_code==200
    d=r.json(); assert d["selected_area_ids"]==report["selected_area_ids"]
    assert d["principal"] is None and d["alternative"] is None
    assert d["external_public_alert_permitted"] is False

@pytest.mark.parametrize("key,value",[("environment","real"),("station_id","INVALID"),
    ("selected_area_ids",[999999]),("selected_area_ids",[1,1]),("absolute_water_elevation_m",620),
    ("external_public_alert_permitted",True),("is_hydraulic_flood_extent",True)])
def test_reject_invalid(report,key,value):
    report[key]=value
    assert client.post("/safe-places/context",json={"territorial_report":report}).status_code==422

def test_reject_wrong_hash(report):
    report["scenario"]["atlas_sha256"]="x"
    assert client.post("/safe-places/context",json={"territorial_report":report}).status_code==422

def test_empty_selection(report):
    report["selected_area_ids"]=[]
    assert client.post("/safe-places/context",json={"territorial_report":report}).status_code==200

def test_candidate_catalog(report):
    _,areas=c.load_atlas()
    from shapely.geometry import shape
    p=shape(next(iter(areas.values()))["geometry"]).representative_point()
    fc={"type":"FeatureCollection","atlas_sha256":report["scenario"]["atlas_sha256"],"features":[
        {"type":"Feature","geometry":{"type":"Point","coordinates":[p.x,p.y]},
         "properties":{"candidate_id":"fixture-only","official_shelter_confirmed":False}}]}
    c.CATALOG.write_text(json.dumps(fc),encoding="utf-8")
    assert client.get("/safe-places/shelters").status_code==200
    assert client.get("/safe-places/shelters/fixture-only").status_code==200
    assert client.get("/safe-places/shelters/missing").status_code==404
    d=client.post("/safe-places/context",json={"territorial_report":report}).json()
    assert d["candidates"][0]["intersects_selected_areas"]
    assert d["candidates"][0]["eligibility"]=="not_assessed"
    fc["atlas_sha256"]="bad";c.CATALOG.write_text(json.dumps(fc),encoding="utf-8")
    assert client.get("/health").status_code==503

def test_no_origin_outside_pilot(report):
    assert client.post("/safe-places/context",json={"territorial_report":report,
        "origin":{"longitude":0,"latitude":0}}).status_code==422

# Regression tests for Git autocrlf on Windows. Real homologated Atlas bytes,
# with no modification of the original tracked file.
@pytest.mark.parametrize("checkout", ["lf", "crlf"])
def test_atlas_checkout_preserved(monkeypatch, tmp_path, checkout):
    original = c.ATLAS.read_bytes()
    canonical = c.canonical_atlas_bytes(original, c.ATLAS_SHA256)
    raw = canonical if checkout == "lf" else canonical.replace(b"\n", b"\r\n")
    p = tmp_path / "atlas.geojson"
    p.write_bytes(raw)
    monkeypatch.setattr(c, "ATLAS", p)
    cfg, areas = c.load_atlas()
    assert cfg["atlas_sha256"] == c.ATLAS_SHA256
    assert len(areas) == 171
    assert p.read_bytes() == raw

@pytest.mark.parametrize("checkout", ["lf", "crlf"])
def test_atlas_changed_content_rejected(monkeypatch, tmp_path, checkout):
    canonical = c.canonical_atlas_bytes(c.ATLAS.read_bytes(), c.ATLAS_SHA256)
    # Valid JSON, but a changed byte stream is not homologated.
    raw = canonical + b" "
    if checkout == "crlf":
        raw = raw.replace(b"\n", b"\r\n")
    p = tmp_path / "atlas.geojson"
    p.write_bytes(raw)
    monkeypatch.setattr(c, "ATLAS", p)
    with pytest.raises(ValueError):
        c.load_atlas()
    assert p.read_bytes() == raw

def test_atlas_unapproved_config_rejected(monkeypatch, tmp_path):
    import hashlib
    raw = c.ATLAS.read_bytes()
    cfg = c.read(c.CONFIG)
    cfg["atlas_sha256"] = hashlib.sha256(raw + b" ").hexdigest()
    p = tmp_path / "atlas.geojson"
    p.write_bytes(raw + b" ")
    config = tmp_path / "scenario.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    monkeypatch.setattr(c, "ATLAS", p)
    monkeypatch.setattr(c, "CONFIG", config)
    with pytest.raises(ValueError):
        c.load_atlas()
