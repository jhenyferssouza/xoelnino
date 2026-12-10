# Etapas 03.5 e 03.6 — hipóteses de conexão e auditoria do grafo

**Protótipo acadêmico, ambiente simulation. Não utilizar para evacuação real.**

Entradas homologadas: `grafo_20261207-115535-988`, catálogo `candidatos_20261206-160249-339/shelters.geojson`, Atlas canônico da Issue #6. Nenhuma nova coleta nem dependência. Python 3.14.3, NetworkX 3.6.1, Shapely 2.x, PyProj e NumPy já instalados. O script valida os hashes das quatro saídas, IDs das fontes e flags. Relê GraphML e confere a associação dos nós, geometrias de segmentos, comprimento em EPSG:31983, sentidos, identidade das arestas, IDs de áreas, CSV e contagens/componentes. Não recalcula as interseções espaciais de todos os segmentos; confere consistência entre os produtos.

## Método

A conexão é apenas hipótese de aproximação geométrica do ponto OSM do equipamento ao nó do grafo, não entrada confirmada, nem caminho transitável. Remove-se experimentalmente toda aresta que toca o Atlas estático, descartam-se nós isolados e exigem-se arestas de entrada restantes. Calculam-se até 3 alternativas por candidato em ordem de distância euclidiana, com raio máximo de 100 m, parâmetros acadêmicos (não margens oficiais). Rejeitam-se conectores que tocam o Atlas estático. A associação a uma componente fraca não comprova alcançabilidade direcionada. Nenhuma linha de conexão é adicionada ao grafo. A análise não valida declividade, acesso, calçadas, disponibilidade, segurança ou capacidade. O estádio sem opção deve continuar indisponível no inventário; não aumentar raio automaticamente. As relações OSM de conversão não estão disponíveis; modo veicular desabilitado.

## Execução

Na worktree da Issue #8:
`python -m scripts.safe_places.audit_connect_road_graph --graph <pasta_grafo> --atlas <atlas> --catalog <shelters.geojson> --output <nova_pasta>`
ou o wrapper `Executar-Conexoes-Grafo-Issue8.ps1 -Worktree $Worktree -Dados $Dados`.
Novos testes: `python -m pytest -v tests/test_safe_places_access.py`.
Não altere a Issue #6 nem o grafo homologado. O processamento usa o relatório como marcador de conclusão e grava uma nova pasta `conexoes_*`.

## Saídas

- `shelter_access_points.geojson`: nós de aproximação, até 3 por candidato.
- `shelter_access_links.geojson`: segmentos retilíneos hipotéticos (não rotas).
- `shelter_access_summary.csv`: os 20 candidatos, inclusive os que não possuem opção.
- `relatorio_conexoes_grafo.json`: auditoria, hashes, componentes, opções, limites.
- `import_access_hypotheses_qgis.py`: importação no console Python do QGIS em cópia do projeto; também melhora a simbologia das ruas. Linhas roxas = hipótese geométrica.

## Resultados de referência

Auditoria integral dos 155.473 segmentos e 247.880 arestas; 4.549 associações. Grafo filtrado pelo Atlas completo: 108.826 nós não isolados, 241.510 arestas, 591 componentes fracas, maior com 97.496 nós. 19/20 candidatos têm opções geométricas; 57 opções. Estádio Brinco de Ouro: nó mais próximo ~123,4 m, sem opção no raio de 100 m. Escola Estadual Professora Eunice Virgínia Ramos Navero e Arena Sports: opção mais próxima em componentes pequenas de 30 e 6 nós. Esses valores não comprovam conectividade operacional.

© OpenStreetMap contributors https://www.openstreetmap.org/copyright — ODbL.
