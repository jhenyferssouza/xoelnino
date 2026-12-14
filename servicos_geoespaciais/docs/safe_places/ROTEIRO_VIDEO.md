# Vídeo — Agente de Locais Seguros

Primeira versão, voz sintetizada em português brasileiro (eSpeak), com filtro passa-altas/baixas, compressão e normalização de loudness. Duração aproximada: 2 min 22 s. Montagem com capturas reais e mockup estático, não gravação ao vivo.

[Google Drive](https://drive.google.com/file/d/1C-REZJeflAS-xxEO1JmNTFqoqKJSho1_/view?usp=drivesdk)

## 01  |  Proposta de integração

Olá, pessoal! Esta é uma primeira proposta para o Agente de Locais Seguros, aproveitando o Atlas já desenvolvido para o Impacto Territorial. A ideia é compartilhar a infraestrutura geográfica e facilitar a integração entre os agentes do projeto Xô El Niño.

## 02  |  Preparação geográfica

Utilizamos o Open Street Map para identificar equipamentos candidatos a acolhimento e construir a rede viária. O recorte local reduziu o tamanho do arquivo regional em noventa e nove vírgula setenta e nove por cento, permitindo processar os dados sem depender de consultas externas.

## 03  |  Grafo e restrições

Um grafo é uma representação da rede de circulação. Os nós são pontos de conexão e as arestas são ligações direcionadas entre esses pontos. Cruzamos cada segmento com o Atlas Territorial e identificamos possíveis nós de aproximação aos destinos. Esses conectores não são acessos confirmados.

## 04  |  Motor de recomendação

O agente recebe o relatório territorial e aplica as restrições correspondentes. O algoritmo de Dijkstra calcula caminhos sobre o grafo. A classificação considera distância, vagas simuladas e aproximação geométrica. Ao alterar as áreas restritas ou a disponibilidade simulada, as alternativas podem mudar.

## 05  |  Integração por API

A integração entre os dois agentes foi homologada. A API disponibiliza contexto, recomendação, orientações e fila demonstrativa de auxílio. O orquestrador poderá encaminhar o relatório territorial, a origem e o perfil familiar, mantendo o token das operações protegidas no servidor.

## 06  |  Frontend e próximos passos

Esta é uma sugestão de interface para aproveitar o que já foi desenvolvido. O mapa apresenta o cenário demonstrativo e os caminhos calculados até nós de aproximação. Não são rotas seguras confirmadas nem abrigos oficiais. Precisamos alinhar as adaptações com os mentores e validar a integração com os demais componentes. Obrigado!