# Etapa 04 — Fachada TerritorialAgent

Base homologada: `8ed4392ffd850b59516fcf9e84912e6380d96627`.

A classe `src.agentes.territorial.TerritorialAgent` agrega os motores HTTP locais
8006 e 8008, sem modificar suas 25 operações. Nesta etapa recebe uma previsão
já normalizada, no contrato de `forecast_demo.json`, e cenário explícito
`serafim_proenca`. Não converte dados legados nem associa estações automaticamente.

Interface: `analyze(scenario_id=..., forecast=..., origin=None, profile=None,
restriction_mode='event_selected', min_destination_distance_m=50)`.
Retorna `impacto`, `locais_seguros`, `status`, `error_code` e bloqueios de segurança.
`completed` significa que os dois serviços responderam com contratos coerentes;
não significa que existe caminho disponível. Consulte `recommendation_status`.
`partial` preserva impacto válido, sem recomendações; `unavailable` indica falha
no impacto; `invalid_input` e `out_of_coverage` impedem chamadas indevidas.
O relatório original é enviado ao segundo motor. Não há rotas ou abrigos fictícios,
despacho, alertas, escrita na fila, ou novos endpoints. A interface não é operacional.

`risco.py`, `orquestrador.py` e as interfaces legadas ficam inalterados. Não ligar a
fachada ao orquestrador antes de adaptar os consumidores e bloquear comunicação
real mesmo após aprovação humana. Etapa 05: contrato monitoramento/previsão,
conversão de unidades e mapeamento explícito do piloto. Etapa 06: Supervisor e
consumidores, com regressão e bloqueio de comunicações. Etapa 07: frontend e auxílio.

Homologação: executar os testes da fachada, os 109 testes dos motores e o smoke
com runtime original e fixture sintética. Os resultados do novo código devem ser
registrados no Windows; a migração anterior não certifica esta implementação.

## Revisão V1.1 — isolamento da homologação
O pacote legado `src.agentes` executa `__init__.py` e tenta importar
`.previsao`, que estava ausente no caminho esperado no commit de referência.
Os testes da fachada e `Validar-Fachada.py` carregam diretamente o arquivo
`territorial.py` via `importlib.util.spec_from_file_location`, sem alterar
o inicializador nem criar um módulo fictício. O carregamento isolado valida
a fachada e as chamadas HTTP, mas não valida a importação convencional do
pacote nem a integração do Supervisor. Corrigir e testar os imports reais
com o responsável pela Previsão antes da ativação do agente (Etapas 05/06).
