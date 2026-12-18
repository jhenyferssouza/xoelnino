# Proposta de contrato de integração V1 — Xô El Niño

**Estado: proposta, não aprovada pelo grupo.** Não altera `ForecastRequest` nem o catálogo fictício existente. Não há associação dinâmica implementada neste pacote.

## #5 / #10 → #6: contrato vigente

`POST /territorial/analyze` recebe o JSON de [`forecast_demo.json`](../../forecast_demo.json). O identificador `WOKWI-RIO-01` já existe nesse exemplo; propomos reutilizá-lo em vez de criar outro. Os campos existentes são:

| Campo | Regra |
|---|---|
| event_id | string, mínimo 3 caracteres; manter em toda a cadeia |
| station_id | string, mínimo 3 caracteres; identificador lógico simulado |
| issued_at | ISO 8601 com fuso horário |
| environment | `simulation` para esta demonstração; não usar `real` |
| measurement_reference | `relative_sensor_cm` |
| points | pelo menos 2 pontos; horizontes únicos, crescentes, começando em 0, até 360 minutos |
| points[].level_cm | nível relativo à régua simulada, em cm, não altitude |
| points[].overflow_probability | opcional, 0 a 1, null se indisponível |
| points[].low_level_cm / high_level_cm | opcionais, limites de incerteza em cm |

`ForecastRequest` rejeita campos extras na raiz: NÃO inserir `scenario_id` no POST atual. O cenário será resolvido em configuração separada (ver `station_mapping.proposta.json`). A proposta é fazer o #10 resolver o cenário por `(environment, station_id)`; estação desconhecida deve gerar erro explícito, nunca inferir segurança. O #5 deve confirmar ID, unidade, referência, horizontes e significado de probabilidade. Não definir limiares por classe sem acordo e documentação.

## Associação simulada proposta

`WOKWI-RIO-01` → `serafim_proenca` → IDs PCJ 1736, 1774, 1783, 2731 → catálogo de 171 polígonos reais de suscetibilidade. Trata-se de uma associação lógica de cenário, não da localização de um sensor, nem de um mapeamento hidráulico. Sem coordenadas inventadas, cota absoluta ou tempo físico de chegada. A configuração é documentação, não é carregada pelo motor.

## #6 → #8 / #10: uso imediato do Atlas

- `GET /territorial/atlas`: resumo estático, campos em português conforme `resumo_atlas.json`.
- `GET /territorial/atlas/areas`: FeatureCollection GeoJSON, longitude/latitude EPSG:4326, 171 feições. Cada `properties.id_area` identifica uma área dentro desta versão do atlas; `pcj_ID` identifica a microbacia; `Classe` é Alta/Media/Baixa (valor original), `prioridade_susc` é 3/2/1. Campos `alt_*` representam valores de elevação do MDT e `pop_est` é estimativa estática fracionária. Não arredondar antes de agregar. Total oficial do protótipo no resumo, calculado pela união.
- Esses GETs não recebem `event_id` nem `station_id`, não executam a previsão e não são manchas de inundação. O #8 pode usá-los como camada de restrição indicativa em testes, não como comprovação de segurança. Não recomendar destinos/rotas reais.

## Proposta futura de envelope #6 → #8 / #10 (a negociar)

Exemplo ilustrativo, NÃO é a resposta implementada dos GETs ou do POST atual:

```json
{
  "contract_version": "1.0-draft",
  "event_id": "EVT-DEMO-006",
  "station_id": "WOKWI-RIO-01",
  "scenario_id": "serafim_proenca",
  "atlas_version": "v1",
  "environment": "simulation",
  "mapping_method": "demonstration_scenario_only",
  "area_selection_status": "not_evaluated",
  "affected_area_ids": null,
  "estimated_event_population": null,
  "static_exposure_population_estimate": 13931.190629604233,
  "predicted_absolute_water_elevation_m": null,
  "physical_water_arrival_minutes": null,
  "physical_water_arrival_time_available": false,
  "is_hydraulic_flood_extent": false,
  "external_public_alert_permitted": false
}
```

`null` = indisponível/não avaliado, nunca zero. Uma lista vazia de áreas só deve ser enviada após avaliação válida do cenário. `crossing_time_minutes` do POST existente refere-se exclusivamente ao cruzamento de limiar demonstrativo; não pode alimentar tempo de chegada da água. O #8 deve tratar cotas e rotas como não verificadas e usar cenário explicitamente simulado se necessário. #7 não deve emitir alerta público. Definir junto ao #8 a forma de transportar as geometrias (GET + IDs, ou payload) e as unidades. Definir host/porta ou chamada interna com #10. A probabilidade não é automaticamente uma fração do território afetado.

## Aceite do contrato

- #5 confirma exemplo e semântica da previsão.
- #6 confirma IDs PCJ, versão do atlas e limites do método.
- #8 confirma leitura dos GETs e tratamento de valores desconhecidos.
- #10 valida cadeia, correlação por event_id, falhas HTTP e versionamento.
- #7 preserva flags e caráter acadêmico.
- Registrar acordo na Issue #6; depois implementar/testar associação dinâmica separadamente.
