# Etapa 04 — Recomendação demonstrativa

**Somente ambiente acadêmico. Não utilizar para evacuação real.**

A API passa à versão 0.2.0, preservando os cinco endpoints anteriores e acrescentando GET `/safe-places/routing-status` e POST `/safe-places/recommend`. O contexto continua sem calcular caminhos e retorna `context_only_use_recommend`. `routing_ready=false` significa que roteamento operacional não está autorizado; `demonstration_routing_available=true` em routing-status indica bases experimentais carregadas. A primeira consulta ao status carrega o grafo em memória; utilizar um único worker e reiniciar após qualquer alteração nas bases.

Entradas: Atlas canônico da Issue #6 (LF/CRLF), catálogo e fixture operacional de `candidatos_20261206-160249-339`, grafo de `grafo_20261207-115535-988`, relatório e pontos/linhas das conexões homologadas. Verifica hashes dos relatórios encadeados, GraphML, catálogo e opções; valida atributos operacionais sintéticos, registra hash dessa fixture. Não importa os conectores no grafo. Nenhuma integração institucional ou alteração de disponibilidade real.

## Regras
- Recebe o relatório territorial original com ambiente simulation, cenário e station_id homologados; rejeita IDs desconhecidos, cota absoluta e alertas reais.
- Modos `event_selected` (somente áreas selecionadas) e `all_atlas` (restrição estática conservadora). Não equivalem a previsão de inundação.
- Origem dentro do recorte de 2 km; não pode tocar a restrição. Aproximação a nó com aresta de saída em até 30 m, sem cruzar a restrição. A aproximação não constitui caminho transitável.
- Somente perfil walking com necessidade de acessibilidade do destino e quantidade de pets explicitadas. Mobilidade reduzida, cadeira de rodas, assistida ou desconhecida: `route_profile_not_supported`, sem caminho. Nenhuma acessibilidade real confirmada.
- Margem horizontal experimental de destino: 50 m por padrão, configurável de 0 a 500 m. Não representa regra oficial; aplica-se aos polígonos restritos no cenário, não à totalidade das vias.
- Filtros: disponibilidade, vagas, acessibilidade do destino quando solicitada e pets, todos exclusivamente simulados. Cota absoluta indisponível: elevação apenas informativa. Não compara nível relativo com MDT.
- Dijkstra direcionado com peso length_m, remoção das arestas associadas às áreas restritas, seleção por distância de rede da melhor opção de aproximação. Confere novamente a geometria dos caminhos retornados contra a restrição. Não cria segmentos artificiais.
- Ranking entre destinos elegíveis: 50% distância de rede (normalizada pelo maior comprimento elegível), 30% vagas simuladas (normalizadas pelo maior número elegível), 20% aproximação geométrica (normalizada por 100 m). Valores e pesos experimentais; não medem segurança. Empate: distância e ID. Dois destinos distintos quando disponíveis. Principal pode não ser o mais próximo. Reserva não é necessariamente uma rota independente.
- ETA teórico somente no grafo, velocidade fixa 4 km/h, sem inclinação, espera, obstáculos, conexão inicial/final ou tempo de chegada da água.
- Mantém false para safe_routes_confirmed, official_shelters_confirmed, external_public_alert_permitted, operational_dispatch_enabled, accessibility_confirmed e vehicle_routing_enabled.

## Instalação e testes
Na worktree da Issue #8, publicar primeiro a etapa anterior. Utilizar instalador com dry-run e -Apply. API anterior guardada em backup; somente api.py substituído, cinco novos arquivos. Não alterar Issue #6. Dependências existentes: NetworkX 3.6.1 e requirements-safe-places-graph.txt. Executar `python -m pytest -v tests/test_safe_places*.py` (no PowerShell, usar lista explícita ou glob expandido). Esperado: 79 testes no Windows com Osmium; 76 aprovados e 3 ignorados no ambiente sem Osmium. Não é certificação operacional.

Iniciar agente #6 na worktree original (8006); iniciar #8 via Iniciar-API-Issue8-Etapa04.ps1 (8008). O script de homologação `scripts/safe_places/test_recommendation_local.py --forecast <forecast_demo.json> --output <pasta_nova>` consulta ambos os serviços por localhost. Quatro cenários: evento, Atlas completo, mobilidade reduzida e origem nula. Exporta JSONs e GeoJSON apenas dos caminhos experimentais até os nós de aproximação; sem conectores. Importar via `import_recommendations_qgis.py` no console do QGIS. Salvar cópia V4 do projeto.

## Pendências
Etapa 05: fila demonstrativa e orientações, sem despacho real; disponibilidade atualizada de forma autorizada e persistente deverá ser tratada separadamente. Etapa 06: documentação consolidada e integração. Validação institucional, geometrias de entrada, acessibilidade de trajetos, cota hidráulica, interdições, restrições de conversão e calibração permanecem fora do escopo operacional.
