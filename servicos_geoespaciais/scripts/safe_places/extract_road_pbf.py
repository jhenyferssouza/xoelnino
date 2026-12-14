"""Issue #8, etapa 03.1: extrato viario local sem indice regional de coordenadas."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from shapely.geometry import shape, box, mapping
from agents.safe_places import catalog as c

# Pin the already homologated regional snapshot, not a moving latest URL.
PBF_NAME = "sudeste-261205.osm.pbf"
PBF_BYTES = 865169587
PBF_MD5 = "02339fe9a42457101652886c197fb30b"
PBF_SHA = "ca7a900bbf4d9a922f14891f96bf6ba8e0bbeb5078ce0396ab2881e3c71dba78"
SNAPSHOT = "2026-12-05T21:22:02Z"
BUFFER_M = 3000
MAX_NODES = 2_000_000
MAX_WAYS = 400_000

def hashes(path):
    sha, md = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4*1024*1024), b""):
            sha.update(chunk)
            md.update(chunk)
    return {"sha256":sha.hexdigest(),"md5":md.hexdigest(),"bytes":path.stat().st_size}

def verify_source(path):
    result = hashes(path)
    if (path.name != PBF_NAME or result != {"sha256":PBF_SHA,"md5":PBF_MD5,"bytes":PBF_BYTES}):
        raise ValueError("PBF divergente do snapshot homologado; nao baixar outro latest")
    return result

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n",encoding="utf-8")

def inside(x,y,b):
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]

def add_limited(ids, value, limit, label):
    ids.add(int(value))
    if len(ids)>limit:
        raise MemoryError(f"Limite de identificadores locais excedido: {label}; reduzir recorte ou rever estrategia")

def select_way(tags, refs, inside_ids):
    # Retain all highway types, including non-routable types; filtering is stage 03.2.
    return bool(tags.get("highway")) and len(refs)>=2 and any(i in inside_ids for i in refs)

def assert_same(expected, found, label):
    if expected != found:
        raise ValueError(f"{label}: faltantes={len(expected-found)}, extras={len(found-expected)}")

def prepare_bounds(shelters, report):
    cfg, areas = c.load_atlas()
    fc, meta = read(shelters), read(report)
    if (fc.get("type")!="FeatureCollection" or fc.get("atlas_sha256")!=cfg["atlas_sha256"]
        or meta.get("atlas_sha256")!=cfg["atlas_sha256"]
        or meta.get("source_type")!="local_osm_pbf"
        or meta.get("pbf_source",{}).get("sha256")!=PBF_SHA
        or meta.get("candidate_geojson_sha256")!=hashes(shelters)["sha256"]):
        raise ValueError("Catalogo/relatorio nao correspondem ao Atlas e PBF homologados")
    feats=fc["features"]
    ids=set()
    full=c.union_for(areas,areas)
    bounds=c.unproject(full.buffer(BUFFER_M)).bounds
    for f in feats:
        p=f["properties"]; g=shape(f["geometry"])
        cid=p["candidate_id"]
        if (cid in ids or g.geom_type!="Point" or g.is_empty or not g.is_valid
                or not inside(g.x,g.y,bounds) or p.get("official_shelter_confirmed") is not False):
            raise ValueError("Candidato invalido, duplicado ou fora do recorte")
        ids.add(cid)
    if len(ids)!=20:
        raise ValueError("Esperados os 20 candidatos do piloto homologado")
    return cfg, tuple(bounds), len(ids)

def extract(source, dest, bounds):
    """Three streaming passes, no locations=True and no area handler."""
    import osmium
    local=set()
    selected=set()
    required=set()
    counts=Counter()
    print("[1/4] Identificando nos dentro do retangulo local (sem indice global)", flush=True)
    class NodeScan(osmium.SimpleHandler):
        def node(self,n):
            if n.location.valid() and inside(n.location.lon,n.location.lat,bounds):
                add_limited(local,n.id,MAX_NODES,"nos do recorte")
    NodeScan().apply_file(str(source),locations=False)
    if not local:
        raise ValueError("Nenhum no no recorte; conferir cobertura")
    print(f"[1/4] Nos no retangulo: {len(local)}",flush=True)
    print("[2/4] Selecionando vias highway e todas as suas referencias",flush=True)
    class WayScan(osmium.SimpleHandler):
        def way(self,w):
            if not w.tags.get("highway"):
                return
            refs=[int(n.ref) for n in w.nodes]
            if not select_way(w.tags,refs,local):
                return
            if w.id in selected:
                raise ValueError("Via duplicada na fonte; esperado snapshot")
            add_limited(selected,w.id,MAX_WAYS,"vias")
            for ref in refs:
                add_limited(required,ref,MAX_NODES,"referencias de nos")
            counts[str(w.tags.get("highway"))]+=1
    WayScan().apply_file(str(source),locations=False)
    if not selected:
        raise ValueError("Nenhuma via selecionada")
    local_count=len(local)
    outside_refs=len(required-local)
    local.clear()
    print(f"[2/4] Vias: {len(selected)}; nos referenciados: {len(required)}",flush=True)
    print("[3/4] Gravando nos e vias integrais, preservando tags e IDs",flush=True)
    with osmium.SimpleWriter(str(dest)) as writer:
        class Copy(osmium.SimpleHandler):
            def node(self,n):
                if n.id in required:
                    if not n.location.valid():
                        raise ValueError("Coordenada ausente em no referenciado")
                    writer.add_node(n)
            def way(self,w):
                if w.id in selected:
                    writer.add_way(w)
        Copy().apply_file(str(source),locations=False)
    print("[4/4] Relendo extrato local e verificando referencias",flush=True)
    result=validate_extract(dest,required,selected)
    return {"nodes_inside_bbox":local_count,"ways_selected":len(selected),
            "nodes_required":len(required),"nodes_referenced_outside_bbox":outside_refs,
            "highway_counts":dict(sorted(counts.items())),**result}

def validate_extract(dest,required,selected):
    import osmium
    found_nodes=set()
    found_ways=set()
    used=set()
    class Check(osmium.SimpleHandler):
        def node(self,n):
            if n.id in found_nodes or not n.location.valid():
                raise ValueError("No duplicado ou invalido no extrato")
            found_nodes.add(n.id)
        def way(self,w):
            if w.id in found_ways or not w.tags.get("highway") or len(w.nodes)<2:
                raise ValueError("Via duplicada ou invalida no extrato")
            found_ways.add(w.id)
            used.update(int(n.ref) for n in w.nodes)
        def relation(self,r):
            raise ValueError("Relacao inesperada em extrato exclusivamente no/via")
    Check().apply_file(str(dest),locations=False)
    assert_same(required,found_nodes,"Nos")
    assert_same(selected,found_ways,"Vias")
    assert_same(found_nodes,used,"Referencias")
    return {"nodes_written":len(found_nodes),"ways_written":len(found_ways),
            "missing_node_references":0,"duplicate_nodes":0,"duplicate_ways":0,
            "relations_written":0}

def run(pbf,shelters,report,output):
    cfg,bounds,n=prepare_bounds(shelters,report)
    before=verify_source(pbf)
    output.mkdir(parents=True,exist_ok=False)
    temp=output/"campinas_piloto.part.osm.pbf"
    final=output/"campinas_piloto.osm.pbf"
    print("[OK] Atlas, catalogo e snapshot verificados",flush=True)
    stats=extract(pbf,temp,bounds)
    if hashes(pbf)!=before:
        raise ValueError("PBF original modificado durante a leitura")
    temp.rename(final)
    write(output/"recorte_viario.geojson",{"type":"FeatureCollection","features":[
        {"type":"Feature","properties":{"buffer_m":BUFFER_M,"type":"bbox_for_road_inventory"},
         "geometry":mapping(box(*bounds))}]})
    manifest={"status":"road_extract_complete_pending_homologation","generated_utc":datetime.now(timezone.utc).isoformat(),
        "scenario_id":cfg["scenario_id"],"atlas_sha256":cfg["atlas_sha256"],
        "source":{"filename":pbf.name,"snapshot_timestamp":SNAPSHOT,**before},
        "candidate_catalog_sha256":hashes(shelters)["sha256"],"candidates_inside_bbox":n,
        "buffer_m":BUFFER_M,"bbox_wsen":list(bounds),"method":"three_streaming_passes_no_location_index",
        "counts":stats,"output_pbf":{"filename":final.name,**hashes(final)},
        "attribution":c.ATTRIBUTION,
        "limitations":["Recorte retangular; vias highway com pelo menos um no no retangulo, preservadas integralmente.",
                       "Vias que atravessam o retangulo sem no interno podem ser omitidas.",
                       "Relacoes (inclusive restricoes de conversao) nao incluidas; tratar antes de roteamento veicular.",
                       "Tags preservadas, ainda nao filtradas para circulacao; acessibilidade e seguranca nao confirmadas.",
                       "Nao representa rede roteavel homologada nem rotas de evacuacao."],**c.FLAGS}
    write(output/"relatorio_recorte_viario.json",manifest)
    print(json.dumps(stats,ensure_ascii=False),flush=True)
    print(f"ROAD EXTRACT COMPLETE (NOT HOMOLOGATED): {output}",flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("pbf","shelters","report","output"):
        ap.add_argument("--"+name,required=True,type=Path)
    a=ap.parse_args()
    run(a.pbf,a.shelters,a.report,a.output)

if __name__=="__main__":
    main()
