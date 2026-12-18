"""Run inside QGIS Python console. Does not change source files."""
from pathlib import Path
import json
from qgis.core import (QgsProject,QgsVectorLayer,QgsLineSymbol,QgsMarkerSymbol,
                       QgsFillSymbol,QgsRuleBasedRenderer)
base=Path.home()/"Documents"/"dados-xo-el-nino"/"processados"/"issue8"/"rede_viaria"
dirs=[p for p in base.glob("grafo_*") if (p/"relatorio_grafo_viario.json").is_file()]
if not dirs: raise RuntimeError("Nenhum grafo completo")
pasta=max(dirs,key=lambda p:p.stat().st_mtime)
r=json.loads((pasta/"relatorio_grafo_viario.json").read_text(encoding="utf-8"))
if not r.get("graphml_roundtrip_verified"): raise RuntimeError("Grafo nao verificado")
project=QgsProject.instance()
root=project.layerTreeRoot()
group=root.findGroup("09 - Rede viaria para roteamento")
if group is None:group=root.insertGroup(0,"09 - Rede viaria para roteamento")
def layer(name,filename):
    path=pasta/filename
    found=project.mapLayersByName(name)
    if len(found)>1: raise RuntimeError("Camadas duplicadas: "+name)
    if found:
        if Path(found[0].source().split("|")[0]).resolve()!=path.resolve():
            raise RuntimeError("Camada existente de outra execucao: "+name)
        return found[0]
    v=QgsVectorLayer(str(path),name,"ogr")
    if not v.isValid():raise RuntimeError("Camada invalida: "+name)
    project.addMapLayer(v,False);group.insertLayer(0,v)
    return v
nodes=layer("Nos OSM - inventario","road_nodes.geojson")
nodes.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name":"circle","color":"60,90,115,160","outline_style":"no","size":"0.8"}))
edges=layer("Segmentos viarios - inventario","road_edges.geojson")
root_rule=QgsRuleBasedRenderer.Rule(None)
for name,expr,color,width in [
    ("Intersecao com Atlas",'"intersects_static_atlas" = true',"195,45,55,220","0.42"),
    ("Candidato pedestre fora do Atlas",'"intersects_static_atlas" = false AND "pedestrian_candidate" = true',"80,110,140,190","0.18"),
    ("Excluido da politica pedestre",'"intersects_static_atlas" = false AND "pedestrian_candidate" = false',"160,160,160,155","0.16")
]:
    rule=QgsRuleBasedRenderer.Rule(QgsLineSymbol.createSimple({"line_color":color,"line_width":width,"line_width_unit":"MM"}))
    rule.setLabel(name);rule.setFilterExpression(expr);root_rule.appendChild(rule)
edges.setRenderer(QgsRuleBasedRenderer(root_rule))
group.setItemVisibilityChecked(True)
root.findLayer(nodes.id()).setItemVisibilityChecked(False)
root.findLayer(edges.id()).setItemVisibilityChecked(True)
# Fix rectangle's fill; use a unique layer name if already renamed.
for name in ("recorte_viario","Recorte viario - 3 km"):
    for v in project.mapLayersByName(name):
        v.renderer().setSymbol(QgsFillSymbol.createSimple({"color":"255,255,255,0","style":"no","outline_color":"35,100,190,255","outline_style":"dash","outline_width":"0.8"}))
        v.triggerRepaint();iface.layerTreeView().refreshLayerSymbology(v.id())
for v in (nodes,edges):
    v.triggerRepaint();iface.layerTreeView().refreshLayerSymbology(v.id())
print("Pasta:",pasta)
print("Nos:",nodes.featureCount(),"Segmentos:",edges.featureCount())
print("Salve uma copia do projeto. Vermelho = intersecao estatica, nao inundacao real.")
