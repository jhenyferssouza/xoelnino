# Xô El Niño - Sistema Multiagente de Apoio à Defesa Civil

O **Xô El Niño** é um sistema multiagente de monitoramento hidrológico, previsão de enchentes e apoio à tomada de decisão para a Defesa Civil.

O projeto integra telemetria IoT simulada, uma rede neural recorrente **LSTM** para projeção de nível de rios (+1 h a +6 h), cruzamento territorial (base IBGE) e uma camada de governança auditável (**SHA-256**) com disparo oficial de alertas e triagem de pedidos de socorro.

## Arquitetura Multiagente

O fluxo é coordenado pelo `orquestrador.py` em 4 agentes especializados localizados em `enchentes_mvp/src/agentes/`:

1. **Agente 1 — Monitoramento:** Valida leituras dos sensores IoT, aplica filtro de ruído em 3 camadas (faixa física, bloqueio de picos/*outliers* e suavização temporal), calcula a taxa de variação ($\text{cm/min}$) e classifica o estado da bacia (*Normal, Atenção, Alerta, Emergência*).
2. **Agente 2 — Previsão e Risco:** Executa inferência na rede neural **LSTM** (`best_lstm_optimized.keras`, janela de 5 dias e 13 *features*), projetando o nível de **+1 h a +6 h** com intervalo de confiança (**IC 95%**) e probabilidade de transbordo. Possui *fallback* linear automático caso o artefato do modelo não esteja disponível.
3. **Agente 3 — Impacto Territorial:** Cruza a cota prevista com dados geoespaciais/censitários do **IBGE** e serviços em `servicos_geoespaciais/` para estimar ruas afetadas, tempo estimado de chegada da água (ETA), população exposta, vulneráveis e abrigos seguros.
4. **Agente 4 — Comunicação e Governança:** Redige minutas acessíveis (com leitura em áudio via *Web Speech API*), aplica controle anti-fadiga (*cooldown*), exige revisão com senha operacional e selo **SHA-256**, dispara boletins via **Telegram Bot API** e ranqueia a fila de resgate por urgência e vulnerabilidade.

## Interfaces do MVP

* **Simulador IoT (`simulacao.html`):** Permite injetar cenários de subida/recuo do rio e falhas de sensores para testar o comportamento do sistema em tempo real.
* **Painel da Defesa Civil (`defesa_civil.html`):** Exibe régua telemétrica, curva preditiva (Plotly), alertas sonoros (*Web Audio API*), revisão/autorização de alertas com senha (**SHA-256**) e fila priorizada de despacho de viaturas.
* **App do Cidadão (`usuario.html`):** Interface mobile-first com notificações em tempo real, leitura em voz alta (*Web Speech API*), rota segura até o abrigo mais próximo (Google Maps) e pedido de resgate com 1 toque via GPS (OpenStreetMap / Nominatim).

## Estrutura de Diretórios

```text
xoelnino/
├── data/                        # Conjuntos de dados 
│   ├── src/
│   │   ├── agentes/             # Agentes especializados do sistema
│   │   └── orquestrador.py      # Orquestrador central do fluxo multiagente e trava HITL
│   ├── tests/                   # Testes automatizados (ex.: testes territoriais)
│   ├── web/
│   │   ├── defesa_civil.html    # Painel do operador da Defesa Civil
│   │   ├── simulacao.html       # Interface de simulação / telemetria
│   │   └── usuario.html         # Interface mobile do cidadão
│   ├── .env                     # Variáveis de ambiente locais do MVP
│   ├── .estado_hidroalerta.json # Persistência local do estado das bacias
│   ├── api.py                   # API REST / servidor principal
│   ├── defesa_civil.py          # Backend/rotas do painel da Defesa Civil
│   ├── simulacao.py             # Backend/rotas da simulação
│   └── usuario.py               # Backend/rotas da interface do cidadão
├── servicos_geoespaciais/       # Serviços e utilitários geoespaciais
├── venv/                        # Ambiente virtual Python
├── .env                         # Variáveis de ambiente na raiz
├── .gitignore                   # Arquivos ignorados pelo Git
├── README.md                    # Documentação principal
└── requirements.txt             # Dependências Python do projeto
```

## Pré-requisitos

* **Python 3.10+** (recomendado 3.10 ou 3.11 para compatibilidade com TensorFlow/Keras)
* *(Opcional)* Token e Chat ID de um bot do **Telegram** caso deseje testar o disparo real de boletins.

## Passo a Passo para Rodar Localmente

### 1. Clone o repositório

```bash
git clone https://github.com/SEU-USUARIO/xoelnino.git
cd xoelnino
```

### 2. Crie e ative o ambiente virtual na raiz do projeto

No **Windows (PowerShell)**:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

No **Linux / macOS**:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente *(Opcional — Telegram)*

Caso deseje habilitar o envio real de alertas para o canal da Defesa Civil no Telegram, configure os arquivos `.env` (tanto na raiz quanto em `enchentes_mvp/`, conforme a necessidade do ambiente) com as seguintes chaves:

```env
TELEGRAM_BOT_TOKEN=seu_token_aqui
TELEGRAM_CHAT_ID=seu_chat_id_aqui
```

*(Certifique-se de que todos os arquivos `.env` estejam listados no `.gitignore` para evitar o envio de credenciais ao repositório).*

### 5. Inicie a aplicação

Entre na pasta `enchentes_mvp` e execute o servidor principal:

```bash
cd enchentes_mvp
python api.py
```

*(Caso utilize Uvicorn diretamente para a API FastAPI, execute `uvicorn api:app --reload --host 0.0.0.0 --port 8000` ou o módulo correspondente em `defesa_civil.py`, `simulacao.py` e `usuario.py`).*

### 6. Acesse as interfaces no navegador

Com o servidor rodando, abra as três telas em abas separadas para simular o fluxo completo:

1. **Simulador IoT:** `http://localhost:8000/simulacao`
2. **Painel da Defesa Civil:** `http://localhost:8000/defesa-civil`
3. **Interface do Cidadão:** `http://localhost:8000/usuario`

## Roteiro Rápido de Teste (End-to-End)

1. Na aba **`/simulacao`**, selecione um preset crítico (ex.: **Alerta** ou **Emergência**) para o *Ribeirão Quilombo*.
2. Vá para **`/defesa-civil`**, ative o áudio no painel e observe o alerta sonoro, a curva preditiva (+1 h a +6 h) e a minuta gerada.
3. Marque a confirmação de revisão humana, informe a senha operacional do plantão e clique em **Autorizar** (o sistema registrará o selo **SHA-256** e disparará o alerta).
4. Abra **`/usuario`**, confira o alerta recebido, teste a leitura em áudio e a rota até o abrigo seguro.
5. Ainda em **`/usuario`**, envie um **Pedido de Resgate** marcando uma prioridade (ex.: *mobilidade reduzida*) e verifique a entrada imediata no topo da fila de despacho na aba **`/defesa-civil`**.

## Ética, Segurança e LGPD

* **Human-in-the-Loop (HITL):** Nenhum alerta público é disparado automaticamente sem aprovação explícita e senha do plantonista.
* **Auditoria Criptográfica:** Todas as decisões (autorizar, reter, revogar) geram um hash **SHA-256** único e rastreável.
* **Privacidade:** O mapeamento territorial utiliza dados demográficos agregados por setor censitário (**IBGE**). Coordenadas GPS só são coletadas mediante acionamento voluntário do botão de pedido de socorro.

## Equipe

* Jhenyfer Souza
* Carlos Mandelle
* Maria Stella
* Luiz Comenale
* Fabio Ortolan
* Marcio Alexandre