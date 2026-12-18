# Xô El Niño — Issue #6 — Atlas territorial estático V1

Entrega parcial para integração acadêmica. Não é uma previsão de inundação nem sistema operacional de evacuação.

## QGIS 3.44
1. Extraia os arquivos na pasta `C:\Users\lacos\Documents\dados-xo-el-nino\processados\atlas_issue6_v1`.
2. Arraste `atlas_suscetibilidade_v3.gpkg`, `populacao_exposta_setores.gpkg` e `hidrografia_serafim_proenca_corrigida.gpkg` ao QGIS. Cada arquivo possui somente uma camada. Os QML de mesmo nome devem acompanhar os GPKG. Caso o estilo não carregue automaticamente, use Properties > Style > Load Style e selecione o QML correspondente.
3. Mantenha a hidrografia corrigida acima do atlas V3 e este acima do MDT. Desative as versões antigas e a camada de população quando não estiver analisando população. Preserve os arquivos anteriores. Salve o projeto.

## Conteúdo
- Atlas V3: 171 polígonos EPSG:31983, com atributos anteriores e id_area (FID original), alt_n (pixels válidos), alt_n_total (centros de pixel no polígono), alt_cob_pct, alt_min, alt_media, alt_mediana, alt_max, pop_est (estimativa fracionária), n_setores.
- População exposta: 137 setores únicos, geometria recortada à união das áreas suscetíveis, população total do setor, área integral, área suscetível, fração e estimativa de exposição.
- Hidrografia corrigida: quatro linhas; nomes UTF-8 corrigidos e reprojeção para EPSG:31983 a partir da atribuição EPSG:3857 existente no projeto. Não equivale a validação topográfica de campo.
- GeoJSON do atlas: EPSG:4326 (longitude, latitude) para integração; CSV para inspeção; JSON de resumo.
- gerar_atlas.py: referência do cálculo de altimetria e população, requer Python, geopandas, pandas, numpy, rasterio, shapely, lxml e as fontes originais nos caminhos especificados no script (estrutura de trabalho usada na análise).

## Metodologia e limitações
Fontes: malha e população IBGE Censo 2022 (arquivos enviados), suscetibilidade SGB Campinas 2015 (V2 corrigida), MDT SGB Campinas 2015 recortado (5 m), delimitação PCJ e hidrografia do projeto. Estatísticas zonais com centros de pixels válidos, excluindo NoData, sem interpolação. 159 polígonos com cobertura completa e 12 parcial; referência vertical e precisão pendentes. Não comparar diretamente centímetros relativos do sensor com valores do MDT.

Consolidação por CD_SETOR, preservando uma população por setor. Estimativa = população do setor x fração de sua área que intersecta a suscetibilidade. Total por união das áreas; classes e microbacias por interseção. Aproximação de distribuição uniforme; não representa localização individual, população atingida em um evento ou previsão. Somar valores fracionários antes de arredondar. Sem cadastro de vulnerabilidade, cotas históricas calibradas, ruas, bairros ou equipamentos verificados neste pacote. Sem autorização para alerta ou evacuação. Não há estimativa física de chegada da água.

## Integração opcional com API existente
Branch consultada: `feature/issue-6-impacto-territorial-v1`. Copie a pasta `integracao/agents/territorial/` para `agents/territorial/` no repositório, preservando arquivos existentes. Em `agents/territorial/api.py`, após a criação de `app`, acrescente:

```python
from .atlas_router import router as atlas_router
app.include_router(atlas_router)
```

O contrato POST `/territorial/analyze` existente permanece inalterado (catálogo demonstrativo). Os novos GET `/territorial/atlas` e `/territorial/atlas/areas` são consultas estáticas, sem associação automática a station_id. O segundo retorna GeoJSON. O agente #8 pode consumir geometrias para testes acadêmicos, nunca classificá-las como manchas de um evento ou inferir destinos seguros. Para usar o atlas no POST de previsão, ainda é necessário alinhar um cenário simulado e seus limiares, deixando explícita a ausência de calibração real.

Após integrar, execute os testes existentes e valide os dois GETs no Swagger `/docs`. Não há alteração efetuada no GitHub neste pacote.
