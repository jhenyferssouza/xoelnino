# Issue #8 — Etapa 03.1: extrato viário local

Base: `feature/issue-8-locais-seguros-v1`, commit homologado `7f9a6e5`.
Dependência: Atlas da Issue #6 preservado. Python 3.14.3, Osmium 4.3.2 já instalados.
O PBF regional original não é alterado nem baixado novamente.

## Entradas
- PBF `sudeste-261205.osm.pbf`, 865169587 bytes, MD5 `02339fe9a42457101652886c197fb30b`,
  SHA256 `ca7a900bbf4d9a922f14891f96bf6ba8e0bbeb5078ce0396ab2881e3c71dba78`.
- Catálogo de 20 candidatos `candidatos_20261206-160249-339/shelters.geojson` e relatório correspondente.
- Atlas de 171 polígonos, hash canônico original (LF ou conversão CRLF conhecida).

## Método
União do Atlas em EPSG:31983, buffer de 3 km, transformação para EPSG:4326, retângulo envolvente.
Limites oeste/sul/leste/norte verificados com o Atlas real:
-47.137024685805734, -22.946519282910266, -46.977896053087804, -22.728139895598215.
Os 20 candidatos estão dentro do retângulo. Trata-se de recorte de engenharia, não margem de segurança.

Três passagens sequenciais do PBF: identificar IDs de nós no retângulo, selecionar vias com tag
highway e pelo menos um nó interno, gravar as vias integrais e todos os seus nós. Sem índice
regional de coordenadas (`locations=False`), sem montagem de áreas. A quarta leitura é do
extrato local, para conferir IDs, duplicidades, coordenadas e referências. Limites defensivos de
2 milhões de IDs de nós por conjunto e 400 mil IDs de vias; não garantem consumo máximo absoluto de RAM.
Tags e IDs OSM são preservados. Vias cruzando o retângulo sem nó interno podem ser omitidas.
As relações OSM não são incluídas; restrições de conversão precisam de coleta específica antes
de roteamento veicular. A seleção de vias não prova permissão de circulação ou acessibilidade.

## Execução
A partir da raiz da worktree:
```powershell
& $Python -m pytest -v tests/test_safe_places_road_extract.py
```
Executar `Executar-Recorte-Viario-Issue8.ps1 -Worktree $Worktree -Dados $Dados` a partir do pacote.
O script usa o catálogo homologado padrão, podendo receber `-CatalogDir` para sua cópia exata.

## Saídas
`processados/issue8/rede_viaria/recorte_<timestamp>/`:
- `campinas_piloto.osm.pbf`: vias e referências completas dentro do escopo definido.
- `recorte_viario.geojson`: retângulo de inventário, para sobreposição QGIS.
- `relatorio_recorte_viario.json`: contagens, hashes, fonte, limitações, estado pendente de homologação.

Uma execução incompleta não deve ser tratada como concluída. O relatório final é gravado
somente após verificação do extrato. O PBF temporário tem extensão `.part.osm.pbf`.
Não publicar PBF original, extrato ou bases brutas no Git antes de avaliar tamanho, licença
ODbL, atribuição e privacidade de metadados. © OpenStreetMap contributors.

## Homologação
Todos os nós referenciados pelas vias selecionadas devem existir; contagens de gravação e
seleção devem coincidir; zero duplicidades e zero referências faltantes. Comparar hash da
fonte com o original, conferir o retângulo no QGIS e guardar os logs. O próximo estágio
extrairá o grafo direcionado, tags de acesso e interseções, sem inferir segurança.

## Testes nesta entrega
No ambiente de construção: suíte de 41 casos, 39 aprovados, 2 ignorados por ausência de
Osmium. Os dois casos ignorados são o parser OSM existente e a nova escrita/leitura real
do extrato. Recorte e catálogo de 20 pontos conferidos com os arquivos homologados.
Sem execução do PBF regional real nem PowerShell Windows neste ambiente.
