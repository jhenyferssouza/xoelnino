"""Academic prototype: paths to approach nodes, never real evacuation instructions."""
import os, math, json, hashlib
from pathlib import Path
from functools import lru_cache
from typing import Literal
import networkx as nx
from fastapi import APIRouter, HTTPException
from pydantic import Field
from shapely.geometry import Point, LineString, shape
from . import catalog as c
from .models import ContextRequest

router=APIRouter()
LIMITS=c.LIMITS[:-1]+[
 "Caminhos experimentais até nós de aproximação; entradas e conectores não verificados.",
 "Cota absoluta, acessibilidade real, interdições e chegada da água indisponíveis.",
 "Vagas exclusivamente simuladas; sem reserva, despacho ou alerta real.",
 "Tempo teórico a 4 km/h, somente no grafo; não utilizar para evacuação real.",
 "Fila de ajuda demonstrativa disponível quando configurada; sem despacho real."]
FLAGS={**c.FLAGS,"routing_ready":False,"vehicle_routing_enabled":False,
       "accessibility_confirmed":False,"operational_data_source":"synthetic_fixture_not_observed",
       "altitude_filter_status":"absolute_water_elevation_unavailable"}

class RecommendRequest(ContextRequest):
    restriction_mode: Literal["event_selected","all_atlas"]="event_selected"
    min_destination_distance_m: float=Field(default=50,ge=0,le=500,allow_inf_nan=False)

def checked_file(directory,name,meta):
    path=directory/name
    if path.stat().st_size!=meta["bytes"] or c.digest(path)!=meta["sha256"]:
        raise ValueError("Arquivo divergente: "+name)
    return path

def flags_valid(obj):
    if obj.get("environment")!="simulation" or any(obj.get(k) is not False for k in
      ("safe_routes_confirmed","official_shelters_confirmed","external_public_alert_permitted","operational_dispatch_enabled")):
        raise ValueError("Base nao demonstrativa")

def filtered(g,ids):
    return nx.subgraph_view(g,filter_edge=lambda u,v,k:not(g[u][v][k]["_area_set"]&ids))

def simulation_records(doc,candidate_ids):
    if doc.get("environment")!="simulation" or doc.get("atlas_sha256")!=c.ATLAS_SHA256:
        raise ValueError("Dados operacionais incompativeis")
    rows={}
    for row in doc["records"]:
        cid=row["candidate_id"]
        if cid in rows or row.get("source")!="synthetic_fixture_not_observed":
            raise ValueError("Registro operacional invalido")
        if any(type(row.get(k)) is not bool for k in ("available","accessible","pets_allowed")):
            raise ValueError("Atributo operacional invalido")
        cap,occ=row["capacity"],row["occupancy"]
        if type(cap) is not int or type(occ) is not int or not 0<=occ<=cap:
            raise ValueError("Capacidade invalida")
        rows[cid]=row
    if set(rows)!=set(candidate_ids): raise ValueError("IDs operacionais divergentes")
    return rows

@lru_cache(maxsize=1)
def load_bundle(graph_dir,access_dir,catalog_path,simulation_path):
    gd,ad=Path(graph_dir),Path(access_dir)
    gr,ar=c.read(gd/"relatorio_grafo_viario.json"),c.read(ad/"relatorio_conexoes_grafo.json")
    for doc in (gr,ar): flags_valid(doc)
    if (gr["atlas_sha256"]!=c.ATLAS_SHA256 or ar["atlas_sha256"]!=c.ATLAS_SHA256
        or ar["source_graph_report_sha256"]!=c.digest(gd/"relatorio_grafo_viario.json")
        or gr.get("graphml_roundtrip_verified") is not True
        or ar.get("status")!="experimental_graph_audit_complete"):
        raise ValueError("Relatorios incompativeis")
    gp=checked_file(gd,"road_network.graphml.gz",gr["files"]["road_network.graphml.gz"])
    if ar["source_graph_sha256"]!=c.digest(gp): raise ValueError("Grafo divergente")
    cp=Path(catalog_path)
    if c.digest(cp)!=ar["catalog_sha256"] or c.digest(cp)!=gr["candidate_catalog_sha256"]:
        raise ValueError("Catalogo divergente")
    cfg,areas=c.load_atlas()
    fc=c.read(cp)
    candidates={f["properties"]["candidate_id"]:f for f in fc["features"]}
    if len(candidates)!=len(fc["features"]) or fc.get("atlas_sha256")!=c.ATLAS_SHA256:
        raise ValueError("Catalogo invalido")
    if any(f["properties"].get("official_shelter_confirmed") is not False for f in candidates.values()):
        raise ValueError("Aprovacao nao suportada")
    sim_raw=Path(simulation_path).read_bytes()
    sim=simulation_records(json.loads(sim_raw),candidates)
    g=nx.read_graphml(gp,force_multigraph=True)
    flags_valid(g.graph)
    if not g.is_directed() or g.graph.get("atlas_sha256")!=c.ATLAS_SHA256 or g.graph.get("mode")!="pedestrian_experimental":
        raise ValueError("Grafo incompativel")
    if (g.number_of_nodes()!=gr["counts"]["graph_nodes"] or g.number_of_edges()!=gr["counts"]["directed_edges"]):
        raise ValueError("Contagens divergentes")
    g.graph["_input_hashes"]={"atlas_sha256":c.ATLAS_SHA256,"graph_sha256":ar["source_graph_sha256"],
        "catalog_sha256":ar["catalog_sha256"],"operational_simulation_sha256":hashlib.sha256(sim_raw).hexdigest(),
        "access_points_sha256":ar["files"]["shelter_access_points.geojson"]["sha256"],
        "access_links_sha256":ar["files"]["shelter_access_links.geojson"]["sha256"]}
    valid_ids=set(areas)
    for u,v,k,d in g.edges(keys=True,data=True):
        d["_area_set"]=frozenset(int(x) for x in d["area_ids"].split(",") if x)
        if not d["_area_set"]<=valid_ids or not math.isfinite(d["length_m"]) or d["length_m"]<=0:
            raise ValueError("Aresta invalida")
    full=c.union_for(areas,areas)
    pp=checked_file(ad,"shelter_access_points.geojson",ar["files"]["shelter_access_points.geojson"])
    lp=checked_file(ad,"shelter_access_links.geojson",ar["files"]["shelter_access_links.geojson"])
    links={}
    for f in c.read(lp)["features"]:
        a=f["properties"]; key=(a["candidate_id"],a["option_rank"])
        if key in links: raise ValueError("Conector duplicado")
        links[key]=f
    options={cid:[] for cid in candidates}; seen=set()
    for f in c.read(pp)["features"]:
        a=f["properties"]; cid=a["candidate_id"]; node=a["graph_node_id"]; key=(cid,a["option_rank"])
        if key in seen or node not in g or cid not in candidates: raise ValueError("Opcao invalida")
        seen.add(key); link=links[key]
        if a!=link["properties"] or any(a.get(k) is not False for k in
          ("entrance_confirmed","connector_traversable_confirmed","connector_intersects_static_atlas")):
            raise ValueError("Conector invalido")
        coords=[g.nodes[node]["lon"],g.nodes[node]["lat"]]
        if f["geometry"]["coordinates"]!=coords or link["geometry"]["coordinates"]!=[candidates[cid]["geometry"]["coordinates"],coords]:
            raise ValueError("Coordenadas divergentes")
        line=c.project(shape(link["geometry"]))
        if line.intersects(full) or line.length>100.001 or abs(line.length-a["connector_distance_m"])>.002:
            raise ValueError("Conector incompativel")
        options[cid].append(a)
    if seen!=set(links) or len(seen)!=ar["hypothetical_options"]: raise ValueError("Opcoes divergentes")
    return g,candidates,sim,options,full,areas

from threading import Lock
_bundle_lock=Lock()
def bundle():
    default_data = c.BASE / "data"
    graph_dir = os.environ.get("SAFE_PLACES_GRAPH_DIR", str(default_data / "graph"))
    access_dir = os.environ.get("SAFE_PLACES_ACCESS_DIR", str(default_data / "access"))
    sim_path = os.environ.get("SAFE_PLACES_OPERATIONAL_SIMULATION", str(default_data / "operational_simulation.json"))
    try:
        with _bundle_lock:
            return load_bundle(graph_dir, access_dir, str(c.CATALOG), sim_path)
    except (OSError, ValueError, KeyError, TypeError, nx.NetworkXException) as e:
        raise HTTPException(503, f"Bases demonstrativas ausentes ou incompatíveis: {e}") from e

def best_edge(g,u,v):
    return min(g[u][v].items(),key=lambda kv:(kv[1]["length_m"],str(kv[0])))[1]

def route_details(g,nodes,extent):
    coords=[[g.nodes[n]["lon"],g.nodes[n]["lat"]] for n in nodes]
    edges=[best_edge(g,u,v) for u,v in zip(nodes,nodes[1:])]
    distance=sum(d["length_m"] for d in edges)
    geom={"type":"LineString","coordinates":coords} if len(coords)>1 else None
    if geom and not extent.is_empty and c.project(shape(geom)).intersects(extent):
        raise ValueError("Caminho intersecta restricao")
    return {"network_distance_m":round(distance,2),"walking_time_minutes_estimate":round(distance/(4000/60),2),
            "network_geometry":geom,"network_node_ids":nodes,"network_edge_ids":[d["edge_id"] for d in edges],
            "ends_at_approach_node":True,"includes_unverified_connector":False}

def operational_reason(row,profile):
    if not row["available"]: return "simulated_unavailable"
    if row["capacity"]-row["occupancy"]<profile.party_size: return "simulated_insufficient_capacity"
    if profile.needs_accessible_destination and not row["accessible"]: return "simulated_destination_not_accessible"
    if profile.pets_count and not row["pets_allowed"]: return "simulated_pets_not_allowed"
    return None

def evaluate(req,data):
    g,candidates,sim,options,full,areas=data
    ids=set(areas) if req.restriction_mode=="all_atlas" else set(req.territorial_report.selected_area_ids)
    extent=c.union_for(areas,ids)
    base={**FLAGS,"event_id":req.territorial_report.event_id,"station_id":req.territorial_report.station_id,
          "scenario_id":req.territorial_report.scenario["scenario_id"],"selected_area_ids":req.territorial_report.selected_area_ids,
          "restricted_area_ids":sorted(ids),"restriction_mode":req.restriction_mode,
          "min_destination_distance_m":req.min_destination_distance_m,"profile":req.profile.model_dump(),
          "principal":None,"alternative":None,"candidate_evaluations":[],"origin_approach":None,
          "limitations":LIMITS,"attribution":c.ATTRIBUTION,"input_hashes":g.graph.get("_input_hashes",{})}
    def stop(status): return {**base,"recommendation_status":status}
    if req.origin is None: return stop("origin_required")
    if req.profile.mobility!="walking": return stop("route_profile_not_supported")
    if req.profile.pets_count is None or req.profile.needs_accessible_destination is None:
        return stop("profile_incomplete")
    origin=c.project(Point(req.origin.longitude,req.origin.latitude))
    if origin.distance(full)>2000: raise HTTPException(422,"Origem fora do recorte piloto de 2 km")
    if not extent.is_empty and extent.intersects(origin): return stop("origin_inside_restriction")
    fg=filtered(g,ids)
    nearest=[]
    for n,a in g.nodes(data=True):
        dist=math.hypot(a["x"]-origin.x,a["y"]-origin.y)
        if dist<=30: nearest.append((dist,n))
    start=None
    for dist,n in sorted(nearest):
        node=Point(g.nodes[n]["x"],g.nodes[n]["y"])
        connector=LineString([origin,node]) if dist>1e-7 else node
        if fg.out_degree(n)>0 and (extent.is_empty or not extent.intersects(connector)):
            start=n; break
    if start is None: return stop("no_origin_approach")
    base["origin_approach"]={"node_id":start,"distance_m":round(dist,3),
        "coordinates":[g.nodes[start]["lon"],g.nodes[start]["lat"]],"connector_traversable_confirmed":False}
    lengths=nx.single_source_dijkstra_path_length(fg,start,weight="length_m")
    eligible=[]
    for cid,f in candidates.items():
        row=sim[cid]; pt=c.project(shape(f["geometry"])); reasons=[]
        if not extent.is_empty and (extent.intersects(pt) or pt.distance(extent)<req.min_destination_distance_m):
            reasons.append("destination_restriction_or_margin")
        op=operational_reason(row,req.profile)
        if op: reasons.append(op)
        avail=[a for a in options[cid] if a["graph_node_id"] in lengths and fg.in_degree(a["graph_node_id"])>0]
        if not options[cid]: reasons.append("no_geometric_option")
        elif not avail: reasons.append("no_directed_path")
        item={"candidate_id":cid,"name":f["properties"]["name"],"reasons":reasons,
              "eligible_in_simulation":not reasons,"simulated_available_places":row["capacity"]-row["occupancy"]}
        base["candidate_evaluations"].append(item)
        if not reasons:
            a=min(avail,key=lambda a:(lengths[a["graph_node_id"]],a["connector_distance_m"],a["graph_node_id"]))
            eligible.append((item,a,lengths[a["graph_node_id"]],row))
    if not eligible: return stop("no_demonstrative_alternative")
    maxdist=max(1,max(t[2] for t in eligible))
    maxplaces=max(1,max(t[0]["simulated_available_places"] for t in eligible))
    for item,a,d,row in eligible:
        item["score"]=round(100*(.5*(1-d/maxdist)+.3*item["simulated_available_places"]/maxplaces+
                               .2*(1-a["connector_distance_m"]/100)),6)
    eligible.sort(key=lambda t:(-t[0]["score"],t[2],t[0]["candidate_id"]))
    for key,(item,a,d,row) in zip(("principal","alternative"),eligible[:2]):
        nodes=nx.shortest_path(fg,start,a["graph_node_id"],weight="length_m")
        details=route_details(fg,nodes,extent)
        base[key]={**item,**details,"approach_node_id":a["graph_node_id"],
                   "destination_connector_distance_m":a["connector_distance_m"],
                   "entrance_confirmed":False,"connector_traversable_confirmed":False,
                   "operational_attributes_simulated":row,"official_shelter_confirmed":False,
                   "elevation_m_informative":candidates[item["candidate_id"]]["properties"].get("elevation_m")}
    return stop("demonstrative_paths_only")

@router.get("/safe-places/routing-status")
def routing_status():
    g,candidates,sim,options,full,areas=bundle()
    return {**FLAGS,"demonstration_routing_available":True,"graph_nodes":g.number_of_nodes(),
            "graph_edges":g.number_of_edges(),"candidate_count":len(candidates),
            "input_hashes":g.graph["_input_hashes"],"limitations":LIMITS}

@router.post("/safe-places/recommend")
def recommend(req:RecommendRequest):
    try: cfg,areas=c.load_atlas()
    except (OSError,ValueError,KeyError,TypeError) as e:
        raise HTTPException(503,"Atlas incompatível") from e
    r=req.territorial_report
    if (r.station_id!=cfg["station_id"] or any(r.scenario.get(k)!=cfg[k] for k in
        ("station_id","scenario_id","atlas_sha256","environment")) or not set(r.selected_area_ids)<=set(areas)):
        raise HTTPException(422,"Evento territorial incompatível")
    try:
        from .helpdesk import effective_simulation, digest
        g,candidates,sim,options,full,areas=bundle()
        effective=effective_simulation(sim)
        result=evaluate(req,(g,candidates,effective,options,full,areas))
        result["effective_operational_snapshot_sha256"]=digest(effective)
        if os.environ.get("SAFE_PLACES_HELP_DB"):
            result["operational_data_source"]="synthetic_fixture_with_local_overrides"
        return result
    except (ValueError,KeyError,TypeError,nx.NetworkXException) as e:
        raise HTTPException(503,"Falha de integridade no cálculo demonstrativo") from e
