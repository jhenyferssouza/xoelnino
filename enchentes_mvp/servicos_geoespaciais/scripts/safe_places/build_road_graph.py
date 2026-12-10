"""Etapas 03.2-03.4: inventario segmentado, grafo pedestre experimental e Atlas.
Nao utilizar para navegacao ou evacuacao real.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
import networkx as nx
from shapely.geometry import shape, LineString, Point, mapping, box
from shapely.strtree import STRtree
from agents.safe_places import catalog as c

PBF_SHA = "1925e8b04a302491e5976b657b49d7aca9b3a03f5dabd2fd7951e018aec44962"
PEDESTRIAN = {"residential","living_street","service","unclassified","tertiary",
              "tertiary_link","secondary","secondary_link","primary","primary_link",
              "footway","pedestrian","path","track","steps"}
BLOCKED = {"no","private","customers","delivery","agricultural","forestry","destination",
           "permit","restricted","emergency","military","use_sidepath"}
ALLOW = {"yes","designated","permissive","official"}
LIMITS = [
    "Grafo experimental para pedestres; regras simplificadas, nao navegacao real.",
    "Sem roteamento veicular: relacoes OSM de conversao nao presentes.",
    "Permissoes implicitas nao confirmam calcadas ou direito de passagem.",
    "Barreiras e restricoes condicionais conhecidas excluidas conservadoramente; dados OSM podem estar incompletos.",
    "Acessibilidade, inclinação, superfície e acessos reais nao validados.",
    "Intersecoes 2D inclusive toque; pontes e tuneis nao constituem excecao automatica.",
    "Segmentos associados a areas estaticas, nao inundacao prevista; aplicar filtros dinamicos na etapa 04.",
    "Recorte com pelo menos um no interno por way; vias cruzando sem no interno podem faltar.",
    "Conexoes por ID OSM, nao por cruzamento geometrico. Sem ligacao a entradas dos destinos.",
]
def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1048576), b""): h.update(chunk)
    return h.hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def validate_inputs(pbf, report, cfg):
    r=read(report)
    if r.get("atlas_sha256")!=cfg["atlas_sha256"] or r.get("scenario_id")!=cfg["scenario_id"]:
        raise ValueError("Relatorio incompativel com Atlas/cenario")
    if r.get("environment")!="simulation" or r.get("candidates_inside_bbox")!=20:
        raise ValueError("Recorte fora do piloto")
    if r["counts"]["relations_written"]!=0:
        raise ValueError("Esperado recorte sem relacoes")
    if digest(pbf)!=PBF_SHA or r["output_pbf"]["sha256"]!=PBF_SHA or Path(pbf).stat().st_size!=r["output_pbf"]["bytes"]:
        raise ValueError("PBF diferente do extrato homologado")
    if any(r["counts"][k]!=0 for k in ("missing_node_references","duplicate_nodes","duplicate_ways")):
        raise ValueError("Relatorio com falhas de integridade")
    return r

def scan_osmium(path):
    import osmium
    nodes,ways={},{}
    class Handler(osmium.SimpleHandler):
        def node(self,n):
            if n.id in nodes or not n.location.valid():
                raise ValueError("No duplicado ou coordenada invalida")
            nodes[int(n.id)]=(float(n.location.lon),float(n.location.lat),dict(n.tags))
        def way(self,w):
            if w.id in ways: raise ValueError("Way duplicada")
            ways[int(w.id)]=([int(n.ref) for n in w.nodes],dict(w.tags))
        def relation(self,r):
            raise ValueError("Relacao inesperada no extrato")
    Handler().apply_file(str(path),locations=False)
    return nodes,ways

def blocked_node(tags):
    # No claim of permission at a gate: conservative screening.
    return (tags.get("barrier","no") not in ("","no","entrance")
            or tags.get("access") in BLOCKED or tags.get("foot") in BLOCKED
            or any(k.endswith(":conditional") for k in tags if k.startswith(("access","foot","barrier"))))

def pedestrian_policy(tags):
    hw=tags.get("highway","")
    if hw not in PEDESTRIAN: return (), "highway_excluded"
    if tags.get("area")=="yes": return (), "area_not_linear"
    if any(k.endswith(":conditional") for k in tags if k.startswith(("access","foot","oneway"))):
        return (), "conditional_unresolved"
    foot=tags.get("foot","")
    access=tags.get("access","")
    if foot and foot not in ALLOW: return (), "foot_restricted_or_unknown"
    if not foot and access and access not in ALLOW: return (), "access_restricted_or_unknown"
    if tags.get("sidewalk")=="no" and hw in {"primary","primary_link","secondary","secondary_link"} and foot not in ALLOW:
        return (), "sidewalk_absent_on_major_road"
    direction=tags.get("oneway:foot","no")
    if direction in ("yes","1","true"): dirs=(1,)
    elif direction=="-1": dirs=(-1,)
    elif direction in ("no","0","false",""): dirs=(1,-1)
    else: return (), "foot_direction_unknown"
    # Directional access tags override availability; unresolved values excluded.
    dirs=tuple(d for d in dirs if tags.get("foot:forward" if d==1 else "foot:backward","") in ALLOW|{""})
    if not dirs: return (), "directional_access_restricted"
    return dirs, "candidate_explicit_foot" if foot in ALLOW else "candidate_implicit_foot"

def atlas_index(areas):
    ids=sorted(areas)
    return ids,STRtree([c.project(shape(areas[i]["geometry"])) for i in ids])

def intersection_ids(line, ids, tree):
    return sorted(ids[int(i)] for i in tree.query(line,predicate="intersects"))

def feature(geom,props):
    return {"type":"Feature","geometry":mapping(geom),"properties":props}

@contextmanager
def geojson_writer(path):
    with Path(path).open("w",encoding="utf-8",newline="\n") as f:
        f.write('{"type":"FeatureCollection","features":[')
        first=True
        def add(obj):
            nonlocal first
            if not first:f.write(",\n")
            first=False
            f.write(json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False))
        yield add
        f.write("]}\n")

def build(nodes,ways,areas,out,metadata):
    if not nodes or not ways: raise ValueError("Extrato vazio")
    if any(not(math.isfinite(v[0]) and math.isfinite(v[1]) and -180<=v[0]<=180 and -90<=v[1]<=90) for v in nodes.values()):
        raise ValueError("Coordenada invalida")
    refs={n for ns,t in ways.values() for n in ns}
    if refs!=set(nodes): raise ValueError("Referencias ausentes ou nos extras")
    if any(not t.get("highway") for ns,t in ways.values()): raise ValueError("Way sem highway")
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    ids,tree=atlas_index(areas)
    keys=list(nodes);xs,ys=c.PROJECT.transform([nodes[n][0] for n in keys],[nodes[n][1] for n in keys])
    xy=dict(zip(keys,zip(xs,ys)))
    del keys,xs,ys
    graph=nx.MultiDiGraph(**{**c.FLAGS,"atlas_sha256":metadata["atlas_sha256"],"pbf_sha256":metadata["pbf_sha256"],
                            "mode":"pedestrian_experimental","routing_ready":False,"vehicle_routing_enabled":False,
                            "accessibility_confirmed":False})
    counts=Counter();hw_counts=Counter();policy_counts=Counter();area_counts=Counter()
    tag_keys=("highway","name","oneway","oneway:foot","access","foot","foot:forward","foot:backward",
              "motor_vehicle","vehicle","surface","smoothness","incline","wheelchair","bridge","tunnel","layer",
              "sidewalk","lit","maxspeed","width","area","access:conditional","foot:conditional","oneway:conditional")
    with geojson_writer(out/"road_edges.geojson") as write_edge, \
         (out/"road_area_intersections.csv").open("w",encoding="utf-8",newline="") as f:
        csvw=csv.writer(f);csvw.writerow(["segment_id","area_id"])
        for way_id,(refs,tags) in ways.items():
            dirs,reason=pedestrian_policy(tags)
            hw=tags["highway"]
            for index,(u,v) in enumerate(zip(refs,refs[1:])):
                if u==v or xy[u]==xy[v]:
                    counts["zero_length_segments_skipped"]+=1;continue
                line=LineString([xy[u],xy[v]])
                length=float(line.length)
                if not math.isfinite(length) or length<=0:raise ValueError("Comprimento invalido")
                area_ids=intersection_ids(line,ids,tree)
                seg=f"{way_id}:{index}"
                allowed=dirs
                why=reason
                if allowed and (blocked_node(nodes[u][2]) or blocked_node(nodes[v][2])):
                    allowed=();why="node_barrier_or_access"
                props={"segment_id":seg,"osm_way_id":str(way_id),"u":str(u),"v":str(v),"length_m":length,
                       "area_ids":",".join(map(str,area_ids)),"intersects_static_atlas":bool(area_ids),
                       "pedestrian_candidate":bool(allowed),"foot_forward":1 in allowed,"foot_backward":-1 in allowed,
                       "pedestrian_policy":why,"accessibility_confirmed":False,
                       **{k.replace(":","_"):tags.get(k,"") for k in tag_keys}}
                # Avoid overwriting boolean direction fields with OSM string tags.
                props["foot_forward"]=1 in allowed;props["foot_backward"]=-1 in allowed
                props["osm_foot_forward"]=tags.get("foot:forward","")
                props["osm_foot_backward"]=tags.get("foot:backward","")
                write_edge(feature(LineString([nodes[u][:2],nodes[v][:2]]),props))
                counts["physical_segments"]+=1;hw_counts[hw]+=1;policy_counts[why]+=1
                if area_ids:
                    counts["segments_intersecting_static_atlas"]+=1
                    for a in area_ids:csvw.writerow([seg,a]);area_counts[a]+=1
                if allowed:
                    counts["pedestrian_candidate_segments"]+=1
                    if area_ids:counts["pedestrian_candidate_segments_intersecting_atlas"]+=1
                    for d in allowed:
                        a,b=(u,v) if d==1 else (v,u)
                        for n in (a,b):
                            if n not in graph:
                                graph.add_node(n,lon=nodes[n][0],lat=nodes[n][1],x=xy[n][0],y=xy[n][1],
                                               osm_tags_json=json.dumps(nodes[n][2],ensure_ascii=False))
                        key=f"{seg}:{'f' if d==1 else 'r'}"
                        graph.add_edge(a,b,key=key,edge_id=key,segment_id=seg,osm_way_id=str(way_id),
                                       length_m=length,direction=d,area_ids=props["area_ids"],
                                       intersects_static_atlas=bool(area_ids),highway=hw,
                                       pedestrian_policy=why,accessibility_confirmed=False,
                                       osm_tags_json=json.dumps(tags,ensure_ascii=False,separators=(",",":")))
                else: counts["excluded_segments"]+=1
    if not graph.number_of_edges(): raise ValueError("Nenhuma aresta pedestre candidata")
    with geojson_writer(out/"road_nodes.geojson") as write_node:
        for n,(lon,lat,tags) in nodes.items():
            write_node(feature(Point(lon,lat),{"osm_node_id":str(n),"in_pedestrian_graph":n in graph,
                        "barrier":tags.get("barrier",""),"node_blocked":blocked_node(tags)}))
    components=sorted((len(s) for s in nx.weakly_connected_components(graph)),reverse=True)
    counts.update({"osm_nodes":len(nodes),"osm_ways":len(ways),"graph_nodes":graph.number_of_nodes(),
                   "directed_edges":graph.number_of_edges(),"weak_components":len(components),
                   "largest_weak_component_nodes":components[0],"area_associations":sum(area_counts.values()),
                   "atlas_areas_intersected":len(area_counts)})
    # compressed GraphML, read directly with nx.read_graphml(..., node_type=int, force_multigraph=True)
    nx.write_graphml(graph,out/"road_network.graphml.gz",prettyprint=False,edge_id_from_attribute="edge_id")
    # Independent graph round trip: verify counts and key attrs on the complete graph.
    expected=(graph.number_of_nodes(),graph.number_of_edges())
    del graph
    restored=nx.read_graphml(out/"road_network.graphml.gz",node_type=int,edge_key_type=str,force_multigraph=True)
    if (restored.number_of_nodes(),restored.number_of_edges())!=expected or not restored.is_directed():
        raise ValueError("GraphML roundtrip divergente")
    if any(float(d["length_m"])<=0 or d["edge_id"]!=str(k) for u,v,k,d in restored.edges(keys=True,data=True)):
        raise ValueError("Arestas invalidas no GraphML")
    del restored
    for k in ("zero_length_segments_skipped","segments_intersecting_static_atlas","pedestrian_candidate_segments_intersecting_atlas","excluded_segments"):
        counts.setdefault(k,0)
    report={**metadata,**c.FLAGS,"status":"road_graph_inventory_complete_pending_homologation",
            "generated_utc":datetime.now(timezone.utc).isoformat(),"routing_ready":False,
            "vehicle_routing_enabled":False,"accessibility_confirmed":False,"graphml_roundtrip_verified":True,
            "counts":dict(counts),"segment_highway_counts":dict(hw_counts),"policy_counts":dict(policy_counts),
            "area_segment_counts":dict(area_counts),"largest_weak_component_pct":100*components[0]/expected[0],
            "attribution":c.ATTRIBUTION,"limitations":LIMITS,
            "files":{p.name:{"bytes":p.stat().st_size,"sha256":digest(p)} for p in sorted(out.iterdir()) if p.is_file()}}
    (out/"relatorio_grafo_viario.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pbf",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    cfg,areas=c.load_atlas()
    r=validate_inputs(a.pbf,a.report,cfg)
    print("[1/3] Lendo PBF local sem indice regional...",flush=True)
    nodes,ways=scan_osmium(a.pbf)
    if len(nodes)!=r["counts"]["nodes_written"] or len(ways)!=r["counts"]["ways_written"]:
        raise ValueError("Contagens divergentes do extrato homologado")
    if Counter(t.get("highway","") for _,t in ways.values())!=r["counts"]["highway_counts"]:
        raise ValueError("Categorias divergentes")
    if digest(a.pbf)!=PBF_SHA:raise ValueError("PBF alterado durante leitura")
    print("[2/3] Segmentando vias, cruzando Atlas, construindo grafo...",flush=True)
    result=build(nodes,ways,areas,a.output,{"scenario_id":cfg["scenario_id"],"atlas_sha256":cfg["atlas_sha256"],
                    "pbf_sha256":PBF_SHA,"extract_report_sha256":digest(a.report),
                    "candidate_catalog_sha256":r["candidate_catalog_sha256"],"bbox_wsen":r["bbox_wsen"],
                    "source":r["source"],"networkx_version":nx.__version__})
    print("[3/3] GraphML relido e conferido.",flush=True)
    print(json.dumps(result["counts"],ensure_ascii=False),flush=True)
    print(f"ROAD GRAPH INVENTORY COMPLETE (NOT HOMOLOGATED): {a.output}",flush=True)
if __name__=="__main__":main()
