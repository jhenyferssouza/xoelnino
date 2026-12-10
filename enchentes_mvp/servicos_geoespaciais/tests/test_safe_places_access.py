import json
import networkx as nx
import pytest
from shapely.geometry import Point, box
from scripts.safe_places.audit_connect_road_graph import (
    T, anchors, feature_stream, area_ids, components
)

def sample():
    g=nx.MultiDiGraph()
    for n,lon in [("a",-47.05),("b",-47.0499),("c",-47.0498)]:
        x,y=T.transform(lon,-22.9)
        g.add_node(n,lon=lon,lat=-22.9,x=x,y=y)
    g.add_edge("a","b",key="1",intersects_static_atlas=False)
    g.add_edge("b","a",key="2",intersects_static_atlas=False)
    g.add_edge("b","c",key="3",intersects_static_atlas=True)
    f={"type":"Feature","geometry":{"type":"Point","coordinates":[-47.05001,-22.9]},
       "properties":{"candidate_id":"demo","name":"Demo"}}
    return g,f

def test_geometric_options_not_inserted():
    g,f=sample()
    p,l,s,c=anchors(g,Point(0,0),[f])
    assert len(p)==2 and len(l)==2 and s[0]["options"]==2
    assert p[0]["properties"]["graph_node_id"]=="a"
    assert not p[0]["properties"]["connector_traversable_confirmed"]
    assert g.number_of_edges()==3 and c["directed_edges"]==2

def test_distance_limit():
    g,f=sample()
    p,l,s,c=anchors(g,Point(0,0),[f],max_distance=.1)
    assert not p and not l and s[0]["status"]=="no_geometric_option"

def test_touch_rejects_connector():
    g,f=sample();x,y=T.transform(*f["geometry"]["coordinates"])
    p,l,s,c=anchors(g,Point(x,y),[f])
    assert not p

def test_no_incoming():
    g,f=sample();g.remove_edge("b","a","2")
    p,l,s,c=anchors(g,Point(0,0),[f])
    assert [x["properties"]["graph_node_id"] for x in p]==["b"]

def test_option_limit():
    g,f=sample();p,l,s,c=anchors(g,Point(0,0),[f],max_options=1)
    assert len(p)==1

def test_invalid_parameters():
    g,f=sample()
    with pytest.raises(ValueError):anchors(g,Point(0,0),[f],max_distance=501)

def test_stream(tmp_path):
    f=tmp_path/"x.geojson";item={"type":"Feature","properties":{},"geometry":None}
    f.write_text('{"type":"FeatureCollection","features":['+json.dumps(item)+',\n'+json.dumps(item)+']}\n',encoding="utf-8")
    assert list(feature_stream(f))==[item,item]
    f.write_text('{"type":"FeatureCollection","features":['+json.dumps(item)+',\n',encoding="utf-8")
    with pytest.raises(ValueError):list(feature_stream(f))

def test_components_and_area_ids():
    g,f=sample();c,s=components(g)
    assert s==[3] and c["a"]==1
    assert area_ids("1,2")=={"1","2"} and area_ids("")==set()
