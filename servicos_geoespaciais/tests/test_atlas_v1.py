from fastapi.testclient import TestClient
from agents.territorial.api import app

client = TestClient(app)

def test_atlas_summary():
    r = client.get("/territorial/atlas")
    assert r.status_code == 200
    d = r.json()
    assert d["poligonos"] == 171 and d["setores_intersectados"] == 137
    assert round(d["pop_est_area_susc"]) == 13931
    assert d["tipo"] == "suscetibilidade_estatica_nao_previsao"
    assert d["tempo_chegada"] is None and d["cota_absoluta_prevista"] is None
    assert d["referencia_vertical_confirmada"] is False

def test_atlas_areas():
    r = client.get("/territorial/atlas/areas")
    assert r.status_code == 200
    d = r.json()
    assert d["type"] == "FeatureCollection" and len(d["features"]) == 171
    assert d["external_public_alert_permitted"] is False
    assert d["tipo"] == "suscetibilidade_estatica_nao_previsao"
    p = [f["properties"] for f in d["features"]]
    assert len({x["id_area"] for x in p}) == 171
    assert {x["pcj_ID"] for x in p} == {1736, 1774, 1783, 2731}
    assert all(x["alt_min"] <= x["alt_media"] <= x["alt_max"] for x in p)
