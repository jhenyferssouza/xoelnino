# Etapa 05 — Fila de auxílio e orientações

Escopo: protótipo acadêmico local, sem dados pessoais reais, despacho, reserva ou alerta. Os
estabelecimentos geográficos não são abrigos oficiais. A prioridade é uma regra experimental,
não triagem médica ou classificação real de emergência.

## Contrato
Os sete endpoints novos exigem `X-Simulation-Token` (token de pelo menos 32 caracteres,
definido pela variável SAFE_PLACES_SIMULATION_TOKEN). Todos os corpos de novas operações
contêm `environment: "simulation"`. Mantenha a API em 127.0.0.1 e um worker. Não exponha
publicamente: o token único de laboratório não substitui autenticação individual, autorização
por papéis, TLS, governança, segurança de dados ou integração oficial.

| Método | Rota | Função |
|---|---|---|
| POST | /safe-places/help-requests | Cria protocolo UUID idempotente, com relatório territorial e perfil fictício |
| GET | /safe-places/help-requests | Lista ordenada, filtros event_id e status, limit/offset |
| GET | /safe-places/help-requests/{request_id} | Consulta protocolo e histórico |
| PATCH | /safe-places/help-requests/{request_id} | Transição de estado com expected_version |
| GET | /safe-places/operational-status | Consulta atributos operacionais simulados efetivos |
| PATCH | /safe-places/shelters/{candidate_id}/status | Altera disponibilidade, capacidade e ocupação hipotéticas |
| POST | /safe-places/guidance | Lista de itens e orientações gerais conforme perfil |

As sete rotas da Etapa 04 permanecem. `/recommend` consulta os overrides do SQLite por
requisição, sobre a base validada em cache, e informa `effective_operational_snapshot_sha256`.
`routing-status` continua informando os hashes das entradas originais.
`/shelters` preserva atributos reais desconhecidos (NULL). Use `/operational-status` para
o estado simulado, nunca para disponibilidade real. Não há reserva ou alteração automática
da ocupação quando um destino é classificado ou uma solicitação é criada.

## Fila
POST: `client_request_id` UUID gerado pelo cliente, `territorial_report` com contrato da
Issue #6, `profile` com contrato anterior, `urgency` low/medium/high, `reason` em
mobility_support/no_demonstrative_path/transport_support/other_simulated_need.
A mesma chave e o mesmo conteúdo semântico retornam o protocolo existente (HTTP 201,
`idempotent_replay=true`); conteúdo divergente retorna 409.
Prioridade: urgência autodeclarada simulada 10/30/60; +25 mobilidade reduced/wheelchair/assisted;
+10 necessidade de destino acessível. Ordenação: pontuação decrescente, criação UTC crescente,
ID como desempate. Não presume vulnerabilidade real. Filtros permitem listar somente pendentes.
Estados: pending -> in_progress -> completed; cancelamento de pending/in_progress;
estados terminais não reabrem. expected_version inicial 1, incrementa a cada transição.
Histórico de criação e mudanças registrado em SQLite. Sem nomes, telefones, endereços,
coordenadas ou relatório integral na tabela; use somente dados fictícios, inclusive event_id.
Não há despacho nem atendimento efetivo. O frontend só cria pedido após ação explícita.

## Operacional
Campos da alteração: `environment`, `expected_version`, `available`, `capacity`, `occupancy`.
Versão inicial 0, ocupação de 0 até capacidade. Overrides vinculados ao hash canônico dos
registros simulados originais; alteração da base exige novo banco. Acessibilidade e animais
continuam atributos fictícios do fixture. A classificação utiliza a fotografia efetiva do estado,
sem garantias de disponibilidade posterior. Registro de auditoria das mudanças.
Não publicar SQLite nem token no GitHub. A variável SAFE_PLACES_HELP_DB deve conter caminho
absoluto externo ao repositório. Sem essa variável, as rotas da fila retornam 503 e o
roteamento anterior continua usando o fixture estático. Banco indisponível quando configurado
bloqueia a atualização e a recomendação, sem fallback silencioso.

## Orientações
Corpo: `environment`, `profile`, `recommendation_status` (mesmos estados da Etapa 04).
Devolve lista genérica de itens, adaptações por mobilidade/animais e indicação de oferecer
pedido de auxílio simulado. Não fornece rotas acessíveis confirmadas, nem cria pedidos
automaticamente. As orientações oficiais prevalecem.

## Homologação
Use banco novo e descartável, token local, arquivo requisicao_evento.json da Etapa 04.
Execute `scripts/safe_places/test_helpdesk_local.py --stage4-request <arquivo> --output <nova pasta>`.
O teste cria duas solicitações fictícias, verifica ordenação, idempotência, transições e
auditoria, gera orientação, altera temporariamente disponibilidade do principal e verifica
a exclusão na recomendação seguinte. Restaura os valores operacionais, mantendo auditoria
e incremento de versão. Para repetir, inicialize outro banco vazio. Nenhum serviço externo acionado.

## Limitações e aceite
Prioridade e regras são propostas não validadas pela Defesa Civil. Permanecem indisponíveis
cota hidráulica absoluta, margem vertical calibrada, tempo real de chegada da água, abrigos
oficiais, acessibilidade real, condições viárias em tempo real e despacho autorizado.
A fila é local, SQLite e token único; não é serviço de emergência. Não utiliza cadastro
voluntário real nem reserva vagas. O aceite acadêmico das adaptações deve ser discutido
com os mentores antes de concluir a Issue #8.
