import sys
from pathlib import Path
import hashlib
import json
import pytest
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"/"safe_places"))
import collect_candidates_pbf as p

def test_tag_filter():
    assert p.facility_tags({"name":"School","amenity":"school","other":"x"}) == {"name":"School","amenity":"school"}
    assert p.facility_tags({"name":"Gym","leisure":"sports_centre"})
    assert p.facility_tags({"name":"Hospital","amenity":"hospital"}) is None
    assert p.facility_tags({"amenity":"school"}) is None

def test_centres_and_bbox():
    inv=p.Inventory((-48,-24,-46,-21))
    inv.add("way",1,{"name":"test","amenity":"school"},[(-47.2,-22.9),(-47,-22.7)])
    inv.add("node",2,{"name":"far","amenity":"school"},[(-50,-22)])
    assert len(inv.result())==1
    assert inv.result()[0]["center"]["lon"]==pytest.approx(-47.1)

def test_missing_geometry():
    inv=p.Inventory((-48,-24,-46,-21))
    def broken():
        yield (-47,-22)
        raise ValueError("missing node")
    inv.add("way",1,{"name":"test","amenity":"school"},broken())
    assert inv.result()==[]
    assert inv.counts["invalid_geometry_way_in_extract"]==1

def test_offline_output(tmp_path,monkeypatch):
    x,y=p.c.PROJECT.transform(-47.06,-22.9)
    full=Point(x,y).buffer(20)
    monkeypatch.setattr(p.c,"load_atlas",lambda:({"atlas_sha256":p.c.ATLAS_SHA256,"scenario_id":"serafim_proenca"},{}))
    monkeypatch.setattr(p.c,"union_for",lambda *_:full)
    f=tmp_path/"dummy.pbf"; f.write_bytes(b"fixture")
    md5=hashlib.md5(b"fixture").hexdigest()
    mdt=tmp_path/"test.tif"
    with rasterio.open(mdt,"w",driver="GTiff",height=100,width=100,count=1,dtype="float32",crs="EPSG:31983",transform=from_origin(x-250,y+250,5,5),nodata=-9999) as ds:
        ds.write(np.full((100,100),650,dtype="float32"),1)
    def scan(_,bbox):
        inv=p.Inventory(bbox)
        for i,dx in [(1,0),(2,100)]:
            inv.add("node",i,{"name":f"Candidate {i}","amenity":"school"},[p.c.UNPROJECT.transform(x+dx,y)])
        return inv.result(),dict(inv.counts),None
    output=tmp_path/"out"
    stats=p.process(f,mdt,output,"https://example.invalid/fixture",expected_md5=md5,scanner=scan)
    assert stats["inside_static_atlas"]==1 and stats["shortlisted"]==1
    r=json.loads((output/"relatorio_coleta_issue8.json").read_text(encoding="utf-8"))
    assert r["osm_endpoint"] is None and r["osm_timestamp"] is None and r["pbf_source"]["provider_md5_verified"]
    fc=json.loads((output/"shelters.geojson").read_text(encoding="utf-8"))
    assert fc["features"][0]["properties"]["elevation_m"]==650
    assert fc["features"][0]["properties"]["capacity"] is None
    assert fc["features"][0]["properties"]["official_shelter_confirmed"] is False
    assert len(list(output.iterdir()))==8
    assert not r["safe_routes_confirmed"]

def test_wrong_md5(tmp_path,monkeypatch):
    f=tmp_path/"dummy.pbf"; f.write_bytes(b"fixture")
    monkeypatch.setattr(p.c,"load_atlas",lambda:({},{}))
    monkeypatch.setattr(p.c,"union_for",lambda *_:Point(290000,7460000).buffer(20))
    with pytest.raises(ValueError,match="MD5 mismatch"):
        p.process(f,f,tmp_path/"out","https://example.invalid",expected_md5="0"*32)

def test_real_osmium_parser_small_xml(tmp_path):
    # Runs on Windows after installing osmium; no network and no real facility.
    pytest.importorskip("osmium")
    src=tmp_path/"sample.osm"
    src.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6" generator="fixture">
<node id="1" lat="-22.9" lon="-47.1" version="1"><tag k="name" v="Example school"/><tag k="amenity" v="school"/></node>
<node id="2" lat="-22.8" lon="-47.0" version="1"/>
<node id="3" lat="-22.8" lon="-47.1" version="1"/>
<way id="10" version="1"><nd ref="2"/><nd ref="3"/><tag k="name" v="Example gym"/><tag k="leisure" v="sports_centre"/></way>
</osm>""",encoding="utf-8")
    records,_,_=p.scan_pbf(src,(-48,-24,-46,-21))
    assert [(d["type"],d["id"]) for d in records]==[("node",1),("way",10)]
