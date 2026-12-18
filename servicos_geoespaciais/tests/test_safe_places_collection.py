import importlib.util
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point
from agents.safe_places import catalog as c

path=Path(__file__).resolve().parents[1]/"scripts"/"safe_places"/"collect_candidates.py"
spec=importlib.util.spec_from_file_location("collect_candidates",path)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def test_collection_with_synthetic_raster(tmp_path):
    # Completely artificial geometry and elevation, for processing tests only.
    x,y=c.PROJECT.transform(-47.06,-22.9)
    full=Point(x,y).buffer(20)
    def node(i,dx,dy,name):
        lon,lat=c.UNPROJECT.transform(x+dx,y+dy)
        return dict(type="node",id=i,lon=lon,lat=lat,tags={"name":name,"amenity":"school"})
    records=[node(1,0,0,"Inside"),node(2,100,0,"Candidate"),
             node(3,100,0,"Candidate"),node(4,3000,0,"Far"),
             node(5,700,0,"No raster coverage")]
    p=tmp_path/"sample.tif"
    with rasterio.open(p,"w",driver="GTiff",height=100,width=100,count=1,dtype="float32",
                       crs="EPSG:31983",transform=from_origin(x-250,y+250,5,5),nodata=-9999) as ds:
        ds.write(np.full((100,100),650,dtype="float32"),1)
    with rasterio.open(p) as ds:
        feats,stats=m.build({"elements":records},full,ds,20)
    assert stats["inside_static_atlas"]==1 and stats["exact_duplicate"]==1 and stats["outside_buffer"]==1
    assert len(feats)==2
    assert feats[0]["properties"]["elevation_m"]==650
    assert feats[1]["properties"]["elevation_m"] is None
    assert all(f["properties"]["capacity"] is None and not f["properties"]["official_shelter_confirmed"] for f in feats)

def test_partial_overpass_rejected():
    import pytest
    with pytest.raises(ValueError):
        m.build({"remark":"timeout","elements":[]},None,None)


# Network regression tests: no live requests.
import io
import json
import urllib.error
import pytest

def complete_response():
    return json.dumps({"osm3s":{"timestamp_osm_base":"2026-12-06T12:00:00Z"},
                       "elements":[]}).encode()

def test_download_fallback_502(tmp_path, monkeypatch):
    seen=[]
    def open_mock(req, timeout):
        seen.append(req.full_url)
        if len(seen)==1:
            raise urllib.error.HTTPError(req.full_url,502,"Bad Gateway",{},io.BytesIO())
        return io.BytesIO(complete_response())
    monkeypatch.setattr(m.urllib.request,"urlopen",open_mock)
    monkeypatch.setattr(m.time,"sleep",lambda _:None)
    log=tmp_path/"attempts.json"
    raw,endpoint=m.download("test",m.DEFAULT_ENDPOINT,log)
    assert seen==[m.DEFAULT_ENDPOINT,m.FALLBACK_ENDPOINT]
    assert endpoint==m.FALLBACK_ENDPOINT
    assert raw==complete_response()
    assert [a["status"] for a in json.loads(log.read_text())]==["http_error","ok"]

@pytest.mark.parametrize("bad", [b"<html>error</html>",b'{"remark":"timeout","elements":[]}',b'{"elements":[]}'])
def test_invalid_response_fallback(tmp_path, monkeypatch, bad):
    responses=iter([bad,complete_response()])
    monkeypatch.setattr(m.urllib.request,"urlopen",lambda *a,**kw:io.BytesIO(next(responses)))
    monkeypatch.setattr(m.time,"sleep",lambda _:None)
    _,endpoint=m.download("test",m.DEFAULT_ENDPOINT,tmp_path/"attempts.json")
    assert endpoint==m.FALLBACK_ENDPOINT

def test_download_exhaustion(tmp_path,monkeypatch):
    seen=[]
    def fail(req,timeout):
        seen.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url,502,"Bad Gateway",{},io.BytesIO())
    monkeypatch.setattr(m.urllib.request,"urlopen",fail)
    monkeypatch.setattr(m.time,"sleep",lambda _:None)
    log=tmp_path/"attempts.json"
    with pytest.raises(RuntimeError,match="Nenhuma resposta completa"):
        m.download("test",m.DEFAULT_ENDPOINT,log)
    assert len(seen)==4 and len(json.loads(log.read_text()))==4

@pytest.mark.parametrize("status,headers",[(400,{}),(429,{}),(503,{"Retry-After":"120"})])
def test_no_retry_permanent_or_throttled(tmp_path,monkeypatch,status,headers):
    seen=[]
    def fail(req,timeout):
        seen.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url,status,"error",headers,io.BytesIO())
    monkeypatch.setattr(m.urllib.request,"urlopen",fail)
    log=tmp_path/"attempts.json"
    with pytest.raises(RuntimeError):
        m.download("test",m.DEFAULT_ENDPOINT,log)
    assert len(seen)==1
    assert json.loads(log.read_text())[0]["http_status"]==status

def test_no_fallback(tmp_path,monkeypatch):
    seen=[]
    def fail(req,timeout):
        seen.append(req.full_url)
        raise urllib.error.URLError("timeout")
    monkeypatch.setattr(m.urllib.request,"urlopen",fail)
    monkeypatch.setattr(m.time,"sleep",lambda _:None)
    with pytest.raises(RuntimeError):
        m.download("test",m.FALLBACK_ENDPOINT,tmp_path/"attempts.json",fallback=False)
    assert seen==[m.FALLBACK_ENDPOINT,m.FALLBACK_ENDPOINT]
