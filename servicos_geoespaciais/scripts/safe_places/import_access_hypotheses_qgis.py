"""Run in QGIS Python console after Save As a new project copy."""
from pathlib import Path
from qgis.core import (QgsProject,QgsVectorLayer,QgsLineSymbol,QgsMarkerSymbol,
                       QgsRuleBasedRenderer,QgsSingleSymbolRenderer)
import json
base=Path.home()/"Documents"/"dados-xo-el-nino"/"processados"/"issue8"/"rede_viaria"
dirs=[p for p in base.glob("conexoes_*") if (p/"relatorio_conexoes_grafo.json").is_file()]
if not dirs: raise RuntimeError("Nenhuma auditoria completa.")
folder=max(dirs,key=lambda p:p.stat().st_mtime)
r=json.loads((folder/"relatorio_conexoes_grafo.json").read_text(encoding="utf-8"))
if r.get("status")!="experimental_graph_audit_complete":raise RuntimeError("Auditoria incompleta")
project=QgsProject.instance();root=project.layerTreeRoot()
group=root.findGroup("10 - Hipoteses geometricas de acesso")
if group is None:group=root.insertGroup(0,"10 - Hipoteses geometricas de acesso")
def load(name,filename):
    existing=project.mapLayersByName(name);path=folder/filename
    if len(existing)>1:raise RuntimeError("Camada duplicada: "+name)
    if existing:
        if Path(existing[0].source().split("|")[0]).resolve()!=path.resolve():
            raise RuntimeError("Camada de outra execucao: "+name)
        return existing[0]
    l=QgsVectorLayer(str(path),name,"ogr")
    if not l.isValid():raise RuntimeError("Camada invalida: "+name)
    project.addMapLayer(l,False);group.insertLayer(0,l)
    return l
links=load("Conectores hipoteticos - nao transitaveis confirmados","shelter_access_links.geojson")
links.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"line_color":"155,75,180,255","line_style":"dash","line_width":"0.65"})))
points=load("Nos candidatos de acesso - hipoteses","shelter_access_points.geojson")
points.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name":"circle","color":"155,75,180,255","outline_color":"255,255,255,255","outline_width":"0.25","size":"2.5"})))
group.setItemVisibilityChecked(True)
for l in (links,points):
    root.findLayer(l.id()).setItemVisibilityChecked(True)
    l.triggerRepaint();iface.layerTreeView().refreshLayerSymbology(l.id())
# More robust style for GeoJSON Boolean fields, regardless of provider representation.
edges=project.mapLayersByName("Segmentos viarios - inventario")
if len(edges)==1:
    l=edges[0]
    hit='lower(to_string("intersects_static_atlas")) IN (\'true\',\'1\',\'t\')'
    ped='lower(to_string("pedestrian_candidate")) IN (\'true\',\'1\',\'t\')'
    rr=QgsRuleBasedRenderer.Rule(None)
    for label,expr,color,width in [
        ("Intersecao estatica com Atlas",hit,"195,45,55,255","0.45"),
        ("Candidato pedestre fora do Atlas",f"NOT ({hit}) AND ({ped})","65,95,125,230","0.22"),
        ("Demais segmentos",f"NOT ({hit}) AND NOT ({ped})","145,145,145,190","0.17")]:
        rule=QgsRuleBasedRenderer.Rule(QgsLineSymbol.createSimple({"line_color":color,"line_width":width}))
        rule.setFilterExpression(expr);rule.setLabel(label);rr.appendChild(rule)
    # Fallback avoids hiding features with unexpected null field representations.
    other=QgsRuleBasedRenderer.Rule(QgsLineSymbol.createSimple({"line_color":"145,145,145,180","line_width":"0.17"}))
    other.setIsElse(True);other.setLabel("Outros / atributo desconhecido");rr.appendChild(other)
    l.setRenderer(QgsRuleBasedRenderer(rr));l.triggerRepaint();iface.layerTreeView().refreshLayerSymbology(l.id())
    node=root.findLayer(l.id());node.setItemVisibilityChecked(True)
    print("Segmentos:",l.featureCount(),"SRC:",l.crs().authid())
print("Hipoteses:",points.featureCount(),"Linhas:",links.featureCount())
print("Salve o projeto. Linhas roxas sao aproximacoes geometricas, nao caminhos de evacuacao.")
