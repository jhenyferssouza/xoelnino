"""Inventario academico offline a partir de OSM PBF; nao e cadastro de abrigos."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

# Reuse the tested V1.3 filter and the canonical Atlas loader.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_candidates as online
from agents.safe_places import catalog as c
import rasterio

AMENITIES = {"school", "college", "university", "community_centre", "social_facility"}
LEISURE = {"sports_centre", "sports_hall", "stadium"}

def digest_file(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def facility_tags(tags):
    name = str(tags.get("name", "")).strip()
    amenity, leisure = tags.get("amenity"), tags.get("leisure")
    if not name or (amenity not in AMENITIES and leisure not in LEISURE):
        return None
    # Preserve only the relevant public tags, not OSM contributor metadata.
    result = {"name": name}
    if amenity in AMENITIES:
        result["amenity"] = amenity
    if leisure in LEISURE:
        result["leisure"] = leisure
    return result

def bbox_center(points):
    # Match Overpass 'out center' convention: bounding-box centre, not entrance.
    pts = list(points)
    if not pts or any(not (math.isfinite(x) and math.isfinite(y) and
                           -180 <= x <= 180 and -90 <= y <= 90) for x,y in pts):
        raise ValueError("Missing or invalid geometry")
    xs, ys = zip(*pts)
    return (min(xs)+max(xs))/2, (min(ys)+max(ys))/2

class Inventory:
    def __init__(self, bbox):
        self.bbox = bbox
        self.records = {}
        self.counts = Counter()
    def add(self, kind, oid, tags, points):
        t = facility_tags(tags)
        if t is None:
            return
        self.counts[f"named_matching_{kind}_in_extract"] += 1
        try:
            x,y = bbox_center(points)
        except (ValueError, TypeError):
            self.counts[f"invalid_geometry_{kind}_in_extract"] += 1
            return
        w,s,e,n = self.bbox
        if not (w <= x <= e and s <= y <= n):
            return
        d = {"type":kind, "id":int(oid), "tags":t}
        coords = {"lon":x,"lat":y}
        if kind == "node":
            d.update(coords)
        else:
            d["center"] = coords
        self.records[(kind,int(oid))] = d
    def result(self):
        return sorted(self.records.values(), key=lambda d:(d["type"],d["id"]))

def scan_pbf(pbf, bbox):
    # Lazy import: the existing online mode and tests remain usable.
    import osmium
    inv = Inventory(bbox)
    with osmium.io.Reader(str(pbf)) as reader:
        header = reader.header()
        snapshot = header.get("osmosis_replication_timestamp") or None
    def coords(nodes):
        for n in nodes:
            if not n.location.valid():
                raise ValueError("Missing node reference")
            yield n.location.lon, n.location.lat
    class Handler(osmium.SimpleHandler):
        def node(self,n):
            if facility_tags(n.tags) is None:
                return
            points = [(n.location.lon,n.location.lat)] if n.location.valid() else []
            inv.add("node",n.id,n.tags,points)
        def way(self,w):
            if facility_tags(w.tags) is None:
                return
            inv.add("way",w.id,w.tags,coords(w.nodes))
        def area(self,a):
            if a.from_way() or facility_tags(a.tags) is None:
                return
            # Relation multipolygons assembled by libosmium. Not all relation
            # types are areas; omitted non-area relations are a documented limit.
            inv.add("relation",a.orig_id(),a.tags,
                    (p for ring in a.outer_rings() for p in coords(ring)))
    print("[PBF] Scanning nodes, ways and assembled multipolygon relations; no Overpass requests.",flush=True)
    Handler().apply_file(str(pbf), locations=True, idx="flex_mem")
    return inv.result(), dict(inv.counts), snapshot

def process(pbf, mdt, output, source_url, max_candidates=20, expected_md5=None, scanner=scan_pbf):
    if not 1 <= max_candidates <= 100:
        raise ValueError("max_candidates must be 1..100")
    if output.exists():
        raise FileExistsError("Use a new output directory")
    cfg,areas=c.load_atlas()
    full=c.union_for(areas,areas)
    bounds=c.unproject(full.buffer(2000)).bounds
    if expected_md5 and digest_file(pbf,"md5").lower() != expected_md5.lower():
        raise ValueError("PBF MD5 mismatch")
    sha=digest_file(pbf)
    output.mkdir(parents=True)
    elements,counts_scan,snapshot=scanner(pbf,bounds)
    if digest_file(pbf)!=sha:
        raise ValueError("PBF changed while scanning")
    metadata={"source_type":"local_osm_pbf","filename":pbf.name,"bytes":pbf.stat().st_size,
              "source_url":source_url,"sha256":sha,"provider_md5_verified":bool(expected_md5),
              "snapshot_timestamp_from_header":snapshot,"bbox_wsen":list(bounds),
              "scan_counts_regional_extract":counts_scan,
              "coverage_note":"Named nodes, ways and assembled multipolygon relations; non-area relations and incomplete geometries may be omitted."}
    raw={"source_type":"local_osm_pbf","source":metadata,"elements":elements}
    online.write(output/"pbf_source.json",metadata)
    online.write(output/"osm_candidates_raw.json",raw)
    (output/"osm_query.txt").write_text("OFFLINE PBF - criteria only, not an executed Overpass request.\n"+online.query_for(full),encoding="utf-8")
    online.write(output/"overpass_attempts.json",[{"status":"not_used","reason":"offline_pbf"}])
    with rasterio.open(mdt) as ds:
        feats,counts=online.build(raw,full,ds,max_candidates)
        raster_meta={"filename":mdt.name,"sha256":digest_file(mdt),"crs":str(ds.crs),
                     "resolution":list(ds.res),"vertical_reference_confirmed":False}
    if not feats:
        raise ValueError("No candidate returned; verify extract coverage. Not evidence of absence of shelters.")
    fc={"type":"FeatureCollection","atlas_sha256":cfg["atlas_sha256"],"scenario_id":cfg["scenario_id"],
        "features":feats,"attribution":c.ATTRIBUTION,**c.FLAGS}
    online.write(output/"shelters.geojson",fc)
    demo={"environment":"simulation","description":"Atributos hipoteticos para testes; nao cadastro operacional",
          "atlas_sha256":cfg["atlas_sha256"],"records":[
          {"candidate_id":f["properties"]["candidate_id"],"available":i%5!=4,"capacity":60+20*(i%4),
           "occupancy":15+10*(i%3),"accessible":i%3!=2,"pets_allowed":i%2==0,
           "source":"synthetic_fixture_not_observed"} for i,f in enumerate(feats)]}
    online.write(output/"operational_simulation.json",demo)
    (output/"shelters.qml").write_bytes(Path(__file__).with_name("shelters.qml").read_bytes())
    online.write(output/"relatorio_coleta_issue8.json",{
        "status":"candidate_inventory_completed_not_homologated","source_type":"local_osm_pbf",
        "generated_utc":datetime.now(timezone.utc).isoformat(),"atlas_sha256":cfg["atlas_sha256"],
        "osm_timestamp":snapshot,"osm_endpoint":None,"pbf_source":metadata,
        "raw_sha256":digest_file(output/"osm_candidates_raw.json"),
        "candidate_geojson_sha256":digest_file(output/"shelters.geojson"),
        "source_elements":len(elements),"counts":counts,"raster":raster_meta,
        "attribution":c.ATTRIBUTION,"limitations":c.LIMITS+[metadata["coverage_note"],
        "Centres are not verified entrances. PBF inventory is not proof of all facilities."],**c.FLAGS})
    print(json.dumps(counts,ensure_ascii=False),flush=True)
    print(f"COLLECTION COMPLETE (NOT HOMOLOGATED): {output}",flush=True)
    return counts

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pbf",required=True,type=Path)
    ap.add_argument("--mdt",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--source-url",required=True)
    ap.add_argument("--expected-md5")
    ap.add_argument("--max-candidates",type=int,default=20)
    a=ap.parse_args()
    process(a.pbf,a.mdt,a.output,a.source_url,a.max_candidates,a.expected_md5)

if __name__=="__main__":
    main()
