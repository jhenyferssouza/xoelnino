python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py

## Agente de previsão LSTM

### Estrutura e artefatos

A implementação única de `ForecastingAgent` está em
`src/agentes/forecastagente/previsao.py`. O pacote `agentes` e o orquestrador
importam essa classe diretamente. Os artefatos ficam ao lado do módulo:

- `best_lstm_optimized.keras`: modelo Keras.
- `scaler_X_lstm.pkl` e `scaler_y_lstm.pkl`: normalizadores usados no treinamento.
- `guaiba-dataset-feat.csv`: histórico diário com as features já calculadas.

Os caminhos são resolvidos a partir de `__file__`, não do diretório de onde o
Streamlit foi iniciado. O modelo é carregado sem o estado de compilação e sua
forma é validada na inicialização: entrada `(batch, 5, 13)` e saída `(batch, 1)`.
Os scalers são arquivos serializados por `joblib`; a versão de
`scikit-learn` correspondente está fixada em `requirements.txt`.

### Entrada e processamento

O alvo da LSTM é `target_delta`: a variação do nível do rio no próximo registro
diário. A janela de entrada são cinco dias consecutivos, com estas 13 features
na ordem do treinamento:

1. `River level m`
2. `taxa_subida`
3. `level_lag_1`
4. `level_lag_2`
5. `media_movel_3d`
6. `Rain mm`
7. `chuva_acum_3d`
8. `chuva_acum_7d`
9. `Pressure hPa`
10. `var_pressao_24h`
11. `Humidity %`
12. `Max wind km/h`
13. `amplitude_termica`

O orquestrador prioriza `river_state["historico_diario_modelo"]`, quando
presente. Caso contrário, o agente usa as cinco linhas finais de
`guaiba-dataset-feat.csv`. As linhas precisam incluir `Date`, as features acima,
valores numéricos finitos e datas consecutivas. A coluna `target_delta` do CSV
é o alvo de treinamento e não é usada como feature de entrada.

Para fornecer uma janela diária atualizada, o estado do rio pode receber os
últimos cinco registros já preparados:

```python
river_state["historico_diario_modelo"] = (
    df_features[["Date", *ATRIBUTOS_PREDITORES]]
    .tail(5)
    .to_dict(orient="records")
)
```

Para inferir, o agente escala a janela com `scaler_X_lstm.pkl`, executa o modelo
e reverte a escala do resultado com `scaler_y_lstm.pkl`. O delta diário previsto
é distribuído uniformemente por 24 para produzir os seis pontos horários
exibidos. Esses pontos são uma interpolação do delta diário, não seis previsões
horárias independentes.

Quando `receding=True`, as projeções não aumentam. Se, além disso, a taxa for
não positiva e o nível atual estiver abaixo da cota de atenção, o resultado
inclui `status=encerrado_label` (padrão: `Encerrado (Pós-Inundação)`).

### Integração e saídas

`simulacao.py` inclui `src` no caminho de importação. Em cada ciclo,
`OrquestradorHidrologico` instancia o agente, passa os dados de monitoramento e
o histórico diário opcional, e entrega o retorno como `dados_previsao` para
`RiskAssessmentAgent.evaluate()`.

O retorno do agente de previsão contém:

| Campo | Conteúdo |
| --- | --- |
| `mid` | Seis níveis projetados, em metros, para +1h a +6h. |
| `upper`, `lower` | Limites da faixa de incerteza para cada ponto. |
| `prob` | Indicador heurístico de risco de transbordamento, limitado a 2–99; não é uma probabilidade calibrada pela LSTM. |
| `ttc` | Texto aproximado: “Sem risco iminente” ou uma estimativa fixa de tempo até a cota crítica. |
| `status` | `encerrado_label` quando as condições de encerramento são satisfeitas; caso contrário, `None`. |
| `factors` | Origem das features, delta diário previsto e indicação de recessão ou fallback. |
| `origem_dados_monitoramento` | Dados recebidos do agente de monitoramento. |

No caminho LSTM, `prob` usa o maior `mid` em relação à cota de transbordamento.
No fallback, é uma estimativa linear baseada na taxa do sensor. `upper`/`lower`
usam uma margem fixa maior quando `sensor_fail=True`. Em recessão, o delta
projetado é forçado a não crescer; `status` recebe `encerrado_label` somente se
`receding=True`, a taxa for não positiva e o nível atual estiver abaixo da cota
de atenção.

Se o modelo, scalers ou histórico válido não estiverem disponíveis, o agente
inclui o motivo em `factors` e usa uma projeção linear baseada na taxa do sensor.
Se o CSV existir, mas estiver malformado, o carregamento falha explicitamente.
O CSV fornecido é histórico (termina em 2026-10-31), não uma fonte de telemetria
ao vivo; para previsões com dados atuais, o estado do rio deve receber um
`historico_diario_modelo` atualizado.

**Limite atual:** o orquestrador passa `dados_previsao` ao agente de risco, mas
`src/agentes/risco.py` ainda não usa esses campos para calcular áreas afetadas,
ETA ou população. Essa lógica territorial permanece pendente no agente de risco.

### Sugestão de integração para o agente de risco territorial e defesa civil

O ponto de integração já existe em
`RiskAssessmentAgent.evaluate(river, dados_monitoramento, dados_previsao)`.
O orquestrador passa o retorno completo do agente de previsão em
`dados_previsao`; não é necessário chamar a LSTM novamente no agente de risco.

Sugestão de uso dos campos:

- `mid`: série de seis níveis previstos em metros. Compare cada ponto com o
  nível de impacto local para calcular o primeiro cruzamento.
- `upper` e `lower`: limites em metros para apresentar a incerteza do horário
  estimado; não são probabilidades.
- `prob`: indicador global heurístico de transbordamento. Não deve ser tratado
  como probabilidade calibrada nem usado isoladamente para autorizar alertas.
- `ttc`: texto aproximado para exibição. Não o analise para calcular ETA; use
  `mid` e os limites numéricos.
- `status`: quando igual a `Encerrado (Pós-Inundação)`, sinaliza o estado de
  encerramento produzido pelo agente de previsão.
- `factors`: explicações para exibição/auditoria. São textos, não campos para
  lógica de decisão.

Para calcular o ETA de cada área, a equipe de risco precisa definir um limiar
local em metros (por exemplo, `cota_impacto_m`). Os objetos atuais de
`river["areas"]` não têm esse limiar, então ele deve ser acrescentado ou obtido
de uma relação territorial validada; não se deve presumir que a cota global do
rio representa automaticamente o impacto de cada rua.

Fluxo sugerido para cada área:

1. Se o nível atual já atingiu o limiar local, definir `eta=0`.
2. Caso contrário, encontrar o primeiro índice de `mid` que atinge o limiar.
   Como cada índice representa uma hora, converter o índice para minutos
   (`hora * 60`), unidade esperada pelo painel de Defesa Civil.
3. Se nenhum ponto cruza o limiar, manter `eta=None` para compatibilidade com
   a UI e, idealmente, incluir um estado separado como
   `sem_cruzamento_no_horizonte` para diferenciar “não cruza em seis horas” de
   “não há risco”.
4. Usar `upper`/`lower` para qualificar a incerteza do ETA, sem substituir a
   previsão central nem ocultar o intervalo.