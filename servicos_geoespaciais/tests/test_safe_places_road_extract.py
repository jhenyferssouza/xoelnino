from pathlib import Path
import pytest
from scripts.safe_places import extract_road_pbf as r

def test_bbox():
    b=(-47.2,-23,-46.9,-22.7)
    assert r.inside(-47.2,-23,b)
    assert not r.inside(-47.3,-23,b)

def test_way_selection_preserves_boundary_refs():
    assert r.select_way({"highway":"residential"},[99,1,100],{1})
    assert not r.select_way({"highway":"residential"},[99,100],{1})
    assert not r.select_way({"building":"yes"},[1,2],{1})
    assert not r.select_way({"highway":"footway"},[1],{1})

def test_memory_guard():
    s=set()
    r.add_limited(s,1,1,"test")
    r.add_limited(s,1,1,"test")
    with pytest.raises(MemoryError):
        r.add_limited(s,2,1,"test")

def test_reference_mismatch():
    with pytest.raises(ValueError,match="faltantes=1"):
        r.assert_same({1,2},{1},"test")

def test_reject_wrong_source(tmp_path):
    p=tmp_path/r.PBF_NAME
    p.write_bytes(b"not the homologated snapshot")
    with pytest.raises(ValueError,match="PBF divergente"):
        r.verify_source(p)

def test_real_osmium_extract(tmp_path):
    pytest.importorskip("osmium")
    p=tmp_path/"small.osm"
    p.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6" generator="fixture">
<node id="1" version="1" lon="-47.01" lat="-22.9"/>
<node id="2" version="1" lon="-47.00" lat="-22.9"/>
<node id="3" version="1" lon="-46.99" lat="-22.9"/>
<node id="4" version="1" lon="-46.98" lat="-22.9"/>
<node id="5" version="1" lon="-47.00" lat="-22.91"/>
<way id="10" version="1"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="residential"/><tag k="name" v="Test"/></way>
<way id="11" version="1"><nd ref="3"/><nd ref="4"/><tag k="highway" v="service"/></way>
<way id="12" version="1"><nd ref="2"/><nd ref="5"/><tag k="building" v="yes"/></way>
</osm>""",encoding="utf-8")
    out=tmp_path/"local.osm.pbf"
    d=r.extract(p,out,(-47.005,-22.905,-46.995,-22.895))
    assert d["ways_written"]==1
    assert d["nodes_written"]==3
    assert d["nodes_referenced_outside_bbox"]==2
    assert d["missing_node_references"]==0
    assert out.stat().st_size>0
