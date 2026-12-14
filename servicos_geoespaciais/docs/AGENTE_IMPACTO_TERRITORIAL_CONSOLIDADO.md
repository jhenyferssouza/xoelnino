# Xô El Niño — Agente de Impacto Territorial (Issue #6)

**Equipe Orthos | Residência em IA | Entrega acadêmica — 05/12/2026**

Referência consolidada para os desenvolvedores, frontend, demais agentes e mentores. Abrange o motor demonstrativo original, a construção do Atlas Territorial e a análise integrada do cenário simulado. A documentação histórica permanece disponível. **Não utilizar para alertas públicos, evacuação real, previsão hidráulica ou certificação de rotas seguras.**

## 1. Visão geral e arquitetura

O agente #6 contextualiza geograficamente a previsão de nível da água: identifica áreas suscetíveis selecionadas por regras demonstrativas, estima a população potencialmente exposta e relaciona vias, localidades, UTBs, locais de ensino e saúde e indicadores demográficos.

Fluxo proposto: Monitoramento → Previsão (#5) → Orquestrador (#10) / Impacto Territorial (#6) → Locais Seguros (#8), Comunicação (#7) e frontend. A homologação local do #6 está concluída; a integração ponta a ponta depende do alinhamento entre os agentes.

| Modalidade | Origem dos dados | Interface |
|---|---|---|
| Consulta estática | Atlas geográfico real de Campinas | GET /territorial/atlas e /territorial/atlas/areas |
| Motor demonstrativo original | Zonas, setores, vias e equipamentos fictícios | POST /territorial/analyze |
| Análise territorial integrada | Atlas real selecionado por limiares de uma previsão simulada | POST /territorial/v2/analyze |

**Para o frontend integrado, utilizar a terceira modalidade e os GETs do Atlas real.** O motor original permanece disponível para compatibilidade e testes. Seus `zone_id` fictícios não correspondem aos `id_area` reais. Nunca apresentar ruas fictícias como reais.

## 2. Cenário e fontes de dados

`WOKWI-RIO-01` → `serafim_proenca` → microbacias PCJ 1736, 1774, 1783 e 2731. O recorte de aproximadamente 68 km² está associado aos córregos Serafim e Proença, em Campinas. A estação é simulada, sem coordenadas de instalação física ou referência vertical calibrada. A associação lógica e os limiares executáveis estão em `agents/territorial/atlas_v2_data/scenario.json`; o acordo com a equipe permanece pendente.

| Base | Resultado do processamento |
|---|---|
| PCJ e hidrografia do projeto | 4 microbacias, 4 linhas de hidrografia corrigida |
| SGB/CPRM Campinas 2015 | 171 polígonos de suscetibilidade, união de 8,690990 km²; raster de elevação com pixels de 5 m |
| IBGE Censo 2022 | 2.592 setores únicos, 1.139.047 habitantes na base municipal; 137 setores intersectados; 13.931,19 habitantes estimados nas áreas suscetíveis |
| OpenStreetMap (04/12/2026) | 905 registros viários, 265 nomes distintos normalizados; aproximadamente 87,12 km de extensão intersectada no Atlas completo |
| CNEFE 2022 | 62 localidades, 73 áreas com informação, 98 sem informação, 174 associações área-localidade |
| Prefeitura de Campinas (PD2018) | 19 siglas e 20 denominações territoriais UTB; cobertura espacial aproximada de 99,76% |
| CNEFE + INEP Censo Escolar 2025 | 18 endereços candidatos de ensino, 4 associações nominais preliminares |
| CNES setembro/2026 | 69 UBS tipo 02 cadastradas ativas em Campinas; nenhuma intersecta diretamente o Atlas completo |
| IBGE — demografia | Aproximadamente 603 crianças de 0–4 anos e 2.891 idosos de 60+; estimativas parciais, sem imputação |

### 2.1. Exposição estática por classe e microbacia

| Classe | Polígonos | População estimada |
|---|---:|---:|
| Alta | 12 | 4.339,12 |
| Média (`Media`) | 100 | 1.776,78 |
| Baixa | 59 | 7.815,29 |
| Total | 171 | 13.931,19 |

| ID PCJ | População estimada |
|---|---:|
| 1736 | 10.233,01 |
| 1774 | 2.131,01 |
| 1783 | 682,78 |
| 2731 | 884,39 |

Esses valores representam a exposição potencial estática ao recorte de suscetibilidade, não pessoas atingidas em um evento. Fonte: `agents/territorial/atlas_data/resumo_atlas.json` e relatórios de coleta e complemento.

## 3. Construção do Atlas Territorial e metodologia

### 3.1. Preparação no QGIS e processamento em Python

1. Vincular população agregada do IBGE à malha por CD_SETOR e conferir unicidade.
2. Selecionar microbacias PCJ por interseção com a hidrografia. A base municipal remota indisponível foi substituída pela base regional local. Preservar IDs e nomes ausentes sem inventar identificações.
3. Corrigir geometrias da camada SGB (1.520 feições válidas após correção), intersectar com o recorte, conferir áreas e classes. O resultado final tem 171 polígonos.
4. Criar máscara MultiPolygon válida e recortar `mdt5.tif`, mantendo pixels de 5 × 5 m. Calcular mínimo, média, mediana, máximo e cobertura por polígono com centros de pixel, excluindo NoData, sem interpolação.
5. Cruzar setores censitários com a união das áreas suscetíveis, ponderando população por fração de área.
6. Cruzar vias OSM, endereços CNEFE com filtro de qualidade geográfica, limites e interseções UTB, candidatos de ensino conferidos nominalmente com INEP e UBS cadastradas no CNES.
7. Calcular estimativas parciais de crianças e idosos; preservar dados ausentes, cobertura espacial e contagem de setores sem informação.
8. Exportar GeoPackages em EPSG:31983 (SIRGAS 2000 / UTM 23S) para medidas locais e GeoJSON em WGS84 (longitude, latitude) para integração. O catálogo integrado verifica o SHA-256 do Atlas e a consistência de IDs. Registrar fontes, datas, hashes e limitações.

A hidrografia corrigida foi reprojetada a partir da atribuição EPSG:3857 existente no projeto; não equivale a validação topográfica de campo. A camada final tem 159 áreas com cobertura altimétrica integral e 12 parcial, cobertura agregada de 99,975%. Nas áreas suscetíveis, as elevações variam de 576,817 a 699,748; a referência vertical e a precisão requerem confirmação. Não confundir essa faixa com a do raster inteiro nem com o nível relativo do sensor.

### 3.2. Estimativa populacional

Para a área A e os setores Sᵢ:

**P̂(A) = Σᵢ Pᵢ × área(A ∩ Sᵢ) / área(Sᵢ)**

Pᵢ é a população total do setor. A hipótese de distribuição uniforme não identifica a localização real dos moradores. Somar valores fracionários antes do arredondamento; para o total estático, utilizar o cálculo sobre a união das áreas. No Atlas arquivado, a diferença entre soma e união geométrica é inferior a 0,01 m²; o motor integrado soma a estimativa de cada ID selecionado uma única vez. O motor original calcula a união das zonas fictícias em EPSG:5880, projeção de área equivalente, evitando dupla contagem.

A metodologia demográfica é análoga, porém parcial e sem imputação. Cobertura indica proporção de área com informação, não proporção de habitantes. Não expor dados pessoais, endereços brutos ou registros nominais.

### 3.3. Interpretação das entidades territoriais

- Vias: interseção 2D não comprova bloqueio, inundação, ponte ou túnel afetado. `comprimento_m` corresponde ao trecho intersectado no Atlas completo, não à extensão inundada na seleção.
- Localidades: evidências do CNEFE não são limites oficiais de bairros.
- UTBs: recortes de planejamento municipal, não necessariamente bairros individuais.
- Ensino: os 18 candidatos CNEFE e quatro associações nominais INEP não confirmam a localização ou funcionamento de 18 escolas.
- UBS: o cadastro CNES é uma fotografia da competência de setembro de 2026. Proximidade por distância plana não prova acesso seguro, disponibilidade ou capacidade.
- Ausência de registro ou ausência de seleção não significa ausência de risco.

### 3.4. Abrir as camadas no QGIS (opcional)

Na pasta [data/territorial/atlas_v1](../data/territorial/atlas_v1/), importar `atlas_suscetibilidade_v3.gpkg`, `populacao_exposta_setores.gpkg` e `hidrografia_serafim_proenca_corrigida.gpkg`. Manter os arquivos QML correspondentes ao lado dos GPKG; se necessário, Properties > Style > Load Style. Hidrografia acima do Atlas, população em camada separada; alta em vermelho, média em laranja e baixa em amarelo-claro.

As coleções complementares podem ser carregadas diretamente de [atlas_v2_data](../agents/territorial/atlas_v2_data/). O projeto QGZ local e os rasters MDT não estão incluídos na publicação e não são necessários para a API. A reprodução integral do processamento exige fontes, dependências e caminhos originais descritos no [registro de processamento](atlas_v1/PROCESSAMENTO.md).

## 4. Contrato de entrada e regras operacionais

A referência executável é [models.py](../agents/territorial/models.py), [forecast_demo.json](../forecast_demo.json) e `/openapi.json`.

| Campo | Regra |
|---|---|
| event_id, station_id | Texto com mínimo de 3 caracteres |
| issued_at | Data/hora ISO 8601 com fuso |
| environment | simulation (real é rejeitado na análise integrada) |
| measurement_reference | relative_sensor_cm |
| points | Pelo menos 2 pontos; horizontes inteiros únicos e crescentes, iniciando em 0, até 360 minutos |
| points[].level_cm | Nível relativo em cm; 0 a 100000 no schema |
| points[].overflow_probability | Opcional, 0 a 1; null se indisponível |
| points[].low_level_cm / high_level_cm | Opcionais, não negativos, intervalo coerente |

Não incluir `scenario_id` na raiz do POST: o modelo rejeita campos extras. Caso a Previsão forneça metros ou horizontes diferentes, alinhar adaptador e semântica com #5/#10. Não confundir altura relativa e altitude absoluta.

| Classe | Limiar demonstrativo | Prioridade estática |
|---|---:|---:|
| Alta | 150 cm | 3 |
| Média | 220 cm | 2 |
| Baixa | 300 cm | 1 |

Primeiro cruzamento crescente por interpolação linear:
**t = t₁ + (L − h₁)(t₂ − t₁)/(h₂ − h₁)**.
Se o primeiro nível já atingiu L, t = 0. Se não houver cruzamento, a classe não é selecionada. O tempo é arredondado a uma casa decimal. Ordenação do motor integrado: tempo, prioridade decrescente e ID.

Os limiares são propostas não calibradas, diferentes das cotas críticas do Monitoramento. A probabilidade e os intervalos da previsão são informativos; não acionam seleção. Não existe cálculo de propagação da cheia a montante/jusante, cota absoluta prevista ou tempo físico de chegada da água.

O motor original vincula zonas fictícias à estação, exige método de mapeamento declarado, valida geometrias, rejeita uso do catálogo demonstrativo em ambiente real, calcula população pela união e retorna `affected_zones`, `classification`, `total_population_estimate`, `impacted_streets`, `critical_facilities`, `data_sources` e `limitations`. As zonas fictícias permanecem separadas do Atlas real.

O motor integrado associa IDs reais às informações processadas, retorna áreas ordenadas, estimativas e entidades relacionadas. Calcula distância plana das UBS à união das áreas selecionadas, até 1 km. Estação não mapeada, previsão real ou contrato inválido retornam HTTP 422; consulta de área desconhecida retorna 404.

## 5. Instalação, execução e interfaces

Para clone novo em Windows PowerShell:

```powershell
git clone --branch feature/issue-6-impacto-territorial-v1 https://github.com/jhenyferssouza/Agente-Orthus.git
Set-Location Agente-Orthus
python -m venv .venv
$Python = ".\.venv\Scripts\python.exe"
& $Python -m pip install -r requirements-territorial.txt
& $Python -m pip install "shapely>=2.1,<3"
& $Python -m pytest -v tests/test_territorial.py tests/test_atlas_v1.py tests/test_atlas_v2.py
& $Python -m uvicorn agents.territorial.api:app --host 127.0.0.1 --port 8006
```

Em clone existente, conferir branch e status antes de atualizar; reutilizar o ambiente virtual. A exigência adicional de Shapely 2.1+ decorre do uso de `shapely.transform(..., interleaved=False)`. Não é necessário alterar o arquivo de requisitos nesta entrega de documentação.

Swagger: http://127.0.0.1:8006/docs. OpenAPI: http://127.0.0.1:8006/openapi.json. Para outra máquina ou container, configurar URL de serviço interno e proxy autorizado. O serviço não configura CORS por padrão; não desabilitar a segurança do navegador nem expor a API experimental à internet.

| Método | Endpoint | Retorno |
|---|---|---|
| GET | /health | Saúde do serviço |
| GET | /territorial/atlas | Resumo estático |
| GET | /territorial/atlas/areas | FeatureCollection dos 171 polígonos |
| POST | /territorial/analyze | Motor original com dados fictícios |
| GET | /territorial/atlas/v2/summary | Resumos, configuração, fontes e limitações |
| GET | /territorial/atlas/v2/streets | FeatureCollection OSM |
| GET | /territorial/atlas/v2/localities | localities, utb_intersections, utb_boundaries |
| GET | /territorial/atlas/v2/facilities | education_candidates, ubs_cnes_202609 |
| GET | /territorial/atlas/v2/vulnerability | FeatureCollection demográfica parcial |
| GET | /territorial/atlas/v2/areas/{area_id} | Contexto estático; UBS intersectantes, não próximas |
| POST | /territorial/v2/analyze | Seleção territorial do cenário simulado |

Os nomes técnicos são preservados por compatibilidade. Os GETs não executam previsão de evento.

### 5.1. Arquivos necessários

| Caminho | Responsabilidade |
|---|---|
| `agents/__init__.py`, `agents/territorial/` completo | Backend, manter estrutura |
| `api.py`, `models.py`, `engine.py`, `atlas_router.py`, `atlas_v2_router.py` | Rotas, contratos, motor original, consulta e análise integrada |
| `demo_data/` | Quatro GeoJSON fictícios: zones, sectors, streets, facilities; necessários à inicialização |
| `atlas_data/` | resumo_atlas.json, atlas_suscetibilidade_v3.geojson |
| `atlas_v2_data/` | ruas_suscetiveis_osm.geojson, areas_localidades_cnefe.geojson, utbs_intersecoes.geojson, utbs_interessadas.geojson, ensino_cnefe_conferencia_inep.geojson, ubs_cnes_campinas_202609.geojson, demografia_exposicao.geojson, scenario.json e relatórios |
| `requirements-territorial.txt` | Dependências |
| `forecast_demo.json` | Fixture de teste, não previsão atual |
| `tests/test_territorial.py`, `tests/test_atlas_v1.py`, `tests/test_atlas_v2.py` | Homologação automatizada |

Frontend: não precisa de QGIS, GPKG, QML, raster, CSV ou arquivos brutos. Alternativa offline: copiar apenas o resumo e GeoJSON estáticos para a pasta pública do frontend; identificar como Atlas estático offline, sem análise de evento nem confirmação de saúde do serviço.

## 6. Aplicação no frontend e integração

![Proposta de frontend](atlas_v2/frontend_referencia.png)

*Figura de referência: mockup estático com captura do Atlas completo. A interface implementada deve destacar os IDs selecionados dinamicamente.*

1. Verificar `/health`, carregar resumo e geometria estáticos.
2. Carregar coleções de ruas, localidades/UTBs, equipamentos e demografia.
3. Receber previsão do #5 pelo #10; executar POST `/territorial/v2/analyze`.
4. Correlacionar `event_id` e `station_id`. Realçar `selected_area_ids` em `feature.properties.id_area`.
5. Ao clicar no polígono, consultar a rota de detalhe. Não usar a lista estática de UBS intersectantes como lista dinâmica de UBS próximas.
6. Exibir dados parciais, ausência de informação, fontes, avisos e atribuição OSM; impedir alertas públicos.

| Indicador | Campo de referência |
|---|---|
| Resumo estático | poligonos, area_susc_km2_uniao, setores_intersectados, pop_est_area_susc, pop_est_por_classe, pop_est_por_microbacia |
| Geometrias | features[].properties.id_area, Classe, pcj_ID, prioridade_susc, pop_est, alt_min, alt_media, alt_mediana, alt_max, alt_cob_pct |
| Áreas selecionadas | selected_area_ids.length |
| População selecionada | population_estimate |
| Vias | streets.length; osm_id identifica o registro |
| Ensino candidato | education_candidates.length |
| UBS próximas | ubs_nearby_1km.length |
| Crianças / idosos | children_0_4.estimate, older_people_60_plus.estimate; areas_with_value, areas_selected, is_partial |
| Priorização | areas[].threshold_crossing_minutes, susceptibility |
| Tempo físico / cota absoluta | physical_water_arrival_time_minutes, absolute_water_elevation_m (null) |

Exemplo de consumo em JavaScript, usando proxy de mesma origem (convenção a acordar):

```js
const BASE = '/api/territorial';
async function request(path, options = {}) {
  const r = await fetch(BASE + path, {
    ...options, headers: {Accept: 'application/json', ...options.headers}
  });
  if (!r.ok) throw new Error('Agente territorial: HTTP ' + r.status);
  return r.json();
}
async function loadTerritory(forecast) {
  const atlas = await request('/atlas/areas');
  const report = await request('/v2/analyze', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(forecast)
  });
  const selected = new Set(report.selected_area_ids);
  const fmt = n => n == null ? 'Indisponível' :
    new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 0}).format(n);
  return {atlas, report, selected, indicators: {
    areas: report.selected_area_ids.length + '/' + atlas.features.length,
    populacao: fmt(report.population_estimate),
    vias: report.streets.length, ensino: report.education_candidates.length,
    ubs: report.ubs_nearby_1km.length,
    criancas: fmt(report.children_0_4.estimate),
    idosos: fmt(report.older_people_60_plus.estimate)
  }};
}
// Leaflet: utilizar L.geoJSON(atlas, {style: f => ({
//   color: selected.has(f.properties.id_area) ? '#222' : '#999',
//   fillColor: ({Alta:'#DC2626',Media:'#F59E0B',Baixa:'#F5E69C'})[f.properties.Classe],
//   fillOpacity: selected.has(f.properties.id_area) ? .8 : .15
// })}).addTo(map);
```

Proxy: `/api/territorial/health` → `/health`; demais `/api/territorial/*` → `/territorial/*`. Exibir estados de carregamento, falhas HTTP 422/404/5xx, indisponibilidade e nova tentativa. Não usar valores fixos, não confundir `null` com zero, nem tratar ausência de seleção como ausência de risco. Para UBS, exibir `distance_to_selected_areas_m` e `safe_access_confirmed=false`. Identificadores `id_area` são específicos do Atlas publicado.

Responsabilidades: #5 confirma unidades, horizontes e probabilidades; #10 mantém evento e orquestra chamadas; #8 avalia locais, acesso e capacidade separadamente, sem inferir segurança pelo mapa; #7 mantém caráter acadêmico e bloqueia alertas públicos; frontend destaca seleção e limitações. A configuração do proxy e a integração entre serviços ainda dependem do grupo.

## 7. Homologação e resultados

Conforme logs de 05/12/2026: 17 testes aprovados, 40 avisos de descontinuação; nove GETs com HTTP 200, onze rotas disponíveis, POST integrado homologado. Código publicado no commit `9882261`. Documentação e vídeo publicados no commit `aed0a16`, conforme captura do GitHub.

A previsão de teste `EVT-DEMO-006` possui níveis relativos 100, 160, 230 e 235 cm nos horizontes 0, 60, 120 e 360 minutos; probabilidades 0,05, 0,30, 0,65 e 0,65.

| Indicador | Resultado |
|---|---:|
| Áreas selecionadas | 112/171 (12 alta, 100 média) |
| População estimada | 6.115,899728 |
| Vias associadas | 462 registros |
| Ensino candidato | 8 |
| UBS a até 1 km | 8 |
| Crianças 0–4 | 271,772159 (parcial) |
| Idosos 60+ | 1.293,783604 (parcial) |
| Áreas com valor demográfico | 95/112 |
| Cruzamento alta/média | 50 / 111,4 minutos |
| Tempo físico e cota absoluta | indisponíveis |
| Alerta público | false |

Os resultados validam funcionalidade, não precisão hidráulica ou integração ponta a ponta. Testes cobrem seleção ausente, parcial e total, ordem, união de zonas sobrepostas, estação desconhecida, sequência inválida, rejeição de previsão real, resumo, consultas e preservação de NULL.

Exportação HTTP em UTF-8, na raiz do repositório, com API em execução:

```powershell
& curl.exe --fail --silent --show-error -H "Content-Type: application/json" --data-binary "@forecast_demo.json" --output "analise_territorial_demo_utf8.json" "http://127.0.0.1:8006/territorial/v2/analyze"
if ($LASTEXITCODE -ne 0) { throw "Falha no POST" }
$Analise = Get-Content -LiteralPath "analise_territorial_demo_utf8.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$Analise.selected_area_ids.Count
```

A exportação anterior apresentou mojibake; confirmar a origem antes de alterar arquivos ou nomes.

## 8. Critérios adaptados e próximos passos

| Adaptação para o MVP | Limitação |
|---|---|
| Estação simulada vinculada ao território real | Sem estação física e referência vertical calibrada |
| Limiares demonstrativos | Sem cotas históricas/calibração; probabilidade informativa |
| Tempo até cruzamento de limiar | Não é tempo físico de chegada ou propagação de cheia |
| UTBs e localidades como referência territorial | Não são limites oficiais de cada bairro |
| Ensino candidato e UBS cadastradas | Sem confirmação de identidade/localização de todas as escolas, funcionamento atual ou acesso seguro |
| Demografia agregada parcial | Não substitui cadastro voluntário de vulneráveis |

Estimativa populacional agregada, organização/priorização demonstrativa, privacidade e documentação foram implementadas. A Issue #6 permanece aberta até aceite explícito das adaptações ou atendimento dos requisitos originais. Não emitir alertas públicos ou recomendar evacuação real. Respeitar `external_public_alert_permitted=false`, `is_hydraulic_flood_extent=false`, `physical_water_arrival_time_available=false`, `historical_flood_elevations_available=false` e `voluntary_vulnerability_registry_available=false`.

## 9. Glossário técnico

| Termo | Significado no projeto |
|---|---|
| Atlas Territorial | Conjunto de camadas geográficas e indicadores |
| Bacia / microbacia | Área de drenagem de um curso d'água, em escalas distintas |
| PCJ | Bacias dos rios Piracicaba, Capivari e Jundiaí |
| Hidrografia | Rede de cursos d'água |
| SGB/CPRM | Serviço Geológico do Brasil, fonte da carta de suscetibilidade |
| Suscetibilidade | Propensão do terreno a um processo, não ocorrência atual ou probabilidade de inundação do evento |
| Polígono / feição | Área delimitada por coordenadas / registro com geometria e atributos |
| Altimetria / MDT | Informações de elevação / Modelo Digital de Terreno; referência vertical a confirmar |
| Raster / pixel / NoData | Grade de células / célula / valor sem informação |
| SRC/CRS / EPSG | Sistema de referência de coordenadas / código identificador |
| Interseção / união | Parte espacial comum / combinação sem duplicação |
| Estatística zonal | Resumo de valores do raster dentro de uma região |
| IBGE / setor censitário | Instituto Brasileiro de Geografia e Estatística / unidade de coleta e agregação censitária |
| CNEFE | Cadastro Nacional de Endereços para Fins Estatísticos |
| UTB | Unidade Territorial Básica, recorte de planejamento municipal, não necessariamente bairro individual |
| OSM / registro viário | OpenStreetMap / trecho cadastrado de via; uma rua pode ter vários registros |
| INEP | Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira; Censo Escolar |
| CNES / UBS | Cadastro Nacional de Estabelecimentos de Saúde / Unidade Básica de Saúde |
| GeoJSON / GeoPackage / QML | Formato JSON geográfico / banco geoespacial portátil / estilo QGIS |
| API / FastAPI / Swagger / JSON | Interface entre aplicações / framework Python / documentação interativa / formato de dados |
| station_id / event_id / scenario_id | Identificadores da estação, evento e cenário |
| Limiar / cota / datum vertical | Valor de referência de seleção / elevação referida a um sistema / origem vertical da medição |
| Proxy de cruzamento | Indicador temporal demonstrativo; não chegada física da água |
| Vulnerabilidade demográfica | Indicadores etários agregados parciais; não cadastro individual |
| MVP | Produto mínimo viável, aqui para demonstração acadêmica |
| null | Informação indisponível, não zero |

## 10. Materiais, fontes e documentação histórica

- [Entregável acadêmico consolidado — Google Docs](https://docs.google.com/document/d/1WnvJltaQrh1BED5NFsgpeIZVtWbuGy2DRnOhD5ILcLc/edit)
- [Proposta de frontend](atlas_v2/frontend_referencia.png)
- [Vídeo no Google Drive](https://drive.google.com/file/d/1IyUq2y3-V_FWGtvwd8z0lx6pV4BUyjkj/view) — acesso conforme permissões do Drive.
- [Download direto do MP4 pelo GitHub](https://github.com/jhenyferssouza/Agente-Orthus/raw/refs/heads/feature/issue-6-impacto-territorial-v1/docs/atlas_v2/xo_el_nino_atlas_territorial_video.mp4) — a página de visualização do GitHub não reproduz esse arquivo.
- [Roteiro do vídeo](atlas_v2/ROTEIRO_VIDEO.md) — apresentação narrada a partir de capturas reais do QGIS, não gravação ao vivo.
- [Motor demonstrativo original](AGENTE_IMPACTO_TERRITORIAL.md), [processamento do Atlas](atlas_v1/PROCESSAMENTO.md), [contrato inicial](atlas_v1/CONTRATO_INTEGRACAO.md), [guia complementar de integração](atlas_v2/README.md), [validação](atlas_v2/VALIDACAO.md), [README da branch](../README.md).
- [Issue #6](https://github.com/jhenyferssouza/Agente-Orthus/issues/6) e [Issue #8](https://github.com/jhenyferssouza/Agente-Orthus/issues/8).
- [SGB — carta de Campinas](https://rigeo.sgb.gov.br/items/8d04f349-ba43-483b-8100-d48c405808ce), [IBGE — Censo 2022](https://www.ibge.gov.br/estatisticas/sociais/populacao/22827-censo-demografico-2022.html?edicao=41852&t=downloads), [Prefeitura de Campinas — metadados espaciais](https://portal-adm.campinas.sp.gov.br/servico/consultar-metadados-espaciais).
- © OpenStreetMap contributors — [atribuição e ODbL 1.0](https://www.openstreetmap.org/copyright). Manter dados OSM separados e observar condições de redistribuição. Verificar também as condições de PCJ, SGB, IBGE, Prefeitura, INEP e CNES; registrar versões, datas, hashes e URLs das fontes. Não publicar bases brutas de endereços ou dados pessoais.

**Status:** agente disponível para integração acadêmica; homologação entre agentes e aceite das adaptações pendentes.
