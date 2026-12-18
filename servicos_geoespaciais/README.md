# Xô El Niño — Agente Territorial

**Equipe Orthos | Residência em IA | Referência: 10/12/2026**

Branch de integração: [`feature/integracao-impacto-territorial-locais-seguros`](https://github.com/jhenyferssouza/xoelnino/tree/feature/integracao-impacto-territorial-locais-seguros).

## 1. Objetivo e escopo

O Agente Territorial unifica logicamente os motores desenvolvidos nas Issues #6 (Impacto Territorial) e #8 (Locais Seguros). A cobertura piloto é a região dos córregos Serafim e Proença, em Campinas/SP. O sistema acadêmico usa dados geográficos reais e um evento hidrológico e atributos operacionais simulados. Não é um sistema operacional de Defesa Civil, não certifica abrigos ou rotas e não autoriza alertas públicos ou despacho.

A unificação preserva os dois motores HTTP locais, os contratos existentes, o Atlas de Suscetibilidade V3, as bases complementares e o runtime versionado por manifesto. A nova fachada agrega os relatórios sem reescrever o trabalho anterior.

## 2. Arquitetura e estado atual

```mermaid
flowchart TD
    M[Monitoramento] --> P[Previsão]
    P -. integração pendente .-> A[Adaptador de previsão]
    M -. nível atual e diagnóstico .-> A
    A -. ligação em execução pendente .-> T[TerritorialAgent]
    T --> I[Impacto Territorial :8006]
    I --> L[Locais Seguros :8008]
    L --> T
    T -. integração pendente .-> S[Supervisor / Orquestrador]
    S -. adaptação pendente .-> C[Comunicação e interfaces]
```

| Componente | Situação em 10/12/2026 |
|---|---|
| Motores, Atlas e dados complementares | Migrados e homologados no xoelnino |
| Fachada `TerritorialAgent` | 23 testes e smoke HTTP aprovados em carregamento isolado; publicada no commit `3e246e3` |
| Adaptador `normalize_forecast` | 27 testes e validação com o modelo Pydantic real aprovados localmente (Etapa 05A) |
| Importação convencional de `src.agentes` | Pendente |
| Modelo LSTM no fluxo de execução | Não homologado |
| Adaptador alimentado pelo modelo efetivo e APIs em execução | Não homologado |
| Supervisor, Comunicação e interfaces | Integração pendente; fluxo legado ainda presente |

## 3. Organização dos fontes

| Arquivo | Responsabilidade |
|---|---|
| [`../src/agentes/territorial.py`](../src/agentes/territorial.py) | Fachada que chama os dois motores |
| [`../src/agentes/territorial_forecast_adapter.py`](../src/agentes/territorial_forecast_adapter.py) | Normalização do contrato de previsão legado |
| [`../src/agentes/risco.py`](../src/agentes/risco.py) | Agente legado preservado temporariamente |
| [`../src/orquestrador.py`](../src/orquestrador.py) | Consumidor a adaptar |
| [`agents/territorial`](agents/territorial) | Motor de impacto e Atlas |
| [`agents/safe_places`](agents/safe_places) | Motor de candidatos, caminhos, orientação e auxílio simulado |
| [`../tests/test_territorial_facade.py`](../tests/test_territorial_facade.py) | Testes da fachada |
| [`../tests/test_territorial_forecast_adapter.py`](../tests/test_territorial_forecast_adapter.py) | Testes do adaptador |
| [`tests`](tests) | Regressão dos motores geoespaciais |

## 4. O que foi desenvolvido

### Impacto Territorial
- Seleção de polígonos do Atlas por cruzamento de limiares demonstrativos (150/220/300 cm para suscetibilidade alta/média/baixa).
- Estimativas populacionais agregadas por interseção com setores censitários IBGE 2022, sem contagem dupla de áreas selecionadas.
- Contexto de vias OSM, localidades CNEFE, UTBs, candidatos de ensino, UBS próximas e demografia parcial.
- O cruzamento de limiar não equivale à chegada física da água; a suscetibilidade estática não é extensão hidráulica prevista, nem prova de bloqueio de vias.

### Locais Seguros
- Catálogo de 20 locais candidatos, atributos operacionais fictícios, grafo viário experimental e pontos de aproximação.
- Restrições de arestas associadas às áreas selecionadas ou ao Atlas completo; busca de caminhos com Dijkstra e classificação multicritério.
- Consideração de origem, vagas simuladas, mobilidade, necessidade de acessibilidade e animais. Caminhada experimental somente; sem rota veicular ou acessibilidade real confirmada.
- Orientações e fila demonstrativa de auxílio com SQLite, idempotência, protocolo, prioridade e auditoria; solicitação explícita, sem despacho ou reserva automática. Não enviar dados pessoais reais.

### Fachada TerritorialAgent
- Encadeia o relatório original de Impacto na solicitação de Locais Seguros, conferindo evento, estação, cenário, Atlas e bloqueios.
- Preserva relatórios completos, estados e limitações. Não inventa abrigos, trajetos ou valores para preencher o contrato legado.
- Não cria pedidos de auxílio, não publica alertas e não executa o modelo de previsão.

### Adaptador de previsão
- Recebe o nível atual em cm e as séries `mid`, `lower`, `upper` (seis valores cada em metros), converte para cm, acrescenta t=0 e gera horizontes 0,60,...,360 min.
- Exige ambiente `simulation`, `river.id=serafim_proenca`, ponto `PONTO_SERAFIM_PROENCA_01`, leitura válida, diagnóstico `OK`, evento e timestamp com fuso, mapeamento confirmado explicitamente.
- Rejeita dados ausentes, negativos, não finitos, intervalos incoerentes, cenários/estações desconhecidos. `ForecastAdapterError` deve bloquear o ciclo territorial; não reutilizar resultado antigo como atual.
- Não distribui `prob` global pelos horizontes e não utiliza `ttc` como tempo físico de chegada da água.

## 5. Integração proposta — Agente de Previsão (Etapa 05B–05D)

Responsáveis pela Previsão e Territorial devem acordar a localização/importação do módulo e o contrato antes de ativar a integração.

Diagnóstico no commit base e confirmado localmente em 10/12/2026:
- [`../src/agentes/forecasting-agente/previsao.py`](../src/agentes/forecasting-agente/previsao.py) contém erro de sintaxe na linha 12 (`TODO` sem comentário).
- `src/agentes/__init__.py` e `src/orquestrador.py` importam `.previsao` de caminhos diferentes, ambos inexistentes no diagnóstico. O diretório `forecasting-agente` contém hífen; acordar caminho importável ou mecanismo explícito de compatibilidade.
- `predict()` no código analisado ainda contém projeção linear provisória. O arquivo `.keras` e o notebook não demonstram execução integrada do LSTM. Não substituir o modelo sem alinhamento com o responsável.

### Contrato mínimo a confirmar

| Campo | Origem / unidade | Acordo proposto |
|---|---|---|
| `river.id` | Simulador | `serafim_proenca` |
| `ponto_id` | Monitoramento | `PONTO_SERAFIM_PROENCA_01` |
| `nivel_atual_cm` | Monitoramento | centímetros relativos ao sensor |
| `leitura_valida`, `diagnostico_sensor` | Monitoramento | `true` e `OK` para processar |
| `mid`, `lower`, `upper` | Previsão | 6 valores em metros, +1h a +6h; confirmar a referência vertical comum |
| `event_id`, `issued_at` | Supervisor | ID consistente e timestamp com fuso |
| `environment` | Supervisor | `simulation` explícito |
| `prob` | Previsão | confirmar significado, escala e calibração; não repetir automaticamente por horizonte |
| `ttc` | Previsão | não usar como chegada física da água |

Mapeamento lógico proposto (confirmado **somente no teste**):

`serafim_proenca` → `PONTO_SERAFIM_PROENCA_01` → `WOKWI-RIO-01`.

Não é calibração de estação física. Não associar Anhumas, Quilombo, Atibaia ou outros cenários ao Atlas do piloto. Confirmar também limites de nível e tratamento de falhas, modelo não carregado, previsão desatualizada e dados insuficientes.

A saída do adaptador segue `ForecastRequest` (modelo em [`agents/territorial/models.py`](agents/territorial/models.py)). Exemplo reduzido e sintético, com apenas dois pontos para ilustrar o esquema; o adaptador efetivo produz sete:

```json
{
  "event_id": "EVT-DEMO-006",
  "station_id": "WOKWI-RIO-01",
  "issued_at": "2026-11-25T10:00:00-03:00",
  "environment": "simulation",
  "measurement_reference": "relative_sensor_cm",
  "points": [
    {"horizon_minutes": 0, "level_cm": 100},
    {"horizon_minutes": 60, "level_cm": 160, "low_level_cm": 150, "high_level_cm": 170}
  ]
}
```

Critérios de aceite propostos: corrigir sintaxe/importações com o responsável, demonstrar a inferência efetiva (ou identificar explicitamente o stub), confirmar unidades/horizontes/referência, testar leituras válidas e inválidas, confirmar o mapeamento do piloto e executar Monitoramento → Previsão → adaptador → Territorial com APIs configuradas. Preservar os 159 testes de referência.

## 6. Integração proposta — Supervisor (Etapa 06)

O `OrquestradorHidrologico.executar_ciclo()` ainda usa `RiskAssessmentAgent.evaluate()` e campos legados (`areas`, `pop_total`, `main`, `alt`, `route`, `t_car` etc.). A prévia de Comunicação consome inclusive nome e endereço de abrigo. Não substituir a classe diretamente: o novo contrato é diferente e não garante que uma recomendação exista.

### Fluxo de referência

Exemplo proposto para execução **depois** de resolver os imports e acordar o mapeamento; não é o código atualmente conectado ao Supervisor:

```python
from src.agentes.territorial_forecast_adapter import normalize_forecast, ForecastAdapterError
from src.agentes.territorial import TerritorialAgent

# Dados fornecidos pelo ciclo, sem origens/perfis inventados.
try:
    forecast = normalize_forecast(
        river=river,
        dados_monitoramento=saida_monitoramento,
        dados_previsao=saida_previsao,
        event_id=event_id,
        issued_at=issued_at,
        environment=environment,
        mapping_confirmed=mapeamento_aprovado,
    )
except ForecastAdapterError:
    resultado_territorial = None  # ciclo bloqueado; apresentar indisponibilidade
else:
    resultado_territorial = TerritorialAgent().analyze(
        scenario_id=river['id'], forecast=forecast,
        origin=origem_simulada, profile=perfil_simulado,
    )
# Consumir apenas dados válidos do evento atual; nunca disparar alertas reais.
```

`origin` aceita `None` ou `{"longitude": ..., "latitude": ...}`. `profile` aceita `party_size`, `mobility`, `needs_accessible_destination`, `pets_count`; desconhecidos permanecem desconhecidos. Não inventar origem ou perfil para obter caminho. O perfil de caminhada requer necessidades de acessibilidade e animais informados para recomendação.

### Saída e interpretação

| Campo | Significado |
|---|---|
| `status` | `completed`, `partial`, `unavailable`, `invalid_input` ou `out_of_coverage` |
| `impacto` | Relatório original ou `null` |
| `locais_seguros` | Relatório original ou `null` |
| `error_code` | Código de falha ou `null` |
| `event_id` | Identificador do evento quando entrada aceita |
| `scenario_id`, `environment` | Contexto do processamento |
| `external_public_alert_permitted`, `safe_routes_confirmed`, `official_shelters_confirmed`, `operational_dispatch_enabled`, `is_hydraulic_flood_extent` | Sempre `false` nesta fachada |

- `completed`: ambos os relatórios têm contratos aceitos. Verificar `recommendation_status`, `principal` e `alternative` no segundo relatório; não equivale a rota disponível.
- `partial`: preservar somente o impacto válido; não exibir rotas antigas.
- `unavailable`: impacto indisponível/incompatível; não fabricar população zero nem destino.
- `invalid_input` / `out_of_coverage`: interromper processamento e apresentar a limitação.
- `origin_required` / `route_profile_not_supported` / `profile_incomplete` e demais estados sem rota: mostrar indisponibilidade explícita; não recorrer a abrigos/rotas legados.

### Mudanças e critérios de aceite do Supervisor

1. Acordar uma única convenção de importação Python e testar o pacote convencional antes de ativá-lo.
2. Restringir o simulador ao piloto nesta integração e isolar o estado persistido de cenários antigos.
3. Encadear Monitoramento → Previsão → adaptador → Territorial, preservando ID e instante do evento, tratar exceções e falhas de serviço. Não usar resultados obsoletos.
4. Adaptar os consumidores de `saida_risco` (Supervisor, Comunicação e interfaces); manter `risco.py` temporariamente até que todos os consumidores sejam migrados e testados.
5. Comunicação: bloquear envio público e despacho reais **inclusive após aprovação humana** quando `external_public_alert_permitted=false`; revisar também fluxos manuais e alternativos. Prévia deve estar marcada como simulação. Não converter candidatos em abrigos oficiais ou caminhos em ordens de evacuação.
6. Frontend: utilizar áreas/população/contexto reais do Atlas, distinguir ausência de dado de zero, exibir caminhos apenas como experimentais; sem tempo de carro, margem vertical ou chegada física inventados.
7. Validar cenário nominal, sensor inválido, Previsão indisponível, API 8006/8008 indisponível, origem ausente, perfil não suportado, fora de cobertura, bloqueios de comunicação e regressão dos testes. Revisão conjunta antes de merge.

## 7. APIs, execução e validação

25 operações existentes: 11 de Impacto (porta 8006) e 14 de Locais Seguros (porta 8008), incluindo dois `/health`. As chamadas principais da fachada são `POST /territorial/v2/analyze` e `POST /safe-places/recommend`. Ver catálogo completo em [APIS_AGENTE_TERRITORIAL.md](docs/APIS_AGENTE_TERRITORIAL.md).

Em Windows, usar ambiente geoespacial separado. Na raiz do repositório:

```powershell
$Docs = "$env:USERPROFILE\Documents"
$Python = "$Docs\dados-xo-el-nino\ambientes\xoelnino-geospatial\Scripts\python.exe"
$Repo = "$Docs\GitHub\xoelnino"
Set-Location "$Repo\enchentes_mvp"
& $Python -m pytest -q -p no:cacheprovider tests/test_territorial_forecast_adapter.py
& $Python -m pytest -q -p no:cacheprovider tests/test_territorial_facade.py
Set-Location "$Repo\enchentes_mvp\servicos_geoespaciais"
& $Python -m pytest -q tests
```

Os motores precisam de dependências de `requirements-territorial.txt`, `requirements-safe-places.txt`, `requirements-safe-places-graph.txt`; para coleta consultar `requirements-safe-places-collection.txt`. Para reprodução HTTP, usar o runtime original V1.1 da Issue #8, validado pelo manifesto SHA-256 de 11 arquivos (pacote externo, não versionar grafo/runtime, banco, token ou venv). Obter o pacote com o responsável; não gerar novo manifesto para encobrir divergências.

Impacto: no diretório `servicos_geoespaciais`, iniciar `python -m uvicorn agents.territorial.api:app --host 127.0.0.1 --port 8006 --workers 1`. Locais Seguros: em outro terminal, definir variáveis `SAFE_PLACES_CATALOG` (`runtime/catalogo/shelters.geojson`), `SAFE_PLACES_OPERATIONAL_SIMULATION` (`runtime/catalogo/operational_simulation.json`), `SAFE_PLACES_GRAPH_DIR` (`runtime/grafo`), `SAFE_PLACES_ACCESS_DIR` (`runtime/acessos`), `SAFE_PLACES_HELP_DB` (banco novo fora do Git) e `SAFE_PLACES_SIMULATION_TOKEN` (token local secreto); iniciar `python -m uvicorn agents.safe_places.api:app --host 127.0.0.1 --port 8008 --workers 1`. Usar o Python do ambiente geoespacial. Swagger: `http://127.0.0.1:8006/docs` e `http://127.0.0.1:8008/docs`. Não expor serviços ou tokens externamente. O validador externo original usa `--runtime`, `--motor`, `--output` e `--smoke`; o instalador de homologação automatiza o processo e registra `ResultadosParaHomologar.txt` fora do Git.

## 8. Evidências e rastreabilidade

| Indicador | Homologação de 10/12/2026 |
|---|---:|
| Testes dos motores | 109 aprovados |
| Testes da fachada | 23 aprovados |
| Testes do adaptador | 27 aprovados |
| Total | 159 aprovados, sem ignorados reportados |
| Avisos | 40 de depreciação, não impeditivos |
| Smoke original e da fachada (Etapa 04) | `passed` |
| Manifesto runtime | 11 arquivos válidos |
| Cenário de referência | 112 áreas; 6.115,90 pessoas potencialmente expostas (estimativa) |
| Grafo | 111.616 nós, 247.880 arestas dirigidas |
| Locais elegíveis na simulação | 6 |
| Status de caminho no fixture | `demonstrative_paths_only` |
| Operações HTTP | 25 |
| Teste do adaptador (05A) | `ForecastRequest` real; sem chamadas HTTP nesta subetapa |

Atlas SHA-256: `0e20ae9bc185ba966307f4617feb5eb6d49a5b5e5868dd6d4dcb447fa925bca4`; blob Git `6557f0be64140ae9e25a5fa4e87a3902d3903046`. Migração: `8ed4392ffd850b59516fcf9e84912e6380d96627`; fachada publicada: `3e246e3f99514cfe9b885bdc1f190aa65a041692`.

Os testes da fachada e do adaptador usam carregamento isolado. O modelo LSTM, a importação convencional, a integração do Supervisor e o smoke com a saída efetiva da Previsão **não foram homologados**. Os números da simulação não representam pessoas atingidas em evento real. Os dados operacionais dos candidatos são fictícios.

## 9. Documentação complementar

- [Agente Territorial — documentação consolidada](docs/AGENTE_TERRITORIAL.md)
- [Catálogo e contratos das APIs](docs/APIS_AGENTE_TERRITORIAL.md)
- [Impacto Territorial — histórico consolidado](docs/AGENTE_IMPACTO_TERRITORIAL_CONSOLIDADO.md)
- [Locais Seguros — histórico consolidado](docs/AGENTE_LOCAIS_SEGUROS_CONSOLIDADO.md)
- [Etapa 04 — fachada e importação isolada](docs/ETAPA_04_FACHADA.md)
- [Etapa 05A — adaptador de previsão](docs/ETAPA_05A_ADAPTADOR_PREVISAO.md)
- [Fixture de previsão](forecast_demo.json)

Glossário: **nó** = ponto de conexão do grafo; **aresta** = ligação dirigida entre nós; **Atlas** = conjunto geográfico de suscetibilidade e contexto; **fachada** = interface única que coordena os motores; **adaptador** = conversor de contratos; **smoke test** = teste das funcionalidades essenciais em execução; **manifesto** = inventário de integridade; **fixture** = dados fixos de teste; **fail-closed** = bloquear processamento/recomendação quando não há evidência suficiente.

Atribuição OSM: © OpenStreetMap contributors, [licença ODbL](https://www.openstreetmap.org/copyright). Fontes, metodologia, limitações e referências adicionais constam da documentação consolidada.
