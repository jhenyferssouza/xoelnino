import argparse,json,urllib.request
from pathlib import Path
def call(url,payload=None):
    data=json.dumps(payload,ensure_ascii=False).encode("utf-8") if payload is not None else None
    req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as response: return json.loads(response.read())
def save(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--forecast",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args(); a.output.mkdir(parents=True,exist_ok=False)
    status=call("http://127.0.0.1:8008/safe-places/routing-status")
    if not status["demonstration_routing_available"] or status["safe_routes_confirmed"]: raise RuntimeError("Estado inesperado")
    report=call("http://127.0.0.1:8006/territorial/v2/analyze",json.loads(a.forecast.read_text(encoding="utf-8-sig")))
    base={"territorial_report":report,"origin":{"longitude":-47.0366415,"latitude":-22.8918811},
          "profile":{"party_size":3,"mobility":"walking","needs_accessible_destination":False,"pets_count":1},
          "min_destination_distance_m":50}
    cases={"evento":base,"atlas_completo":{**base,"restriction_mode":"all_atlas"},
           "mobilidade_reduzida":{**base,"profile":{**base["profile"],"mobility":"reduced","needs_accessible_destination":True}},
           "sem_origem":{**base,"origin":None}}
    save(a.output/"routing_status.json",status)
    save(a.output/"relatorio_territorial.json",report)
    summary={}; features=[]
    for label,req in cases.items():
        save(a.output/f"requisicao_{label}.json",req)
        d=call("http://127.0.0.1:8008/safe-places/recommend",req)
        if any(d.get(k) is not False for k in ("safe_routes_confirmed","official_shelters_confirmed","external_public_alert_permitted")): raise RuntimeError("Flags inesperadas")
        expected={"evento":"demonstrative_paths_only","mobilidade_reduzida":"route_profile_not_supported","sem_origem":"origin_required"}
        if label in expected and d["recommendation_status"]!=expected[label]: raise RuntimeError("Cenario divergente: "+label)
        save(a.output/f"resposta_{label}.json",d)
        summary[label]={"status":d["recommendation_status"],"restricted_areas":len(d["restricted_area_ids"]),
                        "eligible":sum(x["eligible_in_simulation"] for x in d["candidate_evaluations"])}
        for kind in ("principal","alternative"):
            item=d[kind]
            summary[label][kind]=None if item is None else {k:item[k] for k in ("candidate_id","network_distance_m","walking_time_minutes_estimate","score")}
            if label=="evento" and item and item["network_geometry"]:
                features.append({"type":"Feature","geometry":item["network_geometry"],"properties":{
                  "role":kind,"candidate_id":item["candidate_id"],"distance_m":item["network_distance_m"],
                  "environment":"simulation","safe_routes_confirmed":False,"ends_at_approach_node":True,
                  "includes_unverified_connector":False}})
    save(a.output/"caminhos_demonstrativos.geojson",{"type":"FeatureCollection","features":features,
      "environment":"simulation","attribution":"© OpenStreetMap contributors https://www.openstreetmap.org/copyright"})
    save(a.output/"resumo_homologacao.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print("ACADEMIC SMOKE TEST COMPLETE:",a.output)
if __name__=="__main__": main()
