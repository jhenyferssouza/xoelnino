from pathlib import Path
import sys
import json
import csv
import hashlib
import pytest
import networkx as nx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"/"safe_places"))
import build_road_graph as b
from shapely.geometry import LineString, Polygon, mapping

@pytest.mark.parametrize("tags,expected",[
 ({"highway":"residential"},(1,-1)),
 ({"highway":"motorway","foot":"yes"},()),
 ({"highway":"construction"},()),
 ({"highway":"service","access":"private"},()),
 ({"highway":"service","access":"private","foot":"yes"},(1,-1)),
 ({"highway":"footway","oneway":"yes"},(1,-1)),
 ({"highway":"footway","oneway:foot":"-1"},(-1,)),
 ({"highway":"footway","foot:conditional":"no @ (wet)"},()),
 ({"highway":"footway","foot:forward":"no"},(-1,)),
 ({"highway":"footway","foot:forward":"no","foot:backward":"no"},()),
 ({"highway":"pedestrian","area":"yes"},()),
])
def test_policy(tags,expected):
    assert b.pedestrian_policy(tags)[0]==expected

def test_node_barrier():
    assert b.blocked_node({"barrier":"gate"})
    assert b.blocked_node({"foot":"no"})
    assert not b.blocked_node({})

def sample():
    nodes={1:(-47.05,-22.85,{}),2:(-47.049,-22.85,{}),3:(-47.048,-22.85,{}),
           4:(-47.049,-22.851,{}),5:(-47.049,-22.849,{}),6:(-47.047,-22.85,{"barrier":"gate"})}
    ways={10:([1,2,3],{"highway":"residential","bridge":"yes"}),
          11:([4,5],{"highway":"footway","oneway:foot":"yes"}),
          12:([3,6],{"highway":"service"})}
    a={1:{"geometry":mapping(Polygon([(-47.0495,-22.8502),(-47.0485,-22.8502),(-47.0485,-22.8498),(-47.0495,-22.8498)]))}}
    return nodes,ways,a
def test_build_and_roundtrip(tmp_path):
    n,w,a=sample()
    r=b.build(n,w,a,tmp_path/"out",{"atlas_sha256":"synthetic","pbf_sha256":"synthetic"})
    assert r["counts"]["physical_segments"]==4
    assert r["counts"]["directed_edges"]==5
    assert r["counts"]["weak_components"]==2
    assert r["counts"]["segments_intersecting_static_atlas"]==3
    assert r["counts"]["excluded_segments"]==1
    assert r["routing_ready"] is False
    out=tmp_path/"out"
    g=nx.read_graphml(out/"road_network.graphml.gz",node_type=int,edge_key_type=str,force_multigraph=True)
    assert g.has_edge(4,5) and not g.has_edge(5,4)
    assert not nx.has_path(g,1,5) # geometric crossing is not an OSM connection
    assert all(d["intersects_static_atlas"] for _,_,d in g.edges(data=True))
    fc=json.loads((out/"road_edges.geojson").read_text(encoding="utf-8"))
    assert len(fc["features"])==4
    assert len(list(csv.DictReader((out/"road_area_intersections.csv").open())))==3
    assert r["files"]["road_nodes.geojson"]["sha256"]==b.digest(out/"road_nodes.geojson")
def test_missing_references(tmp_path):
    n,w,a=sample();del n[2]
    with pytest.raises(ValueError,match="Referencias"):
        b.build(n,w,a,tmp_path/"bad",{"atlas_sha256":"x","pbf_sha256":"y"})
def test_wrong_pbf(tmp_path):
    p=tmp_path/"bad.pbf";p.write_bytes(b"bad")
    r=tmp_path/"report.json"
    r.write_text(json.dumps({"atlas_sha256":"a","scenario_id":"s","environment":"simulation",
      "candidates_inside_bbox":20,"counts":{"relations_written":0},"output_pbf":{"sha256":b.PBF_SHA,"bytes":3}}))
    with pytest.raises(ValueError,match="PBF diferente"):
        b.validate_inputs(p,r,{"atlas_sha256":"a","scenario_id":"s"})
def test_real_osmium_small_xml(tmp_path):
    pytest.importorskip("osmium")
    p=tmp_path/"tiny.osm"
    p.write_text('<osm version="0.6"><node id="1" lat="-22.85" lon="-47.05"><tag k="barrier" v="gate"/></node><node id="2" lat="-22.85" lon="-47.04"/><way id="10"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/></way></osm>',encoding="utf-8")
    n,w=b.scan_osmium(p)
    assert len(n)==2 and n[1][2]["barrier"]=="gate"
    assert w[10]==([1,2],{"highway":"residential"})
