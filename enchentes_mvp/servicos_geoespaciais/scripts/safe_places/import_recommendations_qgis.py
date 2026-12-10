from pathlib import Path
from qgis.core import QgsProject,QgsVectorLayer,QgsLineSymbol,QgsCategorizedSymbolRenderer,QgsRendererCategory
base=Path.home()/"Documents"/"dados-xo-el-nino"/"processados"/"issue8"/"recomendacoes"
folders=[p for p in base.glob("demo_*") if (p/"resumo_homologacao.json").is_file() and (p/"caminhos_demonstrativos.geojson").is_file()]
if not folders: raise RuntimeError("Nenhuma homologacao concluida.")
folder=max(folders,key=lambda p:p.stat().st_mtime)
project=QgsProject.instance()
name="Caminhos demonstrativos - ate nos de aproximacao"
if project.mapLayersByName(name): raise RuntimeError("Camada ja existente. Remova-a antes de importar novamente.")
layer=QgsVectorLayer(str(folder/"caminhos_demonstrativos.geojson"),name,"ogr")
if not layer.isValid(): raise RuntimeError("Camada invalida.")
cats=[]
for value,color,label in [("principal","40,103,180,255","Principal - simulacao"),("alternative","143,72,170,255","Reserva - simulacao")]:
    sym=QgsLineSymbol.createSimple({"line_color":color,"line_width":"0.8","line_style":"dash"})
    cats.append(QgsRendererCategory(value,sym,label))
layer.setRenderer(QgsCategorizedSymbolRenderer("role",cats))
tree=project.layerTreeRoot()
group=tree.findGroup("11 - Caminhos demonstrativos")
if group is None: group=tree.insertGroup(0,"11 - Caminhos demonstrativos")
project.addMapLayer(layer,False); group.insertLayer(0,layer); layer.triggerRepaint()
print("Caminhos academicos importados:",layer.featureCount(),folder)
