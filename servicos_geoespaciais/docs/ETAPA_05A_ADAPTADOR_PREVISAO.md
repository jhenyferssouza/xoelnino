# Etapa 05A — Adaptador de previsão (isolado)

Base: fachada V1.1 homologada em 10/12/2026, 23 + 109 testes e smoke integrado. Esta etapa não ativa o Supervisor nem altera a previsão dos colegas.

## Contrato
- Entrada: `river.id=serafim_proenca`, ambiente `simulation`, mapeamento explicitamente confirmado, ponto de monitoramento `PONTO_SERAFIM_PROENCA_01`, leitura válida e diagnóstico `OK`, evento e timestamp com fuso.
- Saída do formato legado: `mid`, `lower`, `upper`, seis valores em metros (+1h a +6h). O adaptador converte para centímetros e utiliza o nível atual do monitoramento em t=0. Rejeita intervalos incoerentes, dados ausentes, não finitos, cenários e pontos desconhecidos.
- A associação ao identificador lógico `WOKWI-RIO-01` é uma proposta exclusiva da simulação, não calibração de estação física. `mapping_confirmed=True` só deve ser utilizado em teste ou após acordo da equipe.
- `prob` legado representa uma estimativa global não calibrada; não é distribuída pelos horizontes. `ttc` legado não representa chegada física da água. Nenhum deles é usado para selecionar áreas.
- Erros geram `ForecastAdapterError`; o futuro consumidor deve bloquear o ciclo territorial, nunca reutilizar recomendação anterior como atual.

## Pendências encontradas no commit 8ed4392
`src/agentes/__init__.py` importa `.previsao`; arquivo observado em `src/agentes/forecasting-agente/previsao.py`. O `src/orquestrador.py` importa `.previsao` de outro caminho. O arquivo de previsão contém uma linha TODO sem comentário, sintaticamente inválida; a função predict ainda contém projeção linear provisória. A presença de um arquivo .keras não demonstra inferência LSTM integrada.

Alinhar caminho e importações com o responsável, corrigir sintaxe no arquivo de origem com sua anuência, validar contrato/unidades e modelo real, restringir simulador ao piloto e isolar estado persistido. Só depois conectar ao Supervisor e testar comunicação sem alertas reais. Nenhum desses arquivos existentes é alterado na etapa 05A.
