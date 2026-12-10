# Xô El Niño — README do Agente de Locais Seguros (#8)

Projeto Xô El Niño | Equipe Orthos | Residência em IA | Issue #8
Data de referência: 07/12/2026. Proposta de integração baseada no trabalho já realizado no Impacto Territorial, aberta à revisão da equipe. Implementação de referência: `3ce266f` na branch `feature/issue-8-locais-seguros-v1`. API 0.3.0.

**Protótipo acadêmico, exclusivamente em simulação. Não utilizar para decidir uma evacuação real.** Os equipamentos são candidatos geográficos, não abrigos oficiais. O cálculo termina em nós de aproximação; entradas e conectores não foram confirmados. As regras de prioridade não são triagem médica. Não há alerta, reserva de vagas ou despacho de equipes.


## Comece aqui — proposta de reaproveitamento

Este agente não pretende substituir o Impacto Territorial nem duplicar seu Atlas. A proposta é aproveitar o mesmo cenário, IDs de áreas, coordenadas e contrato de previsão. Os dados geográficos reais já processados permitem ao #8 demonstrar a seleção de destinos e caminhos; as informações operacionais e os critérios de decisão são experimentais. A integração com #6 foi homologada; a integração dos demais agentes é uma proposta, ainda a validar com a equipe.

- [Documentação consolidada do #8](../AGENTE_LOCAIS_SEGUROS_CONSOLIDADO.md)
- [OpenAPI 0.3.0](../safe_places_openapi_0_3_0.json)
- [Documentação consolidada do #6](../AGENTE_IMPACTO_TERRITORIAL_CONSOLIDADO.md)
- [Vídeo de apresentação — primeira versão narrada, Google Drive](https://drive.google.com/file/d/1C-REZJeflAS-xxEO1JmNTFqoqKJSho1_/view?usp=drivesdk)
- [Imagem de referência para o frontend](frontend_locais_seguros.png)

![Proposta de interface: mapa e alternativas acadêmicas](frontend_locais_seguros.png)

A imagem usa geometrias do Atlas, catálogo e caminhos do evento de referência. Não contém mapa viário completo nem é tela funcional; a malha de fundo é apenas visual. Nomes dos destinos foram omitidos no mockup para evitar interpretar as alternativas como indicações reais. Valores de distância, tempo e vagas são do ensaio fictício. O vídeo tem voz sintetizada em português, tratada com equalização, compressão e normalização; não é gravação ao vivo. 


## 1. Visão geral e arquitetura

A previsão demonstrativa é processada pelo Impacto Territorial (Issue #6), que retorna os IDs de áreas selecionadas do Atlas. O Agente de Locais Seguros recebe esse relatório, a origem opcional e o perfil familiar. O catálogo, grafo e hipóteses de acesso são bases locais verificadas por hashes. O motor elimina arestas associadas às restrições, busca caminhos direcionados com Dijkstra, filtra destinos pela operação simulada e classifica alternativas. Uma camada SQLite mantém pedidos de ajuda, histórico e atualizações da operação simulada. O serviço retorna orientações gerais personalizadas. O QGIS permite auditar e demonstrar as bases; não é dependência da API.

Fluxo: previsão → Impacto Territorial → contexto territorial → restrições no grafo → filtros operacionais → classificação → principal/reserva ou ausência de alternativa. A oferta de auxílio é separada: apenas uma ação explícita cria solicitação. O Orquestrador e o frontend são consumidores externos; a homologação direta entre os dois agentes não implica homologação do sistema inteiro.

## 2. Fontes e preparação geoespacial

| Fonte | Uso | Limitação |
|---|---|---|
| Atlas Territorial, Issue #6 | 171 áreas suscetíveis no cenário Serafim/Proença | Suscetibilidade estática, não extensão hidráulica prevista |
| SGB, Campinas 2015, MDT 5 m EPSG:31983 | Elevação amostrada dos equipamentos | Referência vertical compatível com a cota da água não confirmada |
| OpenStreetMap, extrato Geofabrik Sudeste 05/12/2026 | Equipamentos e vias reais | Dados colaborativos, sem garantia de acesso ou atualização operacional |
| Fixture operacional | Disponibilidade, capacidade, ocupação, acessibilidade e animais | Valores fictícios, não observados |

Atribuição: © OpenStreetMap contributors — https://www.openstreetmap.org/copyright (ODbL). Fonte regional: https://download.geofabrik.de/south-america/brazil/sudeste/ . PBF original `sudeste-261205.osm.pbf`, 865.169.587 bytes, MD5 `02339fe9a42457101652886c197fb30b`. Consultas Overpass foram inicialmente utilizadas, com tratamento de erros transitórios e respostas incompletas; devido a falhas dos servidores, adotou-se processamento local. O coletor de equipamentos usa PyOsmium com `flex_mem`; houve uma falha de memória antes da execução bem-sucedida. A leitura regional não deve ser confundida com o recorte sequencial otimizado da rede.

### 2.1. Inventário de candidatos

271 equipamentos extraídos, 166 dentro do entorno de 2 km do Atlas, 162 fora dos polígonos, 20 selecionados com diversificação por quadrícula de 1 km. Categorias: 13 escolas, 5 centros esportivos, 1 estádio, 1 college. Elevações 589,419–700,994 m; distância geométrica ao Atlas 5,76–310,87 m. Quatro pontos a menos de 50 m. Coordenadas de centroides ou nós OSM não comprovam entradas nem extensão das instalações. O catálogo mantém disponibilidade, capacidade, ocupação, acessibilidade e pets reais desconhecidos (null). Os atributos fictícios ficam em arquivo separado. Não há registro voluntário real de população vulnerável.

### 2.2. Recorte viário e otimização

Retângulo inicial que engloba o Atlas com entorno de 3 km, limites W/S/E/N aproximados -47,137025 / -22,946519 / -46,977896 / -22,728140. Leitura sequencial em três passagens sem índice regional de coordenadas: selecionar nós locais, vias highway com ao menos um nó interno e suas referências, gravar nós/vias completas. Auditoria posterior confirma referências. Vias que cruzem o retângulo sem nós internos podem ficar de fora. Relações OSM não extraídas, inclusive restrições de conversão; roteamento veicular desabilitado.

PBF local `campinas_piloto.osm.pbf`: 1.844.228 bytes, redução de 99,79% de armazenamento (não medição de RAM); SHA-256 `1925e8b04a302491e5976b657b49d7aca9b3a03f5dabd2fd7951e018aec44962`. 26.482 vias, 139.711 nós referenciados (3.734 fora do retângulo), zero referências ausentes, duplicidades ou relações gravadas.

### 2.3. Construção e auditoria do grafo

Segmentação entre nós consecutivos; coordenadas WGS84, comprimentos em EPSG:31983; NetworkX MultiDiGraph com pesos `length_m`. Não conecta cruzamentos geométricos sem nó compartilhado. Política pedestre inicial considera categoria highway, acesso, foot, sentidos específicos, barreiras e informações de calçada. A ausência de restrição registrada não confirma trânsito. Pontes, túneis, superfícies e demais atributos são informativos, sem verificação em campo. STRtree e Shapely associam cada segmento aos IDs de polígonos suscetíveis.

| Indicador | Resultado |
|---|---:|
| Segmentos físicos | 155.473 |
| Candidatos pedestres / excluídos | 123.940 / 31.533 |
| Nós / arestas direcionadas do grafo | 111.616 / 247.880 |
| Componentes conexas fracas | 577 |
| Maior componente fraca | 100.947 (90,44%) |
| Segmentos intersectando Atlas | 3.948 |
| Segmentos pedestres intersectando Atlas | 3.185 |
| Associações segmento–área | 4.549 |
| Áreas com interseções | 114 de 171 |

Exclusões: acesso geral 17.262, categoria 11.654, barreiras/acesso de nós 1.870, foot 498, áreas não lineares 204, ausência registrada de calçada em via principal sem permissão explícita 45. O GraphML foi gravado e relido; auditoria dos GeoJSON e CSV verificou identidade, coordenadas, comprimentos, direção e associações. Componentes fracas não garantem alcance dirigido.

### 2.4. Hipóteses de acesso

Até três nós de aproximação por equipamento, máximo 100 m, com aresta de entrada no grafo filtrado e conector sem interseção com o Atlas completo. Não se inserem esses conectores no grafo. 57 opções para 19 dos 20 candidatos; 17 associados à maior componente filtrada, dois somente a componentes menores. Um sem opção (nó mais próximo 123,40 m). Exclusão estática de todo o Atlas: 108.826 nós não isolados, 241.510 arestas, 591 componentes fracas, maior com 97.496 nós. As distâncias dos conectores foram verificadas independentemente; não são acessos confirmados.

## 3. Contrato de integração e processamento

Receber o relatório original do POST `/territorial/v2/analyze` da Issue #6. Cenário `serafim_proenca`, estação simulada `WOKWI-RIO-01`; validar IDs únicos, fuso de issued_at, hash do Atlas e campos de segurança. Ambiente exclusivamente `simulation`, `selection_type=demo_threshold_not_flood_extent`, `absolute_water_elevation_m=null`, `physical_water_arrival_time_minutes=null`, `is_hydraulic_flood_extent=false`, `external_public_alert_permitted=false`. Não converter nível relativo do sensor em altitude absoluta. O Atlas usa SHA-256 canônico `0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4`; checkout CRLF conhecido é aceito sem alterar o arquivo.

Perfil: `party_size` 1–100 (default 1), `mobility` walking/reduced/wheelchair/assisted/unknown, `needs_accessible_destination` booleano ou null, `pets_count` 0–20 ou null. Origem `{longitude, latitude}` ou null. Origem no entorno piloto de 2 km.

### 3.1. Motor de recomendação

`event_selected`: restringe somente IDs do relatório; `all_atlas`: restringe os 171 polígonos. Margem horizontal do destino 50 m por padrão, configurável 0–500 m; não é margem vertical ou oficial. Origem fora das restrições e associação a nó de saída até 30 m, sem cruzar restrição. Origem e destino não ganham conectores transitáveis artificiais. Somente perfil walking completo é suportado; demais perfis não recebem caminhos. Dijkstra dirigido com comprimento em metros, conferência geométrica do caminho retornado. Filtrar disponibilidade, vagas para todo o grupo, acessibilidade fictícia do destino e pets. Pontuação relativa entre elegíveis: 50% menor distância de rede (normalizada pelo maior comprimento elegível), 30% vagas simuladas (normalizadas pelo maior número elegível), 20% menor aproximação (100 m). Desempate por distância e ID. Não é índice de segurança; principal pode não ser o mais curto. Reserva é outro destino, não garantia de rota independente. ETA = comprimento / (4000/60) minutos, sem conexões iniciais/finais, inclinação, obstáculos, espera ou propagação da água. Sem limite temporal hidráulico validado.

Estados: `demonstrative_paths_only`, `route_profile_not_supported`, `origin_required`, `profile_incomplete`, `origin_inside_restriction`, `no_origin_approach`, `no_demonstrative_alternative`. `principal` e `alternative` podem ser null. Renderizar `network_geometry` apenas como caminho experimental; `network_node_ids` e `network_edge_ids` sustentam auditoria. Não ligar pontos ao caminho como trajeto confirmado.

### 3.2. Fila, operação e orientações

SQLite fora do repositório, token local >=32 caracteres. Prioridade autodeclarada low=10, medium=30, high=60, +25 por reduced/wheelchair/assisted, +10 por destino acessível. Ordenação decrescente, UTC crescente, ID como desempate. UUID de cliente para idempotência; mesma chave/conteúdo semântico retorna mesmo protocolo, divergência 409. `pending → in_progress → completed`, cancelamento a partir de pending/in_progress; terminais não reabrem. Versão inicial 1, `expected_version` para controle concorrente; histórico de criação e transições. Sem nomes, telefones, endereços, coordenadas ou relatório integral na tabela. Não inserir dados pessoais reais.

Overrides simulados de available/capacity/occupancy; versão inicial 0, ocupação <= capacidade; compatibilidade com hash canônico da fixture, atualização auditada. Acessibilidade e pets permanecem na fixture. `/recommend` consulta estado efetivo a cada requisição, sem modificar catálogo ou grafo. Hash efetivo inclui versões; restaurar valores não restaura o hash anterior. Sem reserva automática. Banco configurado mas indisponível bloqueia recomendação e atualizações; sem configuração, recomendação usa fixture estática e fila indisponível.

Orientações gerais por perfil: documentos, medicamentos habituais, água/higiene, telefone/carregador, dispositivos de apoio e itens dos animais quando aplicável. Prevalecem orientações oficiais; não atrasar busca de proteção para recolher objetos. Oferta de solicitação simulada, nunca automática.

## 4. API 0.3.0 — todos os 14 endpoints

Base local `http://127.0.0.1:8008`; Swagger `/docs`, OpenAPI `/openapi.json` (infraestrutura, não contados nos 14).
| Método | Rota | Função | Token |
|---|---|---|---|
| GET | `/health` | Estado do catálogo e Atlas | Não |
| GET | `/safe-places/summary` | Cenário, contagens e limitações | Não |
| GET | `/safe-places/shelters` | GeoJSON estático | Não |
| GET | `/safe-places/shelters/{candidate_id}` | Equipamento por ID | Não |
| POST | `/safe-places/context` | Contexto e distâncias, sem recomendação | Não |
| GET | `/safe-places/routing-status` | Carrega e verifica bases de roteamento | Não |
| POST | `/safe-places/recommend` | Caminhos e classificação demonstrativos | Não |
| POST | `/safe-places/help-requests` | Cria protocolo idempotente, HTTP 201 | Sim |
| GET | `/safe-places/help-requests` | Fila com filtros e paginação | Sim |
| GET | `/safe-places/help-requests/{request_id}` | Protocolo e histórico | Sim |
| PATCH | `/safe-places/help-requests/{request_id}` | Transição de situação | Sim |
| GET | `/safe-places/operational-status` | Estado simulado efetivo | Sim |
| PATCH | `/safe-places/shelters/{candidate_id}/status` | Atualiza operação simulada | Sim |
| POST | `/safe-places/guidance` | Orientações e lista de itens | Sim |

`X-Simulation-Token` exigido nas sete últimas operações; não colocar token em frontend público. Todos os corpos novos exigem `environment:"simulation"`. POST help: `client_request_id` UUID, `territorial_report`, `profile`, `urgency`, `reason` (mobility_support/no_demonstrative_path/transport_support/other_simulated_need). GET fila: event_id/status opcionais, limit 1–200 default100, offset >=0. PATCH pedido: expected_version >=1, status in_progress/completed/cancelled. PATCH operação: expected_version >=0, available bool, capacity/occupancy inteiros 0–100000. POST guidance: profile e recommendation_status. Erros: 401 token inválido/ausente, 404 ID não encontrado, 409 conflito de versão/idempotência, 422 validação ou evento incompatível, 503 base/configuração indisponível. O OpenAPI exportado complementa este contrato; respostas dinâmicas nem sempre têm schema detalhado.

## 5. Integração frontend e Orquestrador

1. Obter relatório territorial do serviço #6 (porta 8006), sem alterar IDs/flags.
2. Consultar `/routing-status` para inicializar o grafo em cache. Distinguir `demonstration_routing_available=true` de `routing_ready=false`.
3. Enviar contexto/perfil/origem para `/recommend`; `/context` retorna `context_only_use_recommend`, não calcula caminhos.
4. Exibir estados de ausência de alternativa; distinguir dados desconhecidos (null) de false e zero.
5. No mapa, camadas do Atlas e restrições, inventário, candidatos e caminhos experimentais até nós de aproximação. Não desenhar conectores como rotas. Mostrar tempo teórico e vagas simuladas, nunca abrigos seguros confirmados. Atribuição OSM.
6. Oferecer orientações; criar pedido apenas após confirmação explícita, mantendo UUID de cliente em retry. Exibir protocolo e status, não prometer resgate.
7. Operações de fila/atualização por backend autorizado, com `expected_version`; no conflito recarregar estado. Nunca expor token ou SQLite. Separar dados fictícios dos reais. API de laboratório localhost, um worker, sem exposição pública.


## 5.1. Responsabilidades e sequência sugerida

```mermaid
flowchart TD
  M["Monitoramento: nível relativo e qualidade do sensor"] --> P["Previsão: série temporal e probabilidade"]
  P --> O["Orquestrador / adaptador de contrato"]
  O -->|ForecastRequest validado| T["#6 Impacto Territorial — 8006"]
  T -->|relatório territorial completo| O
  F["Frontend: origem fictícia e perfil"] --> O
  O -->|relatório + origem + perfil| S["#8 Locais Seguros — 8008"]
  S -->|contexto, caminhos, estados, orientações| O
  O -->|resposta de mesma origem| F
  F -->|confirmação explícita de pedido de ajuda| O
  O -->|token apenas no servidor| H["#8 Fila SQLite simulada"]
```

O fluxo lógico Monitoramento → Previsão → Impacto Territorial → Locais Seguros não exige que um agente faça chamadas diretas ao próximo; o Orquestrador pode coordenar todas elas. As URLs, responsabilidades e forma de transporte deverão ser acordadas com os responsáveis. O monitoramento e a previsão utilizam seus próprios contratos. O adaptador deverá validar unidades, referência do nível, estação, horários e ambiente; não transferir automaticamente cotas de outro rio, nem tratar níveis relativos do sensor como altitude do MDT. As probabilidades são informativas no cenário territorial demonstrativo, não um gatilho hidráulico calibrado.

| Componente | Entrega para integração | Consumo |
|---|---|---|
| Monitoramento | Nível, tendência, diagnóstico, tempo e identificação da estação | Agente de Previsão |
| Previsão | Série temporal de níveis relativos e, quando disponível, probabilidade; contrato compatível com #6 | Orquestrador/#6 |
| #6 Impacto Territorial | `POST /territorial/v2/analyze`: relatório original, IDs das áreas e contexto agregado | Orquestrador/#8 |
| #8 Locais Seguros | `POST /safe-places/recommend`: alternativas, justificativas e geometria do caminho; endpoints de auxílio | Orquestrador |
| Orquestrador | Adaptadores, chamadas HTTP, tratamento de falhas, autorização e controle do evento | Frontend e agentes |
| Frontend | Perfil, origem fictícia, mapa, informações, pedido de auxílio explícito | Backend intermediário |

### 5.2. Exemplo de chamada ponta a ponta (PowerShell)

Execute o #6 na porta 8006 e o #8 na porta 8008. O exemplo usa a requisição homologada contida no pacote runtime, sem inventar um novo local de origem. Configure `$Repo` como o clone da Issue #6, `$Pacote` como a pasta extraída do pacote de execução e `$Python` como o executável da venv.

```powershell
$Destino = Join-Path $env:TEMP "xo-el-nino-demo"
New-Item -ItemType Directory -Path $Destino -Force | Out-Null
$Relatorio = Join-Path $Destino "territorial.json"
$Requisicao = Join-Path $Destino "recommend.json"
$Resposta = Join-Path $Destino "response.json"

& curl.exe --fail --silent --show-error `
    -H "Content-Type: application/json" `
    --data-binary "@$Repo/forecast_demo.json" `
    --output $Relatorio `
    "http://127.0.0.1:8006/territorial/v2/analyze"
if ($LASTEXITCODE -ne 0) { throw "Falha no agente #6" }

# Preserve o relatório completo e a codificação UTF-8.
@'
import json, sys
from pathlib import Path
report, sample, dest = map(Path, sys.argv[1:])
req = json.loads(sample.read_text(encoding="utf-8-sig"))
req["territorial_report"] = json.loads(report.read_text(encoding="utf-8-sig"))
dest.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
'@ | & $Python - $Relatorio "$Pacote/runtime/demo/requisicao_evento.json" $Requisicao
if ($LASTEXITCODE -ne 0) { throw "Falha na montagem da requisicao" }

& curl.exe --fail --silent --show-error `
    -H "Content-Type: application/json" `
    --data-binary "@$Requisicao" `
    --output $Resposta `
    "http://127.0.0.1:8008/safe-places/recommend"
if ($LASTEXITCODE -ne 0) { throw "Falha no agente #8" }

Get-Content -LiteralPath $Resposta -Raw -Encoding UTF8 |
    ConvertFrom-Json | Select-Object event_id,recommendation_status,principal,alternative
```

A primeira consulta pode demandar RAM e tempo para carregar o GraphML. Usar um único worker. `localhost` pertence ao computador que executa o serviço, não é URL compartilhada entre colegas. Se os agentes estiverem em hosts distintos, acordar rede interna e proxy autorizado, nunca expor o protótipo publicamente.

### 5.3. Mapeamento da interface

| Tela | Origem dos dados | Regras de exibição |
|---|---|---|
| Mapa territorial | #6 `GET /territorial/atlas/areas` + IDs selecionados no relatório | Associar `properties.id_area`; distinguir suscetibilidade estática e seleção demonstrativa |
| Catálogo | #8 `GET /safe-places/shelters` | Pontos candidatos, não abrigos confirmados |
| Alternativas | #8 `POST /safe-places/recommend` | `principal` / `alternative`, `network_geometry`, distâncias, tempo teórico e justificativas; podem ser nulos |
| Orientações | #8 `POST /safe-places/guidance` | Perfil e estado da recomendação; token no servidor |
| Solicitação de auxílio | #8 `POST /safe-places/help-requests` | Somente por confirmação explícita; UUID persistido no retry |
| Fila e protocolo | #8 `GET/PATCH /safe-places/help-requests...` | Área autorizada, histórico e versão; sem prometer resgate |
| Operação simulada | #8 `GET /safe-places/operational-status` e `PATCH /safe-places/shelters/{candidate_id}/status` | Reclassificar após mudança; não confundir com dado real nem reservar vaga |

O frontend não precisa carregar o GraphML, arquivos PBF, MDT, SQLite ou token. Preferir chamadas por backend de mesma origem. Nunca transformar ausência de alternativa em caminho por linha reta. `network_geometry` contém somente o caminho de rede; os conectores não são trechos transitáveis validados. Manter aviso de simulação visível, atribuição OSM e estados de erro/carregamento. 

### 5.4. Explicação simples dos termos de rede

Uma **via OSM** pode conter vários pontos consecutivos. Cada par de pontos forma um **segmento físico**. No grafo, um **nó** é um ponto de conexão e uma **aresta** é uma ligação dirigida entre dois nós. Um trecho de mão dupla permitido pode originar duas arestas, uma para cada sentido. A quantidade de arestas não corresponde à quantidade de ruas. O **peso** de cada aresta é o comprimento em metros, utilizado pelo algoritmo Dijkstra para encontrar o caminho de menor soma de pesos sob as restrições. A **componente conexa fraca** identifica conjuntos conectados ignorando o sentido; não garante que toda origem consiga chegar a qualquer destino. O **nó de aproximação** é o ponto da rede escolhido como possível chegada; não é uma entrada confirmada. 


## 6. Execução e reprodutibilidade

Worktree Issue #8 baseada na Issue #6, branch `feature/issue-8-locais-seguros-v1`. Python Windows 3.14.3; `requirements-safe-places.txt`, `requirements-safe-places-collection.txt` (Osmium 4.3.2), `requirements-safe-places-graph.txt` (NetworkX 3.6.1). Shapely >=2.1 para transformação com interleaved=False. FastAPI/Uvicorn e SQLite. Testes: `python -m pytest -v` com lista de `tests/test_safe_places*.py` expandida pelo PowerShell. APIs #6 porta 8006 e #8 8008. Configuração #8 antes de importar módulo: SAFE_PLACES_CATALOG, SAFE_PLACES_OPERATIONAL_SIMULATION, SAFE_PLACES_GRAPH_DIR, SAFE_PLACES_ACCESS_DIR, SAFE_PLACES_HELP_DB (absoluto, fora do repo), SAFE_PLACES_SIMULATION_TOKEN (>=32). O grafo fica em cache (um worker), reiniciar quando mudar arquivos de base. Não versionar PBF regional, MDT, banco, tokens ou ambiente virtual. Pacote de execução local separado contém bases originais verificadas, sem precisar reconstruir grafo; não substitui arquivos completos para auditoria/reprocessamento. Para testes da fila, banco novo e descartável. A primeira carga pode exigir memória considerável. Use os scripts existentes `test_recommendation_local.py` e `test_helpdesk_local.py`, conforme documentos por etapa.

## 7. Resultados de homologação

92 testes aprovados no Windows (13,49 s; um aviso de depreciação Starlette/httpx), após 79 da recomendação, 65 conexões, 57 grafo, 41 recorte e 35 inventário. 14 operações no Swagger 0.3.0. Commit 3ce266f sincronizado conforme log; comparação remota mostra sete commits exclusivos da Issue #8, 35 arquivos, zero commits faltantes da base Issue #6.

| Ensaio | Resultado |
|---|---|
| Evento EVT-DEMO-006, 112 áreas, família fictícia 3 integrantes e 1 pet | 6 elegíveis, caminhos demonstrativos |
| Atlas completo 171 áreas | 6 elegíveis; troca de principal/reserva; comprimento de um caminho 5,60 → 17,02 km |
| Mobilidade reduzida | route_profile_not_supported |
| Origem ausente | origin_required |
| Auditoria de 1.073 arestas distintas dos quatro caminhos | Correspondência no grafo; nenhuma interseção com restrições dos respectivos cenários |
| Fila | Dois protocolos, prioridades 95 e 10, maior prioridade primeiro |
| Idempotência e transições | Confirmadas no resumo e testes; histórico pending → in_progress → completed, versão 3 |
| Orientações | Perfil e animal considerados, oferta de ajuda sem criação automática |
| Disponibilidade simulada alterada | 6 → 5 elegíveis; destino anterior excluído com simulated_unavailable |
| Restauração | Valores originais restaurados, versão operacional 2; hash efetivo mudou por incluir versão |
| Segurança | Sem alerta, despacho ou reserva reais |

Os nomes reais dos candidatos são apenas referências geográficas em cenários fictícios. A pontuação anterior produziu principal com tempo teórico ~84 min frente a alternativa ~21 min; discutir pesos e limite de tempo com mentores, não alterar silenciosamente os resultados.

## 8. Matriz de aceite da Issue #8

| Critério original | Atendimento no MVP | Pendência / adaptação |
|---|---|---|
| Receber e processar áreas afetadas e cotas previstas | Parcial: relatório e IDs integrados | Cota absoluta não disponível |
| Identificar locais seguros considerando altitude e margem em relação à cota | Adaptado: MDT informativo + margem horizontal | Referência vertical, nível hidráulico e margem calibrada |
| Verificar disponibilidade, capacidade e ocupação | Simulado: fixture e SQLite | Fonte operacional oficial |
| Selecionar local principal e alternativo | Homologado na simulação | Destinos oficialmente aprovados |
| Calcular rotas evitando trechos alagáveis/perigosos | Homologado no grafo experimental | Acesso real, interdições e hidrodinâmica |
| Apresentar tempo estimado | Teórico, 4 km/h | Tempos reais, inclinação e chegada da água |
| Adaptar às necessidades de acessibilidade e perfil | Parcial: perfil e filtros; bloqueio de perfis não suportados | Roteamento acessível validado |
| Considerar animais | Simulado | Aceitação e estrutura reais |
| Instruções de acessibilidade e lista de itens | Orientações gerais personalizadas | Validação institucional |
| Encaminhar ajuda à fila priorizada | Fila local simulada homologada | Sem despacho real; regras não oficiais |
| Documentar funcionalidades, critérios, decisões e resultados | Consolidação presente | Publicação, revisão da equipe e aceite |

Issue permanece aberta. Solicitar aceite acadêmico explícito das adaptações e alinhar integração. Não afirmar atendimento operacional integral.

## 9. Glossário técnico

**Atlas**: conjunto de camadas geográficas de suscetibilidade e contexto. **Suscetibilidade**: propensão espacial a inundação, não extensão prevista de um evento. **UTB**: Unidade Territorial Básica, recorte de planejamento municipal usado no Impacto Territorial; não equivale necessariamente a bairro oficial. **CNEFE**: Cadastro Nacional de Endereços para Fins Estatísticos (IBGE). **CNES**: Cadastro Nacional de Estabelecimentos de Saúde. **INEP**: Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira. **MDT**: modelo digital de terreno; representa elevações amostradas. **Cota**: elevação relativa a referência vertical definida; nível de sensor não é automaticamente altitude absoluta. **SRC/EPSG**: sistema de referência de coordenadas e seu identificador; EPSG:4326 para coordenadas geográficas, 31983 para medidas locais projetadas. **OSM/PBF**: OpenStreetMap e formato binário compactado de dados. **Overpass**: serviço de consulta OSM. **GeoJSON**: formato JSON de feições geográficas. **GraphML**: formato de representação de grafos; gzip compacta arquivo. **Nó/aresta**: ponto de conexão e ligação dirigida; múltiplas arestas podem unir os mesmos nós. **Componente conexa fraca**: conjunto conectado ignorando direção. **Dijkstra**: algoritmo de menor custo para pesos não negativos. **STRtree**: índice espacial de geometrias. **Conector hipotético**: linha geométrica entre candidato e nó, não trajeto verificado. **Fixture**: dados fixos fictícios de teste. **Override**: alteração persistida sobre dados simulados. **SQLite**: banco local em arquivo. **UUID**: identificador universal. **Idempotência**: repetição sem duplicar efeito. **Hash SHA-256/MD5**: resumo de bytes para conferência de integridade, não validação de verdade dos dados. **LF/CRLF**: diferentes representações de quebra de linha. **API/OpenAPI/Swagger**: interface de serviço, especificação de contrato e interface interativa. **ETA**: estimativa de tempo de deslocamento, aqui teórica. **Worktree**: diretório de trabalho separado para uma branch. **MVP**: produto mínimo viável, aqui acadêmico.

## 10. Referências e estratégia de publicação

- Issue #8: https://github.com/jhenyferssouza/Agente-Orthus/issues/8
- Issue #6: https://github.com/jhenyferssouza/Agente-Orthus/issues/6
- Impacto Territorial consolidado: [documentação](../AGENTE_IMPACTO_TERRITORIAL_CONSOLIDADO.md).
- [Inventário e preparação](../AGENTE_LOCAIS_SEGUROS.md); [recorte](ETAPA_03_1_RECORTE_VIARIO.md); [grafo](ETAPAS_03_2_A_03_4_GRAFO_VIARIO.md); [acessos](ETAPAS_03_5_E_03_6_CONEXOES_GRAFO.md); [recomendação](ETAPA_04_RECOMENDACAO.md); [auxílio](ETAPA_05_AUXILIO.md).
- Código: `agents/safe_places/`, `scripts/safe_places/`, `tests/test_safe_places*.py`.
- Integração proposta: primeiro PR da Issue #6 para main, resolver conflitos com equipe, homologar; depois Issue #8 sobre a base integrada e executar regressão das duas APIs. Enquanto não integrado, PR de revisão da Issue #8 pode usar branch #6 como base para isolar seu diff. Não reescrever histórico ou efetuar merge unilateral. Reavaliar divergência da main imediatamente antes de integrar.

## 11. Pacote de execução para os colegas

Solicite à equipe o pacote consolidado corrigido `xo_el_nino_issue8_entrega_consolidada_v1_1.zip`. Ele contém o catálogo, grafo, conexões e requisição homologada, com manifesto SHA-256. Não é necessário reproduzir a coleta regional. A versão V1.1 do inicializador corrige a descoberta da pasta runtime; informar `-Runtime` explicitamente evita depender da descoberta automática. No clone da branch #8, criar a venv e instalar as dependências indicadas na seção 6, caso ainda não existam.

```powershell
$Runtime = Join-Path $Pacote "runtime"
$Banco = Join-Path $env:TEMP ("issue8-demo-" + [guid]::NewGuid() + ".sqlite3")
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Pacote\Iniciar-API-Issue8-Consolidado.ps1" -Worktree $Worktree -Runtime $Runtime -Database $Banco -CheckOnly
# Somente se a verificacao for aprovada:
$env:SAFE_PLACES_SIMULATION_TOKEN = & $Python -c "import secrets; print(secrets.token_urlsafe(32))"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Pacote\Iniciar-API-Issue8-Consolidado.ps1" -Worktree $Worktree -Runtime $Runtime -Database $Banco
```

A homologação do inicializador corrigido ainda deve ser registrada no Windows. O código e os dados processados já foram homologados no escopo acadêmico; não há autorização operacional. Consultar o [vídeo de apresentação](https://drive.google.com/file/d/1C-REZJeflAS-xxEO1JmNTFqoqKJSho1_/view?usp=drivesdk) e a [imagem do frontend](frontend_locais_seguros.png). 
