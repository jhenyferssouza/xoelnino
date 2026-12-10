# Xô El Niño — Agente Territorial
**Equipe Orthos | Residência em IA | Semanas 7 e 8**  
Data de referência: 09/12/2026. Entrega: 11/12/2026.  
Status: documentação consolidada de motores homologados anteriormente; migração para o novo repositório em preparação.

## 1. Visão geral e finalidade
Por decisão da equipe, Impacto Territorial e Locais Seguros passam a constituir um único Agente Territorial. A cobertura piloto é exclusivamente a região dos córregos Serafim e Proença, Campinas/SP. O agente transforma uma previsão demonstrativa em contexto territorial, estimativas agregadas de exposição, alternativas de acolhimento e deslocamento, orientações e gestão simulada de auxílio. Não é um sistema operacional de Defesa Civil, não certifica abrigos ou rotas e não emite alertas públicos.

## 2. Arquitetura e integração
A arquitetura lógica passa a ter quatro agentes especializados: Monitoramento, Previsão, Territorial e Comunicação; o Supervisor/Orquestrador coordena todos. Monitoramento valida leituras em centímetros, taxa de subida, diagnóstico e estado. Previsão entrega níveis futuros. Territorial recebe dados validados e o contexto da família, seleciona áreas do Atlas, calcula exposição e avalia alternativas. Comunicação recebe informações autorizadas e limitações, sem transformar simulação em instrução de evacuação.

Fluxo: Monitoramento → Previsão → Orquestrador → Territorial (impacto → acolhimento e caminhos → auxílio) → Comunicação / interfaces Streamlit. A integração dos dois motores geográficos foi exercitada na arquitetura anterior; a integração com o novo Orquestrador permanece pendente.

| Componente | Organização proposta |
|---|---|
| Fachada do agente | enchentes_mvp/src/agentes/territorial.py, classe TerritorialAgent |
| Motor de exposição | servicos_geoespaciais/agents/territorial |
| Motor de alternativas e auxílio | servicos_geoespaciais/agents/safe_places |
| Serviços internos | HTTP local 8006 (Impacto) e 8008 (Locais Seguros) |
| Consumo | src/orquestrador.py; simulacao.py, defesa_civil.py, usuario.py |
| Dados e dependências | Atlas versionado; runtime verificado e ambiente geoespacial separado |
A unificação é lógica, não uma reescrita. As 25 operações HTTP atuais (11 + 14, contando os dois /health separadamente) continuam válidas nos servidores internos. Uma fachada Python agrega os relatórios e estados, preservando os contratos. Um eventual endpoint unificado é evolução proposta, não disponível nesta entrega.

## 3. Cenário e fontes de dados
Identificadores: cenário `serafim_proenca`, estação lógica `WOKWI-RIO-01`, ambiente `simulation`, referência `relative_sensor_cm`. O recorte de quatro microbacias PCJ (1736, 1774, 1783, 2731) tem aproximadamente 68,063 km²; a união dos 171 polígonos suscetíveis é 8,691 km². Não associar automaticamente dados de Quilombo, Atibaia ou Anhumas ao piloto. Nenhuma estação física foi calibrada para esse cenário.

| Fonte | Aplicação e evidência |
|---|---|
| PCJ e hidrografia | 4 microbacias; delimitação e correção das linhas |
| Serviço Geológico do Brasil (SGB), Campinas 2015 | 171 polígonos; modelo digital de terreno de 5 m |
| IBGE Censo 2022 | 2.592 setores, 1.139.047 habitantes na base municipal; 137 setores intersectados |
| OpenStreetMap (OSM), coleta 04/12/2026 | 905 registros de vias, 265 nomes normalizados, 87,12 km de extensão intersectada |
| CNEFE 2022 (IBGE) | 62 localidades; 174 associações; 73 áreas com evidência, 98 sem |
| UTBs do Plano Diretor 2018 de Campinas | 19 siglas, 20 denominações; cobertura espacial de 99,76%; não equivalem a bairros oficiais |
| CNEFE + Censo Escolar INEP 2025 | 18 candidatos de ensino; 4 associações nominais preliminares |
| CNES setembro/2026 | 69 UBS ativas com coordenadas válidas; 0 intersectam o Atlas; 8 próximas até 1 km |
| IBGE demografia | Estimativas parciais de 0–4 anos e 60+; sem identificação individual |
| Geofabrik Sudeste 05/12/2026 | Extrato OSM PBF para catálogo e grafo viário |
| Fixture operacional | Disponibilidade, vagas, ocupação, acessibilidade e animais fictícios |
Atribuição OSM: © OpenStreetMap contributors, licença ODbL, https://www.openstreetmap.org/copyright. Extrato regional: https://download.geofabrik.de/south-america/brazil/sudeste/.

## 4. Metodologia de impacto territorial
QGIS e Python (Shapely, PyProj) foram usados para corrigir geometrias, intersectar camadas e calcular áreas e distâncias em EPSG:31983; GeoJSON é publicado em coordenadas geográficas. O MDT de 5 m fornece elevação do terreno, não o nível absoluto da água. Nos polígonos do Atlas, a cobertura raster global é aproximadamente 99,975%; 159 polígonos têm cobertura integral e 12 parcial. A elevação amostrada varia aproximadamente de 576,82 a 699,75 m.

A população estimada é calculada por ponderação da população de cada setor censitário pela fração de sua área intersectada. Soma-se cada polígono selecionado uma única vez. A hipótese de distribuição uniforme é uma aproximação, não uma contagem de pessoas ou vítimas. A união dos polígonos não apresenta sobreposição material na precisão usada.

| Classe de suscetibilidade | Áreas | Pessoas potencialmente expostas (estimativa estática) |
|---|---:|---:|
| Alta | 12 | 4.339,12 |
| Média | 100 | 1.776,78 |
| Baixa | 59 | 7.815,29 |
| Total | 171 | 13.931,19 |
As estimativas parciais de crianças (603,24) e idosos (2.890,77) no Atlas completo têm cobertura espacial aproximada de 76,30% e 74,07%. Dados indisponíveis permanecem nulos; não imputar nem somar estimativas como cadastro de vulneráveis. Os registros viários podem corresponder a trechos de uma mesma rua ou avenida; interseção espacial não comprova bloqueio. A proximidade de UBS e a evidência de ensino não comprovam funcionamento ou acesso seguro.

## 5. Seleção de áreas no cenário
A API recebe pontos com horizontes de 0 a 360 minutos, nível relativo em centímetros, incerteza opcional e probabilidade opcional. Os limiares demonstrativos são 150 cm (Alta), 220 cm (Média) e 300 cm (Baixa). A primeira passagem por um limiar é interpolada linearmente entre pontos, ou ocorre em t=0 se já ultrapassado. A probabilidade é informativa, não gatilho. O resultado ordena áreas por passagem do limiar, classe e ID. Não há cálculo físico de propagação, cota absoluta nem tempo de chegada da água.

O motor sintético original (POST /territorial/analyze) continua para compatibilidade e testes. Seus IDs fictícios não devem ser misturados com os IDs reais. A integração nova usa POST /territorial/v2/analyze e as consultas do Atlas.

## 6. Catálogo e rede viária
A coleta inicialmente utilizou Overpass; diante de respostas 502 e falhas de memória do extrato regional, foi adotado recorte local otimizado. O PBF regional tem 865.169.587 bytes e MD5 02339fe9a42457101652886c197fb30b. O catálogo teve 271 locais extraídos, 166 no entorno de 2 km do Atlas, 162 fora dos polígonos; 20 selecionados com diversificação espacial. São 13 escolas, 5 centros esportivos, 1 estádio e 1 college. Elevação amostrada de 589,419 a 700,994 m; distâncias geométricas ao Atlas entre 5,76 e 310,87 m. Os locais não são abrigos oficiais; atributos operacionais reais são desconhecidos.

A rede viária foi recortada em retângulo com entorno de 3 km. Três passagens sequenciais selecionaram nós locais, vias com nós internos e referências completas. O PBF local tem 1.844.228 bytes, 26.482 vias e 139.711 nós referenciados; zero referências ausentes. Relações OSM não foram extraídas; não há roteamento veicular. Vias sem nós internos podem ter ficado de fora.

| Indicador | Resultado |
|---|---:|
| Segmentos físicos | 155.473 |
| Segmentos candidatos pedestres | 123.940 |
| Segmentos excluídos por política | 31.533 |
| Nós do grafo | 111.616 |
| Arestas direcionadas | 247.880 |
| Componentes conexas fracas | 577 |
| Maior componente | 100.947 nós (90,44%) |
| Segmentos intersectando o Atlas | 3.948 |
| Segmentos pedestres intersectando Atlas | 3.185 |
| Associações segmento-área | 4.549 |
| Áreas intersectadas por segmentos | 114 |
O grafo NetworkX MultiDiGraph representa vias como nós (conexões) e arestas (trechos dirigidos), com peso de comprimento em metros. Um segmento bidirecional pode gerar duas arestas. Cruzamentos geométricos sem nó compartilhado não são conectados. A política considera tipo de via, acesso, foot, barreiras e calçadas; ausência de proibição cadastrada não confirma trânsito. O grafo GraphML foi gravado e relido, com auditoria de estrutura.

## 7. Aproximação, recomendação e restrições
Foram encontradas 57 hipóteses geométricas para 19 dos 20 locais, até três por local. Uma hipótese liga o ponto do local a um nó próximo; não é rota, entrada ou acesso confirmado. Os caminhos retornados terminam no nó de aproximação, sem incorporar conectores não validados.

O motor recebe o relatório territorial original, origem opcional e perfil familiar. Exclui arestas relacionadas às áreas selecionadas (ou ao Atlas completo no modo de comparação), aplica distância horizontal mínima do destino (50 m por padrão), avalia disponibilidade, vagas e perfil exclusivamente simulados, e calcula caminhos com Dijkstra. Origem dentro da restrição, origem ausente, perfil incompleto, mobilidade não suportada ou inexistência de caminho geram estado explícito e alternativas nulas. O roteamento experimental suporta caminhada; não há trajeto acessível ou veicular confirmado.

A pontuação combina 50% distância de rede normalizada, 30% vagas simuladas normalizadas e 20% proximidade ao nó de aproximação (normalizada em 100 m). Ordenação por pontuação decrescente, distância crescente e ID. O tempo teórico assume 4 km/h no grafo. Não é tempo seguro de evacuação; a alternativa de maior pontuação pode ser mais longa. Sem cálculo de margem vertical, chegada da água, interdições atuais ou entrada real.

## 8. Orientações, auxílio e disponibilidade
As orientações são personalizadas segundo perfil e estado da recomendação. Nenhuma consulta cria solicitação automaticamente. O usuário precisa solicitar auxílio explicitamente. SQLite mantém protocolo UUID, idempotência, prioridade demonstrativa, justificativas, estado, versão e histórico. Urgência autodeclarada soma 10, 30 ou 60 pontos; suporte de mobilidade acrescenta 25 e necessidade de destino acessível 10. Não é triagem médica. Transições permitidas: pending → in_progress/cancelled; in_progress → completed/cancelled. Versões esperadas evitam alterações concorrentes. Mudanças simuladas de disponibilidade, capacidade e ocupação reclassificam alternativas sem reconstruir a rede. Não há reserva automática ou despacho real. As sete operações protegidas exigem X-Simulation-Token; manter token e banco fora do Git e do navegador.

## 9. Resultados e evidências anteriores
| Ensaio | Resultado anterior à migração |
|---|---|
| Atlas completo | 171 áreas; 13.931,19 pessoas potencialmente expostas |
| EVT-DEMO-006, 100 → 160 → 230 → 235 cm (0/60/120/360 min) | 112 áreas (12 Alta, 100 Média), 6.115,90 pessoas; 462 registros de vias, 8 candidatos de ensino, 8 UBS próximas |
| Demografia no evento | 271,77 crianças e 1.293,78 idosos; estimativas parciais (95 de 112 áreas com valor em cada grupo) |
| Recomendação, mesmo evento | 6 elegíveis; principal 5.598,47 m, reserva 1.374,56 m, tempos teóricos 83,98/20,62 min |
| Restrição do Atlas completo | 6 elegíveis; principal/reserva trocam; caminho de 5,60 para 17,02 km |
| Sem origem / mobilidade reduzida | origin_required / route_profile_not_supported |
| Auditoria dos caminhos | 1.073 arestas distintas verificadas nos quatro caminhos; sem interseção com as restrições aplicadas |
| Fila e atualização operacional | protocolos, prioridades 95/10, idempotência, transições, reclassificação 6→5 elegíveis e restauração |
| Testes automatizados | 17 Impacto Territorial; 92 Locais Seguros em homologações anteriores |
Os números acima são referências anteriores, não resultados de testes do novo repositório. Reproduzir os ensaios após a migração; não somar os testes sem verificar a coleta atual. A população de 6.116 refere-se apenas às 112 áreas selecionadas, não às 171.

## 10. Integração e execução na nova estrutura
A branch de integração será criada a partir da main de xoelnino. Importar seletivamente os motores e documentação da referência 5317eb3ab56c1baac9358c38912893b521fce054; incorporar a documentação territorial de 5108bb12cc0133d6848609c174e918f81e38a2d5. Preservar o Atlas SHA-256 0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4, configurando .gitattributes para LF. Não copiar PBF regional, MDT, bancos, tokens ou venv. O pacote runtime consolidado V1.1 contém o catálogo, grafo, conexões, fixture e requisição homologada, com manifesto.

A fachada `TerritorialAgent` será implantada depois da regressão dos dois serviços. O contrato proposto recebe river, dados_monitoramento, dados_previsao, event_id, origin e profile; devolve blocos `impacto`, `locais_seguros`, `status` e controles de segurança. Preservar temporariamente `risco.py` como compatibilidade, até que os consumidores sejam adaptados e testados. A migração não altera a Previsão nem o Monitoramento por conta própria. O atual arquivo de previsão contém projeção linear provisória e importações a alinhar com o responsável; não afirmar modelo LSTM integrado.

Para o frontend, mostrar mapa estático, áreas selecionadas, população potencial, vias e locais; distinguir ausência de dados de zero. Não usar eta de passagem de limiar como chegada da água; não publicar rampa, margem vertical, tempo de carro, abrigos ou rotas confirmadas sem evidência. Eliminar caminhos e locais fictícios da interface do piloto. Isolar estado persistido do cenário anterior. A Comunicação deve bloquear envio real, inclusive após aprovação humana, quando `external_public_alert_permitted=false`.

## 11. MLOps, ética e avaliação com usuários
Não há novo modelo de ML treinado neste agente: análise geográfica por regras, busca em grafos e classificação multicritério. O modelo preditivo é de outro agente. Aplicam-se práticas de engenharia/MLOps: versionamento do código, dados e contratos; SHA-256 do Atlas e manifesto runtime; testes automatizados e regressão; monitoramento de latência, erros e disponibilidade a implementar; rastreabilidade do evento e snapshot operacional; revisão de alterações antes de PR.

Avaliação ética preliminar: dados populacionais agregados; minimizar coordenadas e perfis; usar somente perfis fictícios na demonstração; não registrar identificadores pessoais; token backend, banco local, acesso restrito, retenção e exclusão a definir. Viés possível na cobertura do OSM e CNEFE, distribuição uniforme por setor, seleção de candidatos e critérios de acessibilidade e prioridade. Medidas: declarar cobertura parcial, não imputar, comparar cenários, incluir perfis de mobilidade, recusar perfis não suportados, revisão humana e validação institucional. Avaliação jurídica e operacional não concluída.

Testes com usuários: proposta de roteiro acadêmico com colegas/mentores, sem dados reais ou emergência: compreender área selecionada, distinguir estimativa de vítima, distinguir candidato de abrigo oficial, identificar caminho experimental, simular pedido explícito e interpretar falha/indisponibilidade. Registrar compreensão, erros, tempo, feedback e evidência sem identificação pessoal. Nenhum teste com usuários novos foi realizado nesta entrega.

## 12. Critérios e limitações
| Critério | Situação |
|---|---|
| Integração previsão-território e relatório | Homologação anterior em simulação; novo orquestrador pendente |
| Áreas, população e vias | Estimativas geográficas; não extensão hidráulica |
| Tempo de chegada | Não implementado fisicamente; passagem de limiar não equivale a chegada |
| Locais críticos e demografia | Evidências parciais; sem cadastro voluntário real |
| Acolhimento, vagas, acessibilidade e pets | Candidatos e operação simulada; validação oficial pendente |
| Caminhos e tempo | Experimental para caminhada, termina em aproximação; não garante segurança |
| Fila e orientações | Local e demonstrativa; sem despacho |
| Aceite | Revisão das adaptações com mentores, integração e testes com usuários pendentes |

## 13. Glossário técnico

| Termo | Significado no projeto |
|---|---|
| Atlas | conjunto de camadas geográficas de suscetibilidade e contexto. |
| Suscetibilidade | propensão espacial a inundação, não extensão prevista de um evento. |
| UTB | Unidade Territorial Básica, recorte de planejamento municipal usado no Impacto Territorial; não equivale necessariamente a bairro oficial. |
| CNEFE | Cadastro Nacional de Endereços para Fins Estatísticos (IBGE). |
| CNES | Cadastro Nacional de Estabelecimentos de Saúde. |
| INEP | Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira. |
| MDT | modelo digital de terreno; representa elevações amostradas. |
| Cota | elevação relativa a referência vertical definida; nível de sensor não é automaticamente altitude absoluta. |
| SRC/EPSG | sistema de referência de coordenadas e seu identificador; EPSG:4326 para coordenadas geográficas, 31983 para medidas locais projetadas. |
| OSM/PBF | OpenStreetMap e formato binário compactado de dados. |
| Overpass | serviço de consulta OSM. |
| GeoJSON | formato JSON de feições geográficas. |
| GraphML | formato de representação de grafos; gzip compacta arquivo. |
| Nó/aresta | ponto de conexão e ligação dirigida; múltiplas arestas podem unir os mesmos nós. |
| Componente conexa fraca | conjunto conectado ignorando direção. |
| Dijkstra | algoritmo de menor custo para pesos não negativos. |
| STRtree | índice espacial de geometrias. |
| Conector hipotético | linha geométrica entre candidato e nó, não trajeto verificado. |
| Fixture | dados fixos fictícios de teste. |
| Override | alteração persistida sobre dados simulados. |
| SQLite | banco local em arquivo. |
| UUID | identificador universal. |
| Idempotência | repetição sem duplicar efeito. |
| Hash SHA-256/MD5 | resumo de bytes para conferência de integridade, não validação de verdade dos dados. |
| LF/CRLF | diferentes representações de quebra de linha. |
| API/OpenAPI/Swagger | interface de serviço, especificação de contrato e interface interativa. |
| ETA | estimativa de tempo de deslocamento, aqui teórica. |
| Worktree | diretório de trabalho separado para uma branch. |
| MVP | produto mínimo viável, aqui acadêmico. |
| Grafo | Representação matemática da rede de deslocamento, com nós e arestas. |
| Polígono | Área delimitada em um mapa por uma geometria fechada. |
| Área selecionada | Polígono do Atlas associado a um limiar experimental atingido pela previsão simulada. |
| Registro de via | Registro de um trecho viário; não necessariamente uma rua única. |
| Endpoint | Operação acessível por uma API, identificada por método HTTP e rota. |
| MLOps | Práticas para versionar, validar, disponibilizar e acompanhar modelos e serviços de ML. |
| LGPD | Lei Geral de Proteção de Dados Pessoais. |
| QGIS | Software de sistemas de informação geográfica. |
| PCJ | Bacias dos rios Piracicaba, Capivari e Jundiaí. |
| SGB | Serviço Geológico do Brasil. |
| IBGE | Instituto Brasileiro de Geografia e Estatística. |
| UBS | Unidade Básica de Saúde. |

## 14. Referências e rastreabilidade
- Novo repositório: https://github.com/jhenyferssouza/xoelnino; main consultada c6d10fd4ab3d88fbd6c12b2d2163059519204d0f.
- Código de referência: https://github.com/jhenyferssouza/Agente-Orthus/tree/5317eb3ab56c1baac9358c38912893b521fce054.
- Documentação territorial mais recente: https://github.com/jhenyferssouza/Agente-Orthus/blob/5108bb12cc0133d6848609c174e918f81e38a2d5/docs/AGENTE_IMPACTO_TERRITORIAL_CONSOLIDADO.md.
- Documentação de acolhimento e auxílio: https://github.com/jhenyferssouza/Agente-Orthus/blob/5317eb3ab56c1baac9358c38912893b521fce054/docs/AGENTE_LOCAIS_SEGUROS_CONSOLIDADO.md.
- Catálogo API: [APIS_AGENTE_TERRITORIAL.md](APIS_AGENTE_TERRITORIAL.md).
- Entregáveis Semana 7 e 8-2.pdf, slide 2, fornecido pela equipe; data 11/12/2026 e cinco itens de entrega.
- Vídeo do Impacto Territorial: https://drive.google.com/file/d/1IyUq2y3-V_FWGtvwd8z0lx6pV4BUyjkj/view.
- Vídeo de Locais Seguros: https://drive.google.com/file/d/1C-REZJeflAS-xxEO1JmNTFqoqKJSho1_/view.
Os vídeos e documentos históricos registram a arquitetura anterior com dois agentes. Mantê-los como evidência, não como diagrama atual.
