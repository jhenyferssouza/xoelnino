# Xô El Niño — Agente de Locais Seguros (#8)

## Entrega inicial — etapas 01 e 02

Protótipo acadêmico dependente do Atlas Territorial da Issue #6. Não é um serviço de evacuação, nem indica abrigos ou rotas reais seguras. O catálogo é uma seleção de **locais candidatos a investigação**, não uma lista de abrigos aprovados.

### Integração

- Base de desenvolvimento: `feature/issue-6-impacto-territorial-v1`.
- Branch: `feature/issue-8-locais-seguros-v1`.
- Serviço separado: `agents.safe_places.api:app`, porta proposta 8008.
- A API #6 permanece intacta na porta 8006. O orquestrador encaminha o JSON completo retornado por `POST /territorial/v2/analyze` em `territorial_report`.
- O SHA-256 do Atlas e os 171 IDs são validados. O agente aceita apenas cenário `serafim_proenca`, estação simulada `WOKWI-RIO-01`, `environment=simulation` e relatório não hidráulico. A cota absoluta e o tempo físico são nulos. IDs de áreas devem ser únicos e existentes.
- `origin` é opcional, com `longitude` e `latitude` em WGS84; limitada a 2 km da união das áreas do Atlas no piloto. `profile` é opcional: `party_size`, `mobility` (unknown/walking/reduced/wheelchair/assisted), `needs_accessible_destination`, `pets_count`. Não enviar nomes, endereços pessoais, contatos ou dados clínicos.
- O contexto é somente uma validação de integração e associação espacial; não autentica a origem do relatório. Usar rede local/proxy autorizado, nunca expor publicamente.

| Método e rota | Resultado |
|---|---|
| GET /health | Estado do Atlas, catálogo e roteamento (degraded antes da coleta) |
| GET /safe-places/summary | Cenário, hash, contagens e limitações |
| GET /safe-places/shelters | GeoJSON de candidatos, não abrigos confirmados |
| GET /safe-places/shelters/{candidate_id} | Detalhe de candidato |
| POST /safe-places/context | Validação do relatório #6 e distâncias planas dos candidatos às áreas selecionadas; principal e alternativa nulos |

As rotas de recomendação, gestão de ocupação e fila de ajuda ainda não foram implementadas. Não utilizar a distância plana como distância por rota. O serviço não possui CORS, autenticação nem despacho operacional.

### Coleta e processamento

`python scripts/safe_places/collect_candidates.py --mdt <raster municipal> --output <nova pasta>`

O script consulta Overpass/OSM por equipamentos com nome (escolas, centros comunitários, instalações esportivas etc.), dentro da caixa envolvente da união do Atlas acrescida de 2 km. Filtra em EPSG:31983 pela distância real plana ao Atlas completo, exclui pontos sobre os polígonos estáticos, deduplica nome e coordenada arredondada e seleciona até 20 candidatos com diversidade espacial simples por quadrícula de 1 km. Não é um ranking de segurança, nem uma lista exaustiva de equipamentos. O município não é confirmado por limite municipal; o recorte pode ultrapassá-lo. O centro de um polígono OSM não representa sua entrada nem toda a edificação.

Consulta o raster municipal com Rasterio; preserva NoData e ausência de cobertura como null. A referência vertical permanece não confirmada. O MDT recortado pelas microbacias pode não cobrir os destinos; usar o `mdt5.tif` municipal original. Altitude informativa, sem inferir segurança. O resultado contém:

- `osm_query.txt`, `osm_candidates_raw.json` — entrada e rastreabilidade.
- `shelters.geojson` — candidatos reais, atributos operacionais desconhecidos (null), sem confirmação de abrigo.
- `shelters.qml` — estilo azul de candidatos para QGIS, não indicativo de segurança.
- `operational_simulation.json` — capacidade, ocupação, disponibilidade, acessibilidade e pets inteiramente sintéticos, separados do catálogo observado. Ainda não consumidos pelo motor.
- `relatorio_coleta_issue8.json` — contagens, hashes, metadados, limitações.

No coletor Overpass é possível repetir o processamento offline com `--raw-osm <arquivo>` e nova pasta, utilizando uma resposta Overpass válida com `osm3s.timestamp_osm_base`; conservar a consulta original. O JSON extraído de PBF tem outra estrutura e não deve ser passado a esse argumento. Se Overpass falhar, o script termina com erro, não cria catálogo válido. Não versionar os arquivos brutos ou o raster. Para o serviço local, copiar o GeoJSON validado para `agents/safe_places/data/generated/shelters.geojson` (ignorado pelo Git), ou definir `SAFE_PLACES_CATALOG` com caminho absoluto. A publicação posterior do catálogo processado exige revisão de qualidade e licenças. OSM: © OpenStreetMap contributors, ODbL 1.0 — https://www.openstreetmap.org/copyright.

### Homologação inicial

`python -m pytest -v tests/test_safe_places.py tests/test_safe_places_collection.py tests/test_safe_places_pbf.py` (na raiz com dependências de coleta instaladas).
`python -m uvicorn agents.safe_places.api:app --host 127.0.0.1 --port 8008`

Valide `/health`, `/safe-places/summary` e `/safe-places/context` com relatório real da API #6, não com catálogo fictício do POST antigo. Antes da coleta, health retorna degraded. Após a coleta válida, catalog_ready=true, routing_ready=false. Valide nomes, pontos, geometrias, altitudes e cobertura no QGIS; confirme se o ponto representa um equipamento real, sem inferir abrigo. Verifique as fontes municipais antes de qualquer aprovação.

### Critérios e próximos passos

Esta entrega implementa contrato, integração espacial inicial e inventário de candidatos. Ainda não cumpre os critérios de recomendação completa, margem de cota, capacidade operacional, roteamento, personalização, lista de itens ou fila. A etapa 03 construirá um grafo viário local a partir do PBF já validado, com acesso, direção, conectividade e geometria de arestas; será necessário primeiro reduzir o recorte e evitar um índice regional inteiro em RAM. O algoritmo de busca em grafo será implementado separadamente; a etapa 04 implementará filtros obrigatórios, rotas e classificação, sem recomendar quando as restrições não permitirem. Etapa 05: orientações e fila demonstrativa. Etapa 06: testes, documentação e integração.

Critérios adaptados para aceite: cota absoluta/calibração indisponíveis; restrições estáticas do Atlas, não mapa de inundação; locais candidatos não oficialmente confirmados; atributos operacionais simulados; acessibilidade e rotas não verificadas em campo; fila não conectada à Defesa Civil. Nenhum alerta público ou decisão operacional.

### Integridade do Atlas em checkouts Git LF/CRLF
O agente aceita exclusivamente os bytes homologados do Atlas ou sua conversão
CRLF conhecida, validando a representação LF em memória pelo SHA-256 canônico.
A validação não modifica o arquivo do Atlas, o índice ou a configuração Git.
O hash canônico original permanece no contrato com a Issue #6. Alterações
de conteúdo e outros hashes são rejeitados. Esta compatibilidade é do agente
#8; execute o agente #6 na worktree original homologada.

### Coleta local PBF — modalidade principal homologada

Após falhas HTTP 502 e respostas inválidas nas instâncias Overpass, foi adotada a
extração regional Geofabrik em formato OpenStreetMap PBF. O arquivo é conservado
localmente, fora do Git, para reproducibilidade e reaproveitamento no grafo viário.

| Item | Valor |
|---|---|
| Arquivo | sudeste-261205.osm.pbf |
| Tamanho | 865.169.587 bytes |
| Fonte | https://download.geofabrik.de/south-america/brazil/sudeste-261205.osm.pbf |
| Snapshot do cabeçalho | 2026-12-05T21:22:02Z |
| MD5 do fornecedor, verificado no Windows | 02339fe9a42457101652886c197fb30b |
| SHA-256 registrado | ca7a900bbf4d9a922f14891f96bf6ba8e0bbeb5078ce0396ab2881e3c71dba78 |
| MDT original | mdt5.tif, EPSG:31983, 5 × 5 m |
| SHA-256 do MDT registrado | 153c52373a4004501d5c91c85b9a4875cef256ca5aec76f958862f3cd2b57789 |
| Referência vertical confirmada | Não |

Dependências: `requirements-safe-places.txt` para execução/testes da API;
`requirements-safe-places-collection.txt` para coleta, incluindo `osmium==4.3.2`.
Ambiente homologado no Windows: Python 3.14.3, Osmium 4.3.2,
Shapely 2.2.0, PyProj 3.8.0, Rasterio 1.5.2. Instalar os requisitos de coleta com
`python -m pip install -r requirements-safe-places-collection.txt`.

A extração utiliza `scripts/safe_places/collect_candidates_pbf.py`: lê nós,
vias e relações multipoligonais montadas, filtra os equipamentos nomeados,
utiliza o centro da caixa envolvente das geometrias quando não há ponto e
aplica o mesmo filtro espacial do coletor Overpass. Relações não poligonais
e geometrias incompletas podem ser omitidas. Não equivale a cadastro oficial.

Exemplo de reprodução em Windows PowerShell, na raiz da worktree da Issue #8,
com o ambiente virtual instalado e as bases já obtidas:

```powershell
$Dados = "$env:USERPROFILE\Documents\dados-xo-el-nino"
$Pbf = "$Dados\originais\issue8\osm_pbf\sudeste-261205.osm.pbf"
$Mdt = "$Dados\originais\sgb\campinas_2015\mde_campinas_sp\01.MDS_Hipsometria\mdt5.tif"
$Python = ".\.venv\Scripts\python.exe"
$Output = "$Dados\processados\issue8\candidatos_$(Get-Date -Format yyyyMMdd-HHmmss-fff)"
& $Python scripts/safe_places/collect_candidates_pbf.py `
    --pbf $Pbf `
    --mdt $Mdt `
    --output $Output `
    --source-url "https://download.geofabrik.de/south-america/brazil/sudeste-261205.osm.pbf" `
    --expected-md5 "02339fe9a42457101652886c197fb30b" `
    --max-candidates 20
if ($LASTEXITCODE -ne 0) { throw "Falha na coleta PBF." }
```

A pasta de saída deve ser nova. O PBF e o MDT não são distribuídos neste
repositório. Os scripts PowerShell auxiliares de download e geração de
evidências ficam fora da worktree; o comando acima permite reproduzir a
coleta diretamente pelo Python.

Arquivos gerados pelo PBF: `pbf_source.json`, `osm_candidates_raw.json`,
`osm_query.txt` (registro dos critérios, não consulta executada),
`overpass_attempts.json` (estado not_used), `shelters.geojson`, `shelters.qml`,
`operational_simulation.json` e `relatorio_coleta_issue8.json`. Não confundir
o JSON extraído localmente com resposta bruta de uma API Overpass.

#### Limitação de memória conhecida

O código homologado usa `Handler().apply_file(..., locations=True,
idx="flex_mem")` para a leitura regional. Uma execução apresentou `MemoryError:
bad allocation`; uma nova execução foi concluída sem alteração desse
mecanismo. Não há medição que comprove a causa exata da diferença entre
as execuções. A coleta não está garantida em máquinas com pouca RAM.
Na etapa de grafo viário, preparar recorte menor preservando referências
de nós e conexões de vias, e validar o consumo de memória antes de carregar
a rede. Não repetir automaticamente a leitura regional após falha de alocação.

### Evidências de homologação — 06/12/2026

| Indicador | Resultado |
|---|---:|
| Registros extraídos no recorte | 271 |
| Fora do entorno de 2 km | 105 |
| Pontos dentro do Atlas estático | 4 |
| Elegíveis para o inventário (não para evacuação) | 162 |
| Selecionados para o piloto | 20 |
| Com elevação registrada | 20 |
| Testes automatizados no Windows | 35 aprovados, 1 aviso |
| Endpoints funcionais testados | 5 (HTTP 200) |
| Áreas recebidas da Issue #6 no cenário de teste | 112 |
| Candidatos recebidos no contexto integrado | 20 |
| Pontos candidatos intersectando áreas selecionadas | 0 |

As evidências incluem o ZIP `issue8-homologacao-pbf-20261206-163214-905.zip`,
as imagens da camada QGIS e do Swagger, os logs e
`resposta_locais_seguros.json`. O catálogo foi validado no escopo de
inventário geográfico, não de segurança, operação ou disponibilidade.
Hashes de evidência conferidos nos arquivos recebidos:

- `osm_candidates_raw.json`: `9e3577662af0eb08552425657105c524b21404f5f3edeb171f05a134b0cfcc3b`.
- `shelters.geojson`: `6b341e49a6c7f574e9f2d315d99bcace64b2d7ae2bca704693875f9ae2f1fae4`.

A seleção utiliza diversidade espacial e proximidade, não uma classificação
de segurança; quatro candidatos estão a menos de 50 m do Atlas completo.
Elevação e distância não garantem que a edificação ou seus acessos sejam
seguros. A capacidade, ocupação e condições dos equipamentos não foram
confirmadas. O arquivo operacional separado é exclusivamente fictício.

#### Teste integrado de contexto

Evento `EVT-DEMO-006`, estação `WOKWI-RIO-01`, cenário `serafim_proenca`.
O relatório territorial de `POST /territorial/v2/analyze` é recebido por
`POST /safe-places/context`. O contexto testado preserva os 112 IDs de áreas,
o grupo de três pessoas, mobilidade reduzida, necessidade de acessibilidade
e um animal; `origin=null`. Os 20 candidatos recebem distâncias planas
recalculadas às áreas selecionadas, `eligibility=not_assessed`.
`recommendation_status=routing_not_implemented`, `principal=null`,
`alternative=null`, e todos os indicadores de aprovação operacional
permanecem falsos.

Para utilizar o catálogo homologado na máquina de desenvolvimento, manter
a variável `SAFE_PLACES_CATALOG` com o caminho absoluto para o `shelters.geojson`
processado. O catálogo não é versionado nesta publicação inicial. Sem ele,
`/health` fica degradado e a API não disponibiliza o inventário. Para que
outros integrantes obtenham os mesmos resultados, disponibilizar o catálogo
e metadados por meio acordado com a equipe, após revisão de licença e
qualidade, ou reproduzir o processamento. A branch #8 depende da branch
#6 até sua integração à main; manter a ordem de revisão dos Pull Requests.


## Documentacao consolidada

- [Guia completo do Agente de Locais Seguros](AGENTE_LOCAIS_SEGUROS_CONSOLIDADO.md)
- [Especificacao OpenAPI 0.3.0](safe_places_openapi_0_3_0.json)
