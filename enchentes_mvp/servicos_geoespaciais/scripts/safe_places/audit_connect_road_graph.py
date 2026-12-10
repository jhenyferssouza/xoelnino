"""Issue 8: audit the experimental road graph and inventory hypothetical access links.
Not navigation or emergency routing. Never inserts connectors into the graph.
"""
from pathlib import Path
import argparse, csv, hashlib, json, math
from collections import Counter
import networkx as nx
import numpy as np
from pyproj import Transformer
from shapely.geometry import Point, LineString, shape, mapping
from shapely.ops import transform, unary_union

ATLAS_HASH="0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4"
PBF_HASH="1925e8b04a302491e5976b657b49d7aca9b3a03f5dabd2fd7951e018aec44962"
CAT_HASH="6b341e49a6c7f574e9f2d315d99bcace64b2d7ae2bca704693875f9ae2f1fae4"
FILES=("road_nodes.geojson","road_edges.geojson","road_network.graphml.gz","road_area_intersections.csv")
T=Transformer.from_crs(4326,31983,always_xy=True)
FLAGS=dict(environment="simulation",routing_ready=False,safe_routes_confirmed=False,
           official_shelters_confirmed=False,accessibility_confirmed=False,
           vehicle_routing_enabled=False,external_public_alert_permitted=False,
           operational_dispatch_enabled=False)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(path):
    with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def feature_stream(path):
    """Read the exact streaming FeatureCollection format emitted by stage 03.2."""
    prefix='{"type":"FeatureCollection","features":['
    with path.open(encoding="utf-8") as f:
        first=True; finished=False
        for line in f:
            s=line.strip()
            if not s: continue
            require(not finished,"Trailing GeoJSON content")
            if first:
                require(s.startswith(prefix),"Unexpected FeatureCollection format")
                s=s[len(prefix):]; first=False
            if s.endswith("]}"):
                s=s[:-2]; finished=True
            elif s.endswith(","):
                s=s[:-1]
            else: raise ValueError("Invalid streamed GeoJSON")
            if s:
                feature=json.loads(s)
                require(feature["type"]=="Feature","Invalid feature")
                yield feature
        require(finished,"Incomplete GeoJSON")
def area_ids(value):
    return set(str(value).split(",")) if value else set()
def components(g):
    c=sorted(nx.weakly_connected_components(g),key=lambda s:(-len(s),min(s)))
    return {n:i+1 for i,s in enumerate(c) for n in s},[len(s) for s in c]
def audit(folder,report,g,valid_areas):
    require(g.is_directed() and g.is_multigraph(),"Expected directed multigraph")
    for k,v in FLAGS.items():require(g.graph.get(k)==v,"Graph flag mismatch: "+k)
    require(g.graph.get("atlas_sha256")==ATLAS_HASH and g.graph.get("pbf_sha256")==PBF_HASH,"Graph source mismatch")
    counts=Counter(); coords={}; membership=set()
    for f in feature_stream(folder/"road_nodes.geojson"):
        q=f["properties"]; n=q["osm_node_id"]; ll=tuple(f["geometry"]["coordinates"])
        require(n not in coords,"Duplicate inventory node")
        require(len(ll)==2 and all(math.isfinite(x) for x in ll),"Invalid node coordinate")
        coords[n]=ll
        if q["in_pedestrian_graph"]:membership.add(n)
    require(membership==set(g),"Node membership mismatch")
    for n,d in g.nodes(data=True):
        require(coords[n]==(d["lon"],d["lat"]),"Graph node coordinate mismatch")
        x,y=T.transform(*coords[n])
        require(math.hypot(x-d["x"],y-d["y"])<0.02,"Projected coordinate mismatch")
    counts["osm_nodes"]=len(coords)
    associations=set()
    with (folder/"road_area_intersections.csv").open(encoding="utf-8",newline="") as f:
        for row in csv.DictReader(f):
            pair=(row["segment_id"],row["area_id"])
            require(pair not in associations and pair[1] in valid_areas,"Invalid CSV association")
            associations.add(pair)
    seen=set(); ways=set(); edgekeys=set(); observed=set(); pol=Counter()
    # Work on one physical feature at a time, avoiding a second full GeoJSON in RAM.
    for f in feature_stream(folder/"road_edges.geojson"):
        q=f["properties"]; s=q["segment_id"]; u=q["u"]; v=q["v"]
        require(s not in seen and u in coords and v in coords,"Invalid segment reference")
        seen.add(s);ways.add(q["osm_way_id"]);pol[q["pedestrian_policy"]]+=1
        require(f["geometry"]["type"]=="LineString" and [tuple(x) for x in f["geometry"]["coordinates"]]==[coords[u],coords[v]],"Segment geometry mismatch")
        length=q["length_m"]
        require(math.isfinite(length) and length>0,"Invalid segment length")
        a,b=T.transform(*coords[u]),T.transform(*coords[v])
        require(abs(math.hypot(a[0]-b[0],a[1]-b[1])-length)<0.02,"Length mismatch")
        ids=area_ids(q["area_ids"]);require(ids<=valid_areas,"Unknown Atlas ID")
        require(bool(ids)==q["intersects_static_atlas"],"Intersection flag mismatch")
        observed.update((s,i) for i in ids)
        counts["physical_segments"]+=1
        counts["segments_intersecting_static_atlas"]+=bool(ids)
        candidate=q["pedestrian_candidate"]
        require(candidate==bool(q["foot_forward"] or q["foot_backward"]),"Direction mismatch")
        counts["pedestrian_candidate_segments"]+=candidate
        counts["excluded_segments"]+=not candidate
        counts["pedestrian_candidate_segments_intersecting_atlas"]+=bool(ids) and candidate
        for allowed,start,end,suffix,direction in [(q["foot_forward"],u,v,"f",1),(q["foot_backward"],v,u,"r",-1)]:
            k=s+":"+suffix
            e=g.get_edge_data(start,end,k)
            require((e is not None)==allowed,"Graph direction missing or extra")
            if allowed:
                require(e["segment_id"]==s and e["edge_id"]==k and e["direction"]==direction and e["osm_way_id"]==q["osm_way_id"],"Edge identity mismatch")
                require(area_ids(e["area_ids"])==ids and e["intersects_static_atlas"]==bool(ids),"Edge area mismatch")
                require(abs(e["length_m"]-length)<0.000001,"Edge length mismatch")
                edgekeys.add((start,end,k))
    require(observed==associations,"CSV differs from physical segments")
    require(len(edgekeys)==g.number_of_edges(),"Unmatched directed edges")
    comp,sizes=components(g)
    counts.update(osm_ways=len(ways),graph_nodes=g.number_of_nodes(),directed_edges=g.number_of_edges(),
                  weak_components=len(sizes),largest_weak_component_nodes=sizes[0],
                  area_associations=len(observed),atlas_areas_intersected=len({i for _,i in observed}))
    for k,v in counts.items():require(v==report["counts"][k],"Count mismatch: "+k)
    require(dict(pol)==report["policy_counts"],"Policy counts mismatch")
    return dict(counts),comp,sizes
def anchors(g,atlas_union,candidates,max_distance=100.0,max_options=3):
    require(0<max_distance<=500 and 1<=max_options<=10,"Invalid engineering parameters")
    # Graph view removes every edge touching the STATIC Atlas. It is not an operational closure map.
    view=nx.subgraph_view(g,filter_edge=lambda u,v,k:not g[u][v][k]["intersects_static_atlas"])
    active=[n for n in view if view.degree(n)>0]
    filtered=view.subgraph(active)
    comp,sizes=components(filtered)
    nodes=sorted(g);xy=np.array([(g.nodes[n]["x"],g.nodes[n]["y"]) for n in nodes])
    points=[];links=[];summary=[]
    for f in candidates:
        q=f["properties"];cid=q["candidate_id"];ll=f["geometry"]["coordinates"]
        x,y=T.transform(*ll);d=np.hypot(xy[:,0]-x,xy[:,1]-y)
        order=np.lexsort((np.array(nodes),d))
        nearest=float(d[order[0]])
        opts=[]
        for i in order:
            if d[i]>max_distance:break
            n=nodes[i]
            # Require an incoming clean edge and reject any connector touching the static atlas.
            if n not in comp or filtered.in_degree(n)==0:continue
            geo=Point(x,y) if d[i]==0 else LineString([(x,y),tuple(xy[i])])
            if atlas_union.intersects(geo):continue
            props=dict(candidate_id=cid,name=q["name"],option_rank=len(opts)+1,
                       graph_node_id=n,connector_distance_m=round(float(d[i]),3),
                       static_weak_component=comp[n],static_component_nodes=sizes[comp[n]-1],
                       connector_intersects_static_atlas=False,entrance_confirmed=False,
                       connector_traversable_confirmed=False,eligibility="not_assessed")
            opts.append(props)
            nll=[g.nodes[n]["lon"],g.nodes[n]["lat"]]
            points.append(dict(type="Feature",geometry=mapping(Point(nll)),properties=props))
            if d[i]>0:
                links.append(dict(type="Feature",geometry=mapping(LineString([ll,nll])),properties=props))
            if len(opts)>=max_options:break
        summary.append(dict(candidate_id=cid,name=q["name"],nearest_graph_node_m=round(nearest,3),
                            options=len(opts),first_node=opts[0]["graph_node_id"] if opts else "",
                            first_distance_m=opts[0]["connector_distance_m"] if opts else None,
                            first_static_component=opts[0]["static_weak_component"] if opts else None,
                            first_static_component_nodes=opts[0]["static_component_nodes"] if opts else None,
                            status="geometric_hypothesis_only" if opts else "no_geometric_option",
                            entrance_confirmed=False,connector_traversable_confirmed=False))
    return points,links,summary,dict(nodes=len(active),directed_edges=filtered.number_of_edges(),weak_components=len(sizes),largest_weak_component_nodes=sizes[0] if sizes else 0)
def process(folder,atlas,catalog,output,max_distance=100,max_options=3):
    report=json.loads((folder/"relatorio_grafo_viario.json").read_text(encoding="utf-8-sig"))
    require(report["atlas_sha256"]==ATLAS_HASH and report["pbf_sha256"]==PBF_HASH and report["candidate_catalog_sha256"]==CAT_HASH,"Unapproved source")
    require(report["graphml_roundtrip_verified"] is True,"GraphML not verified")
    for k,v in FLAGS.items():require(report.get(k)==v,"Report flag mismatch: "+k)
    for n in FILES:
        f=folder/n;require(f.stat().st_size==report["files"][n]["bytes"] and sha(f)==report["files"][n]["sha256"],"File integrity failed: "+n)
    raw=atlas.read_bytes().replace(b"\r\n",b"\n")
    require(hashlib.sha256(raw).hexdigest()==ATLAS_HASH,"Atlas mismatch")
    require(sha(catalog)==CAT_HASH,"Candidate catalog mismatch")
    af=json.loads(raw)["features"]
    valid={str(f["properties"]["id_area"]) for f in af}
    require(len(valid)==171,"Unexpected Atlas IDs")
    U=unary_union([transform(T.transform,shape(f["geometry"])) for f in af])
    cat=json.loads(catalog.read_bytes())["features"]
    require(len(cat)==20 and len({f["properties"]["candidate_id"] for f in cat})==20,"Candidate IDs mismatch")
    print("[1/3] Verified source hashes. Reading graph...",flush=True)
    g=nx.read_graphml(folder/"road_network.graphml.gz",force_multigraph=True)
    print("[2/3] Auditing inventory, directed edges and associations...",flush=True)
    counts,_,_=audit(folder,report,g,valid)
    print("[3/3] Computing hypothetical connectors outside static Atlas...",flush=True)
    points,links,summary,filtered=anchors(g,U,cat,max_distance,max_options)
    output.mkdir(parents=True,exist_ok=False)
    for n,features in [("shelter_access_points.geojson",points),("shelter_access_links.geojson",links)]:
        dump(output/n,dict(type="FeatureCollection",features=features))
    with (output/"shelter_access_summary.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    names=["shelter_access_points.geojson","shelter_access_links.geojson","shelter_access_summary.csv"]
    out=dict(**FLAGS,status="experimental_graph_audit_complete",source_graph_report_sha256=sha(folder/"relatorio_grafo_viario.json"),
             source_graph_sha256=sha(folder/"road_network.graphml.gz"),atlas_sha256=ATLAS_HASH,catalog_sha256=CAT_HASH,
             audit_counts=counts,static_exclusion_graph=filtered,max_connector_distance_m=max_distance,max_options_per_candidate=max_options,
             candidates_total=len(summary),candidates_with_options=sum(s["options"]>0 for s in summary),hypothetical_options=len(points),
             candidates_without_options=[s["candidate_id"] for s in summary if not s["options"]],
             candidates=summary,files={n:{"bytes":(output/n).stat().st_size,"sha256":sha(output/n)} for n in names},
             limitations=["Geometric links are straight-line hypotheses, NOT passable connections or confirmed entrances.",
                          "No connectors inserted into the routing graph. No actual evacuation routes.",
                          "Static Atlas exclusion is an experimental conservative test; not predicted inundation.",
                          "Weak connectivity ignores direction; accessibility, on-site access and actual safety unknown.",
                          "Audit checks consistency of exported intersection IDs, not an independent spatial recomputation of every segment."],
             attribution="© OpenStreetMap contributors https://www.openstreetmap.org/copyright")
    dump(output/"relatorio_conexoes_grafo.json",out)
    print(json.dumps({k:out[k] for k in ("candidates_total","candidates_with_options","hypothetical_options","static_exclusion_graph","candidates_without_options")},ensure_ascii=False))
    print("GRAPH AUDIT AND GEOMETRIC HYPOTHESES COMPLETE:",output)
    return out
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    for name in ("graph","atlas","catalog","output"):a.add_argument("--"+name,type=Path,required=True)
    a.add_argument("--max-distance",type=float,default=100);a.add_argument("--max-options",type=int,default=3)
    x=a.parse_args();process(x.graph,x.atlas,x.catalog,x.output,x.max_distance,x.max_options)
