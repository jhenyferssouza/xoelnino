# Etapas 03.2–03.4 — rede viária, grafo e interseções
Protótipo acadêmico Xô El Niño, Issue #8. Não utilizar para evacuação real.

## Entradas homologadas
- `recorte_20261206-192254-567/campinas_piloto.osm.pbf` (1.844.228 bytes, SHA-256 `1925e8b04a302491e5976b657b49d7aca9b3a03f5dabd2fd7951e018aec44962`).
- `relatorio_recorte_viario.json` da mesma pasta; Atlas canônico validado por `agents.safe_places.catalog`.
- Fonte: Geofabrik/OSM Sudeste, snapshot 2026-12-05 21:22:02 UTC. © OpenStreetMap contributors https://www.openstreetmap.org/copyright — ODbL.
- Python 3.14.3/Osmium 4.3.2 já homologados; adicionar NetworkX 3.6.1. `pip install -r requirements-safe-places-graph.txt`.

## Método
Leitura do PBF local com `locations=False`; preservar ID OSM e tags. Um segmento físico por par consecutivo de nós; conexões somente por IDs compartilhados, não por cruzamentos no plano. Distâncias em EPSG:31983, saída GeoJSON em EPSG:4326. STRtree cruza segmentos com os 171 polígonos e inclui toque na fronteira. Pontes/túneis não têm exceção automática. A política pedestre experimental distingue permissões explícitas e implícitas; exclui classes incompatíveis, acesso negado/restrito, áreas não lineares, barreiras conhecidas, condições não resolvidas e direções proibidas de pedestres. `oneway` de veículos não é aplicado automaticamente a pedestres. Atributos OSM não comprovam segurança ou acessibilidade; restrições podem estar incompletas. Não há roteamento veicular, pois as relações de conversão não estão presentes. Sem roteamento público e sem avaliação de destinos/entradas nesta etapa.

## Execução
Na raiz da worktree, `python -m scripts.safe_places.build_road_graph --pbf <PBF> --report <relatorio_recorte_viario.json> --output <nova_pasta>`. O wrapper PowerShell usa a pasta homologada. O SHA-256 do PBF está fixado deliberadamente nesta etapa: novos recortes exigem revisão. O programa não modifica arquivos herdados, nem usa Overpass. O relatório é criado por último, após reler o GraphML. Pastas incompletas não devem ser homologadas.

## Saídas
- `road_nodes.geojson`: todos os nós do extrato, indicação de participação no grafo.
- `road_edges.geojson`: segmentos físicos, tags, comprimento, direção pedestre e IDs do Atlas separados por vírgula. Interseção não é via inundada.
- `road_area_intersections.csv`: uma linha por segmento/área, sem cabeçalho repetido.
- `road_network.graphml.gz`: MultiDiGraph pedestre experimental. Ler com `nx.read_graphml(path, node_type=int, edge_key_type=str, force_multigraph=True)`. Arestas direcionais têm ID único, comprimento, ID de segmento, IDs de área e tags. Não confundir arestas direcionais com segmentos físicos. O grafo ainda inclui segmentos intersectantes para filtragem dinâmica futura.
- `relatorio_grafo_viario.json`: contagens, componentes conexas fracas, hashes, limitações e flags de simulação.
- `import_road_graph_qgis.py`: importar no console QGIS. Nós ocultos por padrão; segmentos vermelhos intersectam o Atlas, azul-acinzentados são candidatos pedestres sem interseção, cinzas excluídos. Não é mapa de rotas seguras.

## Referência experimental
Núcleo executado com os dados reais recebidos e decodificação binária independente (sem Osmium neste ambiente): 139.711 nós, 26.482 ways, 155.473 segmentos, 123.940 segmentos candidatos pedestres, 31.533 excluídos, 247.880 arestas direcionadas, 111.616 nós no grafo, 577 componentes fracas, maior com 100.947 nós (90,44%); 3.948 segmentos intersectantes, 3.185 candidatos pedestres intersectantes, 4.549 associações segmento/área, 114 áreas com interseção. GraphML relido com sucesso. Valores de referência devem ser conferidos no Windows; não representam comprovação de conectividade de evacuação.
## Testes
57 casos na suíte (41 anteriores + 16 novos); 54 aprovados e 3 ignorados no ambiente de construção por falta de Osmium. No Windows, espera-se 57 aprovados. Requer validação do leitor Osmium e do QGIS.
## Próximas etapas
03.5: vincular possíveis acessos dos candidatos, validar conectores e distâncias, sem tratar centros como entradas. 03.6: validar rede, componentes e cobertura. Etapa 04: aplicar restrições dinâmicas, perfis, ausência de rota e ranking; sem ativar alerta/evacuação operacional.
