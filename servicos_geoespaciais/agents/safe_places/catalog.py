from pathlib import Path
import hashlib
import json
import os
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import transform
from pyproj import Transformer

BASE = Path(__file__).resolve().parent
ATLAS = BASE.parent / "territorial" / "atlas_data" / "atlas_suscetibilidade_v3.geojson"
CONFIG = BASE.parent / "territorial" / "atlas_v2_data" / "scenario.json"
CATALOG = Path(os.environ.get("SAFE_PLACES_CATALOG", str(BASE / "data" / "generated" / "shelters.geojson")))
ATTRIBUTION = "© OpenStreetMap contributors https://www.openstreetmap.org/copyright"
FLAGS = {"environment": "simulation", "external_public_alert_permitted": False,
         "safe_routes_confirmed": False, "official_shelters_confirmed": False,
         "operational_dispatch_enabled": False}
LIMITS = ["Protótipo acadêmico; não utilizar para evacuação real.",
          "Locais candidatos não são abrigos oficialmente aprovados.",
          "Cota absoluta e referência vertical compatível indisponíveis.",
          "Atributos operacionais desconhecidos; valores de teste são fictícios.",
          "Roteamento e fila de ajuda ainda não implementados."]
PROJECT = Transformer.from_crs(4326, 31983, always_xy=True)
UNPROJECT = Transformer.from_crs(31983, 4326, always_xy=True)
def project(g):
    return transform(g, PROJECT.transform, interleaved=False)
def unproject(g):
    return transform(g, UNPROJECT.transform, interleaved=False)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))
# Only the exact homologated file and its known Git CRLF checkout are accepted.
ATLAS_SHA256 = "0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4"
ATLAS_CRLF_SHA256 = "62d8e0d760e554285049da08792cc7b40835354e9b2312f337315cb01383e5e9"

def canonical_atlas_bytes(raw: bytes, expected: str) -> bytes:
    if expected != ATLAS_SHA256:
        raise ValueError("Versao de Atlas nao homologada")
    actual = hashlib.sha256(raw).hexdigest()
    if actual == expected:
        return raw
    if actual != ATLAS_CRLF_SHA256:
        raise ValueError("Atlas e configuracao divergentes")
    canonical = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(canonical).hexdigest() != expected:
        raise ValueError("Normalizacao do Atlas nao confere")
    return canonical

def load_atlas():
    cfg = read(CONFIG)
    canonical = canonical_atlas_bytes(ATLAS.read_bytes(), cfg["atlas_sha256"])
    features = json.loads(canonical.decode("utf-8"))["features"]
    areas = {int(f["properties"]["id_area"]): f for f in features}
    if len(features) != 171 or len(areas) != 171:
        raise ValueError("Esperados 171 IDs únicos")
    return cfg, areas
def union_for(areas, ids):
    return unary_union([project(shape(areas[i]["geometry"])) for i in ids])
def load_candidates(cfg):
    if not CATALOG.exists():
        return None
    fc = read(CATALOG)
    if fc.get("atlas_sha256") != cfg["atlas_sha256"] or fc.get("type") != "FeatureCollection":
        raise ValueError("Catálogo incompatível com o Atlas")
    seen = set()
    for f in fc["features"]:
        p = f["properties"]
        g = shape(f["geometry"])
        if (g.geom_type != "Point" or g.is_empty or not g.is_valid
                or not (-180 <= g.x <= 180 and -90 <= g.y <= 90)):
            raise ValueError("Geometria de candidato inválida")
        if p["candidate_id"] in seen or p.get("official_shelter_confirmed") is not False:
            raise ValueError("ID duplicado ou aprovação não suportada")
        seen.add(p["candidate_id"])
    return fc
