# Arquitetura da solução — Xô El Niño

**Equipe Orthos | Residência em IA | Entregável das semanas 7 e 8 — 11/12/2026**

Referência de inspeção: [`main` em 10/12/2026, commit `2ec6289259c85a46baaa510079352ea713d7fc9b`](https://github.com/jhenyferssouza/xoelnino/commit/2ec6289259c85a46baaa510079352ea713d7fc9b). A arquitetura de destino está descrita separadamente do fluxo efetivamente ligado nesse commit. A incorporação do Territorial pelo [PR #6](https://github.com/jhenyferssouza/xoelnino/pull/6) não implica integração ponta a ponta. O protótipo é acadêmico; não é um sistema operacional de alerta ou evacuação da Defesa Civil.

## 1. Visão geral

O Xô El Niño organiza a análise hidrológica em quatro agentes especializados, sob coordenação de um Supervisor/Orquestrador: Monitoramento, Previsão, Territorial e Comunicação. O objetivo é apoiar a interpretação de níveis da água, exposição potencial e alternativas experimentais de acolhimento, com revisão humana. A solução separa aquisição, inferência, análise geoespacial, comunicação e interfaces. Não utiliza agentes autônomos para autorizar evacuação.

![Arquitetura acordada: quatro agentes, base de conhecimento geoespacial e Telegram](XoElNino_Arquitetura.png)

**Leitura do diagrama:** arquitetura acordada pela equipe para a entrega de 11/12/2026, incluindo a base de conhecimento geoespacial (RAG na nomenclatura do desenho) e a API externa Telegram. O diagrama representa o fluxo pretendido, não uma comprovação de homologação ponta a ponta. A referência de cinco minutos e os limiares ilustrados correspondem à configuração de referência da simulação anterior; na main consultada os limiares são parametrizados por rio. O indicador de transbordamento é heurístico; as áreas representam exposição potencial e os caminhos são experimentais. O ESP32/Wokwi é a referência de telemetria e os painéis são protótipos Streamlit. O consumo efetivo da API Telegram deve ser comprovado pela responsável de Comunicação.

## 2. Fluxo atualmente conectado na main (AS-IS)

```mermaid
flowchart LR
  S[Simulação Streamlit] --> O[Supervisor]
  O --> M[Monitoramento]
  M --> P[Previsão LSTM ou fallback]
  P --> R[RiskAssessmentAgent legado]
  R --> C[Prévia de comunicação]
  C --> D[Console Defesa Civil: revisão humana]
  D --> U[Interface cidadão: simulação]
  O --> J[(Estado JSON)]
  C --> J
```

`simulacao.py` chama `OrquestradorHidrologico.executar_ciclo()`. O Supervisor obtém o estado simulado, configura os limiares conforme o rio, chama os agentes e devolve `monitoramento`, `previsao`, `risco` e `comunicacao`. O `risco.py` legado devolve dados pré-configurados e população zero; não utiliza o Atlas para calcular exposição. O orquestrador gera prévia `BLOCKED_AWAITING_HUMAN_APPROVAL`, sem chamar o disparo automático. O método `_dispatch` de Comunicação registra `SENT` localmente; não comprova transporte nem entrega por Telegram. A UI de Defesa Civil permite autorização simulada, portanto a integração futura deve respeitar os bloqueios territoriais inclusive após aprovação humana.

## 3. Arquitetura alvo (TO-BE)

```mermaid
flowchart TB
  S[Simulador / telemetria de referência] --> O[Supervisor / Orquestrador]
  O --> M[1 Monitoramento]
  O --> P[2 Previsão]
  O -.-> A[Adaptador da previsão]
  O --> C[4 Comunicação]
  M --> P
  P -.-> A
  subgraph T[3 Agente Territorial]
    A --> F[TerritorialAgent: fachada Python]
    F --> I[Impacto Territorial: API 8006]
    I --> L[Alternativas e auxílio: API 8008]
    L --> F
    B[(Base de conhecimento geoespacial / RAG: Atlas, catálogo, grafo e acessos)] --> I
    B --> L
    Q[(SQLite: auxílio simulado)] --- L
  end
  F -.-> O
  C --> D[Console Defesa Civil: revisão humana]
  D --> U[Interface cidadão em simulação]
  C -.-> TG[Telegram Bot API: sendMessage]
  TG -.-> DC[Canal da Defesa Civil: destino autorizado de teste]
  O --> J[(Estado JSON e registros)]
```

As setas tracejadas indicam as conexões ainda não homologadas no fluxo completo. Os dois motores territoriais são um único agente lógico, não dois agentes adicionais. A API externa de Telegram não exige alterar o Territorial nem adicionar a Overpass em runtime; dados OSM foram coletados previamente e processados localmente.

## 4. Componentes, ferramentas e contratos

| Componente | Implementação e entradas | Saídas / responsabilidade | Situação |
|---|---|---|---|
| Telemetria | ESP32/Wokwi como referência; `simulacao.py` fornece nível simulado em m convertido em cm | Nível relativo e condições de falha/taxa | Ligação física e periodicidade não verificadas na main |
| Monitoramento | `src/agentes/monitoramento.py`, regras Python, `ConfigMonitoramento` | `nivel_atual_cm`, taxa, validade, diagnóstico, estado; limiares dependem do rio | Chamado pelo Supervisor |
| Previsão | `src/agentes/forecastagente/previsao.py`, Keras/TensorFlow, joblib, pandas; janela de 5 dias × 13 atributos | `mid`, `lower`, `upper` em m, seis horizontes; `prob`, `ttc`, `status`, `factors` | Código do modelo e fallback presentes; execução integral não revalidada nesta revisão |
| Adaptador territorial | `src/agentes/territorial_forecast_adapter.py`; valida cenário, leitura, estação, unidades e fuso | ForecastRequest, nível atual + seis horizontes em cm/min | Homologado isoladamente; conexão ao Supervisor pendente |
| Fachada Territorial | `src/agentes/territorial.py`; duas chamadas HTTP locais | `status`, `impacto`, `locais_seguros`, `error_code`, indicadores de segurança | Homologada isoladamente e incorporada à main |
| Base de conhecimento geoespacial (RAG no desenho) | Atlas e camadas GeoJSON, catálogo, grafo GraphML, acessos; recuperação por IDs, atributos e operações espaciais | Contexto estruturado para os dois motores, sem busca vetorial ou LLM demonstrados | Bases e recuperação locais homologadas nos motores |
| Motor de Impacto | FastAPI/Pydantic; Atlas e enriquecimento GeoJSON; Shapely/PyProj | POST `/territorial/v2/analyze` :8006 — relatório de exposição potencial | 11 operações; motor homologado |
| Motor de alternativas | FastAPI, NetworkX/Dijkstra, catálogo e grafo; SQLite para auxílio | POST `/safe-places/recommend` :8008 — candidatos/caminhos experimentais e justificativas | 14 operações; motor homologado |
| Supervisor | `src/orquestrador.py`, chamadas Python diretas | Orquestra o ciclo e agrega saídas; ainda usa legado | Troca para o Territorial proposta |
| Comunicação | `src/agentes/comunicacao.py`, perfis, antifadiga, minutas e auditoria SHA-256 | Registros de comunicação e revisão humana | Presente; evidência da integração externa a confirmar |
| Telegram | Telegram Bot API via HTTPS; operação prevista `sendMessage`, token protegido, `chat_id` do canal autorizado | Boletins periódicos identificados como SIMULAÇÃO para o canal da Defesa Civil | Canal definido pela equipe; chamada e publicação não verificadas nesta revisão |
| Interfaces | Streamlit: `simulacao.py` (8501), `defesa_civil.py` (8502), `usuario.py` (8503) | Simulação, revisão, apresentação ao cidadão | Código presente; migração ao contrato territorial pendente |

A Previsão estima o delta diário com LSTM e distribui uniformemente o resultado em 24 horas para exibir +1h a +6h. Não são seis previsões independentes. `prob` é indicador heurístico de risco, não probabilidade calibrada. Os limites inferior e superior são faixas de incerteza aproximadas, não IC 95% comprovado. O histórico padrão é do Guaíba; não há validação de transferência para Campinas. O fallback linear é identificado em `factors`. O adaptador não propaga `prob` global como probabilidade por horizonte.

## 5. Dados, serviços e implantação

### Base de conhecimento geoespacial (RAG na arquitetura)

A denominação RAG adotada no desenho descreve a função de recuperar conhecimento geográfico previamente preparado para fundamentar as respostas do agente. Os motores consultam o Atlas de suscetibilidade, camadas populacionais e temáticas (IBGE, SGB, OSM, INEP, CNES), catálogo de candidatos, grafo e hipóteses de aproximação. A API 8006 seleciona áreas e recupera atributos por identificadores e operações espaciais; a API 8008 consome o relatório territorial e consulta catálogo, grafo e restrições para produzir alternativas experimentais. Os dados são locais e versionados, com manifesto e hashes.

Tecnicamente, é recuperação estruturada e determinística de conhecimento geoespacial; não há evidência de embeddings, banco vetorial, recuperação semântica ou modelo de linguagem gerando respostas a partir do contexto. Portanto, não se afirma que exista RAG generativo clássico (Retrieval-Augmented Generation). A nomenclatura do desenho não altera os motores nem acrescenta endpoints.

### Dados e execução

- **Preparação offline do Territorial:** QGIS/Python, SGB, IBGE, PCJ, Prefeitura, INEP, CNES e OSM. Overpass/Geofabrik na coleta; Atlas, catálogo e grafo são produtos locais. O runtime externo ao Git contém catálogo, grafo, hipóteses de aproximação e manifesto; não é substituído por consulta online.
- **Artefatos de ML:** `best_lstm_optimized.keras`, `scaler_X_lstm.pkl`, `scaler_y_lstm.pkl`, `guaiba-dataset-feat.csv` no diretório da Previsão. Treinamento é separado da inferência; a arquitetura não afirma monitoramento MLOps automatizado, retreino ou deploy em nuvem.
- **Persistência:** `.estado_hidroalerta.json` para estado compartilhado e auditoria da interface; SQLite local para auxílio e operação fictícia do motor territorial; não é banco central de produção.
- **Implantação local:** três processos Streamlit e dois serviços Uvicorn/FastAPI locais (8006/8008) quando o Territorial estiver em execução. Requer ambiente Python compatível e runtime homologado, além de dependências e artefatos do modelo. Não há comprovação de implantação em produção.
- **API externa definida:** Telegram Bot API na camada de Comunicação, para boletins periódicos ao canal da Defesa Civil. Contrato previsto: requisição HTTPS `sendMessage`, com `chat_id` e `text`; bot com permissão de publicar no canal autorizado. Manter token em variável de ambiente, nunca em código, logs ou Git. Verificar `ok`, `result.message_id` e horário da resposta; aceitação pela API não comprova leitura. Periodicidade e evidências de execução devem ser confirmadas pela responsável. Overpass permanece uma API de coleta, não dependência obrigatória a cada evento.

## 6. Governança, falhas e fronteiras de segurança

O Supervisor deve validar identidade do evento, estação, cenário, unidades, integridade da previsão e hash do Atlas, preservando respostas parciais. O piloto territorial é `serafim_proenca`, estação lógica `WOKWI-RIO-01`, referência `relative_sensor_cm`. Os cenários legados Quilombo/Atibaia/Anhumas não podem ser associados automaticamente. A seleção de suscetibilidade não representa mancha de inundação nem ETA físico da água.

- Falha de sensor: sinalizar diagnóstico; não inventar nível nem liberar análise territorial incompatível.
- Falha de modelo: fallback linear identificado, conforme implementação da Previsão; sem inferir confiança calibrada.
- Falha territorial: `invalid_input`, `out_of_coverage`, `unavailable` ou `partial`; não substituir por valores fictícios do legado apresentados como dados reais.
- Ausência de origem/perfil compatível: sem caminho; destinos e caminhos experimentais nunca certificados.
- Telegram (fluxo institucional): separar boletim técnico de alerta público; enviar apenas a destino de teste autorizado, com marcação SIMULAÇÃO, sem dados pessoais ou instruções reais de evacuação. Timeout, limites, prevenção de duplicidade, registro de resposta e falhas. Segredos em variáveis de ambiente fora do Git. Não usar alertas públicos reais, mesmo com revisão humana, enquanto flags do Territorial forem falsas. Revisão humana (HITL, Human-in-the-Loop) é necessária, mas não suficiente para liberar informação operacional.

O componente de Comunicação possui auditoria por hash SHA-256, que auxilia na verificação de integridade do registro; não comprova entrega, assinatura digital nem imutabilidade do armazenamento. Princípios LGPD: minimização, finalidade, controle de acesso, dados fictícios para teste e proteção de segredos. A avaliação ética formal e testes com usuários são entregáveis próprios, não declarados concluídos neste documento.

## 7. Evidências e critérios de aceite

Nos checkpoints territoriais de 10/12: **159 testes aprovados** (109 motores, 23 fachada, 27 adaptador); 25 operações HTTP documentadas; 11 arquivos de runtime verificados; 112 áreas selecionadas e 6.115,90 pessoas estimadas no cenário EVT-DEMO-006; 6 candidatos elegíveis. Smoke dos motores e fachada aprovados; o adaptador foi validado isoladamente contra o contrato do motor. Não se trata de 159 testes ponta a ponta de toda a solução nem validação operacional.

Antes de declarar integração completa: (1) confirmar cenário e referência da estação; (2) executar a previsão efetiva e validar saída; (3) adaptar Supervisor e interfaces para o Territorial, preservar estados de falha; (4) executar o ciclo inteiro com APIs locais; (5) homologar envio de boletim Telegram ao destino de teste autorizado, registrando resposta HTTP e identificador/estado de entrega quando disponível, sem credenciais ou dados pessoais; (6) simular falhas e confirmar bloqueio de alertas reais; (7) repetir regressão e atualizar documentação. Frequência de envio e evidências de integração ficam a cargo de Comunicação. Os cinco minutos e limiares do desenho são referências da simulação anterior, não parâmetros universais nem comprovação de ligação de ThingSpeak na main.

## 8. Decisões arquiteturais

| Decisão | Justificativa | Contrapartida |
|---|---|---|
| Quatro agentes, Supervisor central | Responsabilidades claras e coordenação dos contratos | Adaptar consumidores e tratar falhas entre módulos |
| LSTM e fallback identificado | Aproveita modelo treinado sem ocultar indisponibilidade de insumos | Verificar atualidade, transferência de domínio e calibração |
| Dois motores sob uma fachada | Preservar componentes homologados e modularidade | Runtime externo e dois serviços locais |
| Dados geográficos processados previamente | Reprodutibilidade e independência de rede em cada evento | Atualização controlada das bases |
| Comunicação externa separada | Demonstrar integração de serviço sem comprometer processamento local | Consentimento/destino autorizado, credenciais, limites, evidência de entrega |
| Revisão humana e limites explícitos | Evitar transformar simulação em orientação operacional | Não autoriza disparos reais até validação e governança adequadas |

## 9. Referências rastreáveis

- [Google Docs — Arquitetura da Solução, entrega de 11/12/2026](https://docs.google.com/document/d/1j6EybbyQpKB8WBqJoRHjK70E9Xmg0IBlKGCX0XcfmmI/edit).
- [Telegram Bot API — sendMessage](https://core.telegram.org/bots/api#sendmessage) (referência do contrato previsto, não evidência de execução).

- [Supervisor](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/src/orquestrador.py) e [risco legado](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/src/agentes/risco.py).
- [Monitoramento](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/src/agentes/monitoramento.py) e [README da Previsão](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/src/agentes/forecastagente/README_agenteprevisao.md).
- [Documentação Territorial](servicos_geoespaciais/README.md) e [contratos](servicos_geoespaciais/docs/APIS_AGENTE_TERRITORIAL.md) (caminhos relativos ao diretório `enchentes_mvp`).
- [Comunicação](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/src/agentes/comunicacao.py), [simulação](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/simulacao.py), [console](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/defesa_civil.py) e [cidadão](https://github.com/jhenyferssouza/xoelnino/blob/2ec6289259c85a46baaa510079352ea713d7fc9b/enchentes_mvp/usuario.py).
- © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright .
