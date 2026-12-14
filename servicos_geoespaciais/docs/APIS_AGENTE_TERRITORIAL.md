# Xô El Niño — APIs do Agente Territorial
**Equipe Orthos | Residência em IA | Entrega de 11/12/2026**  
Revisão: 09/12/2026. Status: contratos existentes homologados anteriormente; migração para xoelnino pendente.

## 1. Objetivo, escopo e arquitetura
API (interface de programação de aplicações) é o contrato pelo qual sistemas trocam dados. Um endpoint é uma operação, identificada por método HTTP e rota. O novo Agente Territorial unifica duas responsabilidades; por segurança e compatibilidade, conserva inicialmente dois serviços internos. O catálogo abaixo descreve as 25 operações existentes (11 no motor de impacto, 14 no motor de locais seguros; /health aparece em ambas as portas). Swagger /docs e OpenAPI /openapi.json são infraestrutura e não entram na contagem. Não há ainda uma API HTTP unificada homologada no novo repositório.

| Serviço interno | Base local | Consumidor |
|---|---|---|
| Impacto Territorial | http://127.0.0.1:8006 | Fachada TerritorialAgent e backend |
| Locais seguros e auxílio | http://127.0.0.1:8008 | Fachada TerritorialAgent e backend autorizado |
| Fachada proposta | enchentes_mvp/src/agentes/territorial.py | Orquestrador Python; não é endpoint já implementado |
A cobertura é somente Serafim e Proença, Campinas/SP, estação simulada WOKWI-RIO-01. A saída do POST /territorial/v2/analyze deve ser preservada integralmente como territorial_report na recomendação e na fila de auxílio. Não passar o relatório histórico fictício de /territorial/analyze para o motor de locais.

## 2. Convenções
JSON UTF-8; GeoJSON WGS84 (longitude, latitude); distâncias locais em metros; níveis relativos em centímetros; horizontes em minutos; horário ISO 8601 com fuso. IDs de área inteiros no Atlas; IDs de candidato OSM; UUID para pedidos de auxílio. `null` significa não disponível; zero é valor numérico conhecido. Acessar apenas em loopback na demonstração. Sem envio externo, acionamento de equipes, certificação de segurança ou reserva de vagas.

## 3. Operações do módulo de impacto (8006)
| Método | Rota | Entrada | Resultado |
|---|---|---|---|
| GET | /health | — | Estado e ambiente do serviço. |
| POST | /territorial/analyze | ForecastRequest | Motor histórico sintético: zonas fictícias, exposição e vias; não usar no piloto geográfico. |
| GET | /territorial/atlas | — | Resumo do Atlas estático. |
| GET | /territorial/atlas/areas | — | FeatureCollection de 171 áreas, com id_area, classe, população e elevação. |
| GET | /territorial/atlas/v2/summary | — | Cenário, fontes, resumos de coleta e limitações. |
| GET | /territorial/atlas/v2/streets | — | Feições de vias intersectadas com o Atlas estático; atribuição OSM. |
| GET | /territorial/atlas/v2/localities | — | Feições de localidades CNEFE, interseções e limites UTB. |
| GET | /territorial/atlas/v2/facilities | — | Candidatos de ensino e UBS CNES; não confirma segurança. |
| GET | /territorial/atlas/v2/vulnerability | — | Demografia parcial agregada; registro voluntário indisponível. |
| GET | /territorial/atlas/v2/areas/{area_id} | area_id inteiro | Detalhes e associações de uma área; 404 se desconhecida. |
| POST | /territorial/v2/analyze | ForecastRequest | Relatório do cenário: IDs, exposição, vias, locais, demografia e limitações. |

## 4. Operações do módulo de locais seguros e auxílio (8008)
| Método | Rota | Entrada | Acesso | Resultado |
|---|---|---|---|---|
| GET | /health | — | Local | Saúde do serviço e catálogo; routing_ready não representa a prontidão experimental. |
| GET | /safe-places/summary | — | Local | Cenário, hash, catálogo e limitações. |
| GET | /safe-places/shelters | — | Local | Catálogo GeoJSON de locais candidatos. |
| GET | /safe-places/shelters/{candidate_id} | candidate_id | Local | Consulta de candidato por ID; 404 se desconhecido. |
| POST | /safe-places/context | ContextRequest | Local | Contexto e interseções/distâncias; não recomenda caminhos. |
| GET | /safe-places/routing-status | — | Local | Disponibilidade experimental do grafo, contagens e hashes. |
| POST | /safe-places/recommend | RecommendRequest | Local | Alternativas, classificação, justificativas, geometrias e estados. |
| POST | /safe-places/help-requests | HelpRequest | Token | Cria protocolo explícito e idempotente; 201. |
| GET | /safe-places/help-requests | event_id, status, limit, offset | Token | Consulta paginada da fila simulada. |
| GET | /safe-places/help-requests/{request_id} | request_id UUID | Token | Consulta protocolo e estado. |
| PATCH | /safe-places/help-requests/{request_id} | request_id, Transition | Token | Altera estado com versão esperada. |
| GET | /safe-places/operational-status | — | Token | Snapshot efetivo da operação simulada. |
| PATCH | /safe-places/shelters/{candidate_id}/status | candidate_id, OperationalUpdate | Token | Atualiza disponibilidade, capacidade e ocupação simuladas. |
| POST | /safe-places/guidance | GuidanceRequest | Token | Orientações gerais, sem abertura automática de protocolo. |

Token significa cabeçalho `X-Simulation-Token` (segredo local de pelo menos 32 caracteres) nas sete operações protegidas. Local significa sem exigência desse token no contrato atual; não significa serviço público ou seguro para exposição na internet.

## 5. Entrada do motor de impacto
### ForecastRequest
| Campo | Tipo / regra |
|---|---|
| event_id | string, mínimo 3 caracteres |
| station_id | string, mínimo 3; piloto WOKWI-RIO-01 |
| issued_at | datetime com fuso horário obrigatório |
| environment | simulation ou real no schema; piloto só admite simulation |
| measurement_reference | relative_sensor_cm |
| points | lista com pelo menos 2 pontos; horizontes únicos e crescentes, iniciando em zero |
| points[].horizon_minutes | inteiro de 0 a 360 |
| points[].level_cm | número de 0 a 100000 |
| points[].overflow_probability | opcional, fração de 0 a 1; informativa |
| points[].low_level_cm / high_level_cm | opcionais, não negativos; se ambos presentes, inferior ≤ superior |
Campos extras no objeto ForecastRequest são proibidos. Não usar altitude como nível de sensor. O formato novo de previsão usa mid/upper/lower em metros; converter para cm somente após validar a unidade e a referência. A probabilidade global em porcentagem não equivale a uma probabilidade por instante.

### Exemplo de requisição demonstrativa
```json
{
  "event_id": "EVT-DEMO-006",
  "station_id": "WOKWI-RIO-01",
  "issued_at": "2026-11-25T10:00:00-03:00",
  "environment": "simulation",
  "measurement_reference": "relative_sensor_cm",
  "points": [
    {"horizon_minutes": 0, "level_cm": 100, "overflow_probability": 0.05},
    {"horizon_minutes": 60, "level_cm": 160, "overflow_probability": 0.30},
    {"horizon_minutes": 120, "level_cm": 230, "overflow_probability": 0.65},
    {"horizon_minutes": 360, "level_cm": 235, "overflow_probability": 0.65}
  ]
}
```

### Resposta: /territorial/v2/analyze
Campos centrais (não substitui o JSON integral):

| Campo | Uso |
|---|---|
| version, environment, event_id, station_id, issued_at | Rastreabilidade e compatibilidade |
| scenario | Configuração: estação, scenario_id, atlas_sha256, ambiente e limiares |
| selection_type | demo_threshold_not_flood_extent |
| selected_area_ids | IDs ordenados das áreas selecionadas |
| areas[] | id_area, susceptibility, threshold_level_cm, threshold_crossing_minutes, physical_water_arrival_time_minutes, population_estimate, demography |
| population_estimate | Soma sem duplicar IDs, valor numérico estimado |
| children_0_4 / older_people_60_plus | estimate, areas_with_value, areas_selected e informações de parcialidade |
| streets | Propriedades de registros viários associados às áreas |
| utb_intersections / localities | Evidências de delimitação e localidades |
| education_candidates / ubs_nearby_1km | Candidatos de ensino e UBS próximas; segurança não confirmada |
| forecast_points | Pontos de previsão preservados |
| limitations / osm_attribution | Limitações e atribuição |
| probability_rule | informational_only |
| absolute_water_elevation_m | null |
| physical_water_arrival_time_minutes | null |
| is_hydraulic_flood_extent / external_public_alert_permitted | false |
Na homologação anterior do exemplo: 112 IDs, população 6.115,899728, 462 registros de vias, 8 candidatos de ensino, 8 UBS próximas. Os GETs fornecem geometrias estáticas: combinar `selected_area_ids` com `feature.properties.id_area`. Uma área selecionada não é extensão prevista de inundação. Não mapear `threshold_crossing_minutes` para chegada física da água.

## 6. Entrada e saída do módulo de locais seguros
ContextRequest contém `territorial_report` obrigatório, `origin` opcional (longitude/latitude) e `profile` opcional. RecommendRequest acrescenta `restriction_mode` (event_selected ou all_atlas; default event_selected) e `min_destination_distance_m` (0–500, default 50). O relatório é o original do POST /territorial/v2/analyze, não um JSON reconstruído pelo frontend.

| Campo de profile | Regra |
|---|---|
| party_size | inteiro 1–100, padrão 1 |
| mobility | unknown, walking, reduced, wheelchair, assisted |
| needs_accessible_destination | boolean ou null; necessário para recomendação |
| pets_count | inteiro 0–20 ou null; necessário para recomendação |
| origin.longitude / latitude | longitude −180..180, latitude −90..90; origem dentro do entorno do piloto |
O serviço valida ambiente, estação, IDs únicos, fuso, scenario_id, hash do Atlas e flags. O motor de recomendações só suporta caminhos de caminhada experimentais; não gera rotas para mobilidade reduzida nem veículos.

| Campo da resposta | Uso |
|---|---|
| recommendation_status | Estado da avaliação; ver tabela abaixo |
| selected_area_ids / restricted_area_ids | Contexto recebido e restrições efetivamente aplicadas |
| principal / alternative | Objeto ou null; alternativa pode não existir |
| candidate_evaluations | Candidatos, motivos, vagas simuladas, elegibilidade e pontuação quando calculada |
| network_distance_m / walking_time_minutes_estimate | Distância de rede e tempo teórico a 4 km/h |
| network_geometry / network_node_ids / network_edge_ids | Geometria experimental, IDs auditáveis |
| origin_approach / approach_node_id | Aproximação geométrica, não entrada confirmada |
| operational_attributes_simulated | Valores de teste, não disponibilidade observada |
| input_hashes / limitations / attribution | Integridade, transparência e licença |
| safe_routes_confirmed / official_shelters_confirmed | false |
| external_public_alert_permitted / operational_dispatch_enabled | false |
| vehicle_routing_enabled / accessibility_confirmed | false |

| recommendation_status | Interpretação |
|---|---|
| demonstrative_paths_only | Há alternativas experimentais, sem validação operacional |
| origin_required | Origem não fornecida |
| route_profile_not_supported | Mobilidade não suportada |
| profile_incomplete | Dados do perfil insuficientes |
| origin_inside_restriction | Origem dentro de área restrita |
| no_origin_approach | Sem aproximação compatível na rede |
| no_demonstrative_alternative | Sem alternativa elegível |
HTTP 200 com estado de ausência de alternativa não equivale a falha HTTP. Não substituir null por um abrigo fictício. Consultar routing-status: o campo routing_ready continua false por decisão de segurança.

## 7. Operações protegidas: contratos de auxílio
Todos os corpos desta seção incluem environment: "simulation". Enviar X-Simulation-Token pelo backend, nunca pelo navegador.

| Modelo | Campos e regras |
|---|---|
| HelpRequest | client_request_id UUID, territorial_report integral, profile, urgency low/medium/high, reason mobility_support/no_demonstrative_path/transport_support/other_simulated_need |
| Transition | expected_version inteiro ≥1, status in_progress/completed/cancelled |
| OperationalUpdate | expected_version inteiro ≥0, available bool, capacity e occupancy inteiros 0–100000; occupancy ≤ capacity |
| GuidanceRequest | profile e recommendation_status |
| GET help-requests | event_id/status opcionais, limit 1–200 (default 100), offset ≥0 |
O POST de auxílio devolve protocolo, prioridade, motivos, estado, versão e horários. A repetição do mesmo client_request_id com o mesmo conteúdo não duplica protocolo; payload divergente pode causar 409. A transição exige a versão vigente. Pending → in_progress/cancelled, in_progress → completed/cancelled. Não despacha equipes. O snapshot operacional efetivo permite simular mudança de vagas e reclassificação de alternativas. A orientação não cria protocolo.

## 8. Erros e tratamento
| HTTP | Interpretação e reação |
|---|---|
| 200 | Consulta/análise aceita; verificar flags e estados sem alternativa |
| 201 | Criação de protocolo aceita |
| 401 | Token inválido/ausente em operação protegida |
| 404 | ID de área, local ou protocolo não encontrado |
| 409 | Versão concorrente ou idempotência conflitante |
| 422 | Corpo inválido, estação/cenário incompatível ou origem fora do recorte |
| 503 | Base, grafo, catálogo ou configuração protegida indisponível |
| 500 / timeout / falha de conexão | Erro não previsto ou serviço indisponível; impedir recomendações e mensagens externas; não inventar valores |
As respostas dinâmicas nem sempre possuem schema detalhado no OpenAPI. Os códigos acima descrevem contratos e tratamento de integração; não constituem garantia de que todas as exceções estejam capturadas pela implementação atual.

## 9. Exemplo de integração e execução
Após migrar os motores, iniciar as APIs em loopback. Executar o script `Validar-APIs-Territorial.py` do pacote para verificar o manifesto, exportar OpenAPI de ambos os serviços e testar a requisição de referência. O roteiro utiliza o arquivo runtime/demo/requisicao_evento.json, com origem e perfil fictícios previamente homologados; substitui seu territorial_report pelo resultado novo.

```powershell
& $Python "$Pacote\Validar-APIs-Territorial.py" --runtime $Runtime --motor $Motor --output $Evidencias --smoke
```

O fluxo de sucesso deve produzir relatório territorial, requisição e resposta de recomendação, dois arquivos OpenAPI e resumo de verificação. A validação não cria protocolos nem altera vagas. Testes da fila são executados com banco descartável e token local, conforme suite anterior; a integração da fila à nova interface é pendente.

## 10. Contrato proposto para o Orquestrador (não implementado)
TerritorialAgent.evaluate recebe cenário, dados_monitoramento, dados_previsao, event_id, origin e profile. Devolve status explícito, impacto (relatório integral), locais_seguros (recomendação integral ou null), limitations e external_public_alert_permitted=false. A operação é Python; nenhum novo endpoint é contado. Em caso de indisponibilidade do módulo de locais, o relatório de impacto poderá permanecer disponível com estado degradado, sem alternativas inventadas. Em caso de falha do impacto, não chamar recomendação com relatório fictício. Verificar identidade do evento, estação e hash antes de consumir o resultado.

## 11. Homologação e aceite
| Ensaio | Resultado esperado de referência |
|---|---|
| OpenAPI | 11 + 14 operações, /docs fora da contagem |
| Cenário de referência | 112 áreas, aproximadamente 6.116 pessoas; 6 elegíveis |
| Atlas completo | 171 áreas, aproximadamente 13.931 pessoas; cenário alternativo de restrição |
| Sem origem / mobilidade reduzida | origin_required / route_profile_not_supported |
| Grafo | 111.616 nós, 247.880 arestas |
| Falha de serviço, ID incompatível | Estado explícito, sem recomendação fictícia |
| Autorização, fila e versões | 401/409, idempotência e transições verificadas na suite de regressão |
| Comunicação | Nenhum alerta ou despacho real, inclusive após aprovação humana |
Os resultados de 17 e 92 testes são históricos. A integração nova precisa ser validada e registrada com commit, ambiente, horários, hashes e resultados. Este documento atende ao item APIs do slide 2 do entregável de 11/12; não atesta conclusão de testes com usuários, avaliação ética formal ou implantação operacional.

## 12. Referências
- Fontes revisadas: https://github.com/jhenyferssouza/Agente-Orthus/tree/5317eb3ab56c1baac9358c38912893b521fce054 (agents/territorial e agents/safe_places).
- OpenAPI de Locais Seguros 0.3.0: https://github.com/jhenyferssouza/Agente-Orthus/blob/5317eb3ab56c1baac9358c38912893b521fce054/docs/safe_places_openapi_0_3_0.json.
- Novo repositório: https://github.com/jhenyferssouza/xoelnino/tree/c6d10fd4ab3d88fbd6c12b2d2163059519204d0f.
- Documento consolidado: [AGENTE_TERRITORIAL.md](AGENTE_TERRITORIAL.md).
- Entregáveis Semana 7 e 8-2.pdf, slide 2, 11/12/2026.
