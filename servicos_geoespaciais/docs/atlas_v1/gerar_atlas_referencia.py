from pathlib import Path
import json, zipfile, copy
import geopandas as gpd
import pandas as pd
import numpy as np
import rasterio
from rasterio.features import geometry_mask, geometry_window
from shapely.geometry import mapping, MultiPolygon
from lxml import etree as ET

BASE=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent
A=gpd.read_file(BASE/'suscetibilidade_serafim_proenca_v2(1).gpkg',layer='intersection',fid_as_index=True).reset_index().rename(columns={'fid':'id_area'})
assert len(A)==171 and A.is_valid.all() and A.crs.to_epsg()==31983
S=gpd.read_file(BASE/'check349g/setores_campinas_populacao_vinculada_2022.gpkg').to_crs(A.crs)
assert S.groupby('CD_SETOR').pop_V0001.nunique().max()==1
S=S[['CD_SETOR','NM_DIST','pop_V0001','geometry']].dissolve(by='CD_SETOR',aggfunc='first',as_index=False)
S['area_setor_m2']=S.area
assert len(S)==2592 and S.is_valid.all() and (S.area>0).all()
with rasterio.open(BASE/'mdt_serafim_proenca.tif') as r:
    assert r.crs.to_epsg()==31983 and r.res==(5,5)
    stats=[]
    for geom in A.geometry:
        w=geometry_window(r,[mapping(geom)])
        ar=r.read(1,window=w,masked=True)
        inside=geometry_mask([mapping(geom)],out_shape=ar.shape,transform=r.window_transform(w),invert=True)
        valid=inside & ~np.ma.getmaskarray(ar) & np.isfinite(ar.data)
        vals=ar.data[valid].astype('float64')
        stats.append(dict(alt_n=int(valid.sum()),alt_n_total=int(inside.sum()),alt_cob_pct=100*valid.sum()/inside.sum() if inside.any() else None,alt_min=float(vals.min()) if len(vals) else None,alt_media=float(vals.mean()) if len(vals) else None,alt_mediana=float(np.median(vals)) if len(vals) else None,alt_max=float(vals.max()) if len(vals) else None))
A=pd.concat([A,pd.DataFrame(stats)],axis=1)
assert A.alt_n.gt(0).all()
# intersect only actual susceptible surfaces, never sum whole sector populations
I=gpd.overlay(A[['id_area','Classe','pcj_ID','geometry']],S,how='intersection',keep_geom_type=True)
I['area_inter_m2']=I.area
I=I[I.area_inter_m2>0].copy()
I['pop_est']=I.pop_V0001*I.area_inter_m2/I.area_setor_m2
A['pop_est']=A.id_area.map(I.groupby('id_area').pop_est.sum()).fillna(0)
A['n_setores']=A.id_area.map(I.groupby('id_area').CD_SETOR.nunique()).fillna(0).astype(int)
# aggregate unique exposure using union, independent of tiny boundary overlaps
U=gpd.GeoDataFrame({'geometry':[A.geometry.union_all()]},crs=A.crs)
J=gpd.overlay(S,U,how='intersection',keep_geom_type=True)
J['area_susc_m2']=J.area
J['fracao_susc']=J.area_susc_m2/J.area_setor_m2
assert J.fracao_susc.max()<=1+1e-7
J['pop_est']=J.pop_V0001*J.fracao_susc
J=J[J.area_susc_m2>0].copy()
assert abs(I.pop_est.sum()-J.pop_est.sum())<0.01
assert A.is_valid.all() and J.is_valid.all()
for df in [A,J]:
    df.geometry=df.geometry.map(lambda x: MultiPolygon([x]) if x.geom_type=='Polygon' else x)
A.to_file(OUT/'atlas_suscetibilidade_v3.gpkg',layer='atlas_suscetibilidade_v3',driver='GPKG',index=False)
J.to_file(OUT/'populacao_exposta_setores.gpkg',layer='populacao_exposta_setores',driver='GPKG',index=False)
A.drop(columns='geometry').to_csv(OUT/'atlas_suscetibilidade_v3.csv',index=False,encoding='utf-8-sig')
# share compact geometry with integration, geographic lon/lat
A[['id_area','Classe','pcj_ID','prioridade_susc','area_susc_m2','alt_min','alt_media','alt_mediana','alt_max','alt_cob_pct','pop_est','geometry']].to_crs(4326).to_file(OUT/'atlas_suscetibilidade_v3.geojson',driver='GeoJSON',index=False)
summary={'cenario':'serafim_proenca','tipo':'suscetibilidade_estatica_nao_previsao','setores_unicos_base':len(S),'populacao_base':int(S.pop_V0001.sum()),'poligonos':len(A),'area_susc_km2_uniao':float(U.area.iloc[0]/1e6),'setores_intersectados':int(J.CD_SETOR.nunique()),'pop_est_area_susc':float(J.pop_est.sum()),'pop_est_por_classe':{k:float(v) for k,v in I.groupby('Classe').pop_est.sum().items()},'pop_est_por_microbacia':{str(k):float(v) for k,v in I.groupby('pcj_ID').pop_est.sum().items()},'poligonos_alt_cob_integral':int((A.alt_n==A.alt_n_total).sum()),'poligonos_alt_cob_parcial':int((A.alt_n<A.alt_n_total).sum()),'cobertura_agregada_pct':float(100*A.alt_n.sum()/A.alt_n_total.sum()),'alt_min':float(A.alt_min.min()),'alt_max':float(A.alt_max.max()),'metodo_pop':'populacao do setor unico multiplicada pela fracao de area intersectada; distribuicao uniforme hipotetica; nao e previsao de inundacao','tempo_chegada':None,'cota_absoluta_prevista':None,'referencia_vertical_confirmada':False}
(OUT/'resumo_atlas.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
# preserve previous approved vector style
with zipfile.ZipFile(BASE/'AgenteImpactoTerritorial_Etapa03_v2.qgz') as z:
    root=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.qgs'))))
m=next(x for x in root.findall('.//projectlayers/maplayer') if x.findtext('layername')=='suscetibilidade_serafim_proenca_v2')
q=ET.Element('qgis',version='3.44.16-Solothurn',styleCategories='Symbology')
for tag in ['renderer-v2','blendMode','featureBlendMode','layerOpacity']:
    if m.find(tag) is not None:q.append(copy.deepcopy(m.find(tag)))
ET.SubElement(q,'layerGeometryType').text='2'
(OUT/'atlas_suscetibilidade_v3.qml').write_bytes(ET.tostring(q,pretty_print=True,xml_declaration=True,encoding='UTF-8',doctype='<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">'))
print(json.dumps(summary,ensure_ascii=False,indent=2))
