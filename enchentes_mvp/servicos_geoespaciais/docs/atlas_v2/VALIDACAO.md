# Evidências de validação — Atlas V2

## Preparação
- Oito testes V2 aprovados em ambiente isolado, com dados reais arquivados.
- Instalador simulado e aplicado em repositório temporário.

## Homologação local informada em 05/12/2026
- Simulação e instalação bem-sucedidas na branch feature/issue-6-impacto-territorial-v1.
- 17 testes aprovados em 12,08 s; 40 warnings de descontinuação.
- 11 endpoints visíveis no Swagger; nove GETs retornaram HTTP 200; POST V2 executado com sucesso.
- Commit 9882261 publicado; working tree clean após push.
- JSON EVT-DEMO-006: 112 áreas, população 6115,899728, 462 registros viários, 8 candidatos de ensino, 8 UBS próximas, 271,772159 crianças e 1293,783604 idosos (indicadores parciais, 95/112 áreas com valor).
- `external_public_alert_permitted=false`, `is_hydraulic_flood_extent=false`, tempo físico indisponível.
- Alguns nomes do JSON exportado apresentam mojibake; orientar exportação HTTP em bytes (ver README). Não foi verificada a causa diretamente no servidor Windows.
- Homologação documental, sem repetir testes na máquina do usuário. Integração ponta a ponta e aceite do mentor pendentes. Verificar permissões de redistribuição das fontes.
