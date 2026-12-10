"""Local API smoke test. Use a NEW disposable SQLite database; never real data."""
import argparse,json,os,urllib.request,urllib.error
from pathlib import Path
from uuid import uuid4
BASE="http://127.0.0.1:8008/safe-places"
def call(path,method="GET",body=None,expected=200,auth=True):
    headers={"Content-Type":"application/json"}
    if auth: headers["X-Simulation-Token"]=os.environ["SAFE_PLACES_SIMULATION_TOKEN"]
    data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None
    request=urllib.request.Request(BASE+path,data=data,headers=headers,method=method)
    try:
        with urllib.request.urlopen(request,timeout=240) as response:
            code=response.status; result=json.loads(response.read())
    except urllib.error.HTTPError as e:
        code=e.code;result=json.loads(e.read())
    if code!=expected: raise RuntimeError(f"{method} {path}: {code}, expected {expected}: {result.get('detail','')}")
    return result
def check(cond,msg):
    if not cond: raise RuntimeError(msg)
def save(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stage4-request",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    original=json.loads(args.stage4_request.read_text(encoding="utf-8-sig"))
    env={"environment":"simulation"}
    queue=call("/help-requests")
    check(queue["total"]==0,"Use a fresh empty simulation DB")
    call("/help-requests",expected=401,auth=False)
    low={**env,"client_request_id":str(uuid4()),"territorial_report":original["territorial_report"],
         "profile":original["profile"],"urgency":"low","reason":"other_simulated_need"}
    high={**low,"client_request_id":str(uuid4()),"urgency":"high","reason":"mobility_support",
          "profile":{**low["profile"],"mobility":"reduced","needs_accessible_destination":True}}
    x=call("/help-requests","POST",low,201)
    y=call("/help-requests","POST",high,201)
    again=call("/help-requests","POST",high,201)
    check(y["id"]==again["id"] and again["idempotent_replay"],"Duplicate created")
    queue=call("/help-requests?status=pending")
    check(queue["total"]==2 and queue["requests"][0]["id"]==y["id"],"Priority ordering failed")
    save(args.output/"fila_priorizada.json",queue)
    url="/help-requests/"+y["id"]
    call(url,"PATCH",{**env,"expected_version":1,"status":"completed"},409)
    first=call(url,"PATCH",{**env,"expected_version":1,"status":"in_progress"})
    end=call(url,"PATCH",{**env,"expected_version":first["version"],"status":"completed"})
    details=call(url);check(end["status"]=="completed" and len(details["history"])==3,"Audit failed")
    save(args.output/"historico_solicitacao.json",details)
    guide=call("/guidance","POST",{**env,"profile":high["profile"],"recommendation_status":"route_profile_not_supported"})
    check(guide["offer_simulated_help_request"] and not guide["automatic_help_request_created"],"Guidance failed")
    save(args.output/"orientacoes.json",guide)
    before=call("/recommend","POST",original)
    check(before["recommendation_status"]=="demonstrative_paths_only","Baseline recommendation unavailable")
    cid=before["principal"]["candidate_id"]
    op=call("/operational-status")
    row=next(r for r in op["records"] if r["candidate_id"]==cid)
    check(row["status_version"]==0,"Use a fresh DB without overrides")
    path="/shelters/"+cid+"/status"
    update=call(path,"PATCH",{**env,"expected_version":0,"available":False,"capacity":row["capacity"],"occupancy":row["occupancy"]})
    try:
        after=call("/recommend","POST",original)
        evaluation=next(r for r in after["candidate_evaluations"] if r["candidate_id"]==cid)
        check(not evaluation["eligible_in_simulation"] and "simulated_unavailable" in evaluation["reasons"],"Override not applied")
        check(not after["safe_routes_confirmed"] and not after["operational_dispatch_enabled"],"Safety flags changed")
        save(args.output/"recomendacao_antes.json",before)
        save(args.output/"recomendacao_depois.json",after)
        save(args.output/"status_atualizado.json",update)
    finally:
        restored=call(path,"PATCH",{**env,"expected_version":update["record"]["status_version"],"available":row["available"],"capacity":row["capacity"],"occupancy":row["occupancy"]})
        save(args.output/"status_restaurado.json",restored)
    result={**env,"queue_count":2,"priority_low":x["priority"],"priority_high":y["priority"],
            "idempotency_verified":True,"transitions_verified":True,"guidance_verified":True,
            "candidate_id_temporarily_unavailable":cid,"override_affects_recommendation":True,
            "status_values_restored":True,"real_dispatch_performed":False,"reservation_created":False}
    save(args.output/"resumo_homologacao_etapa05.json",result)
    print(json.dumps(result,indent=2))
    print("STAGE 05 ACADEMIC SMOKE TEST COMPLETE")
if __name__=="__main__":main()
