# Vídeo — construção do Atlas Territorial

Apresentação narrada com capturas reais, não gravação de tela ao vivo. Voz sintetizada em português brasileiro.

## 01  /  Objetivo do agente

O Xô El Niño utiliza um agente de impacto territorial para relacionar previsões simuladas do nível da água a informações geográficas reais. Neste vídeo, vamos acompanhar a construção do Atlas de Serafim e Proença, em Campinas.

Legenda: O Atlas reúne dados reais do território para uma simulação acadêmica de impacto territorial.

## 02  /  Delimitação do cenário

Primeiro, carregamos a hidrografia e a base de microbacias P C J. Selecionamos quatro microbacias que intersectam a hidrografia de interesse. Esse recorte define o cenário geográfico de estudo.

Legenda: Quatro microbacias PCJ selecionadas por interseção com a hidrografia de interesse.

## 03  /  Suscetibilidade

Em seguida, utilizamos a carta de suscetibilidade do Serviço Geológico do Brasil. Corrigimos geometrias inválidas, cruzamos as áreas com as microbacias e classificamos cento e setenta e um polígonos. As cores representam a suscetibilidade estática, não uma inundação prevista.

Legenda: SGB 2015: 171 polígonos após correção e interseção. Vermelho: alta; laranja: média; amarelo: baixa.

## 04  /  Altimetria

O modelo digital de terreno foi recortado para o cenário. Cada pixel tem cinco metros de lado. A representação em cores facilita a leitura das diferenças de elevação. Altitude do terreno não é o mesmo que nível relativo do sensor.

Legenda: Modelo de elevação recortado, pixels de 5 m; altitudes aproximadas de 577 a 761 m.

## 05  /  População

Cruzamos os polígonos com os setores censitários do IBGE. A população é estimada proporcionalmente à área intersectada, assumindo distribuição uniforme dentro de cada setor. O Atlas possui uma estimativa de cerca de treze mil novecentos e trinta e um habitantes nas áreas suscetíveis.

Legenda: IBGE Censo 2022: população estimada por proporção da área dos setores censitários intersectados.

## 06  /  Ruas, ensino e UBS

Acrescentamos os trechos viários do Open Street Map, os endereços de ensino do cadastro do IBGE e as unidades básicas de saúde do CNES. Há novecentos e cinco registros viários, dezoito registros candidatos de ensino e sessenta e nove unidades básicas cadastradas em Campinas.

Legenda: Ruas OSM, ensino CNEFE e UBS CNES. Interseção e proximidade não comprovam bloqueio ou acesso seguro.

## 07  /  UTBs e demografia

A base municipal de unidades territoriais básicas complementa as localidades. Os indicadores demográficos estimam crianças de zero a quatro anos e pessoas com sessenta anos ou mais. Valores ausentes permanecem nulos, e não são tratados como zero.

Legenda: UTBs: recortes municipais de planejamento. Demografia parcial: crianças de 0 a 4 anos e pessoas com 60 anos ou mais.

## 08  /  Integração pela API

As informações foram disponibilizadas em uma API. O agente recebe a previsão de uma estação simulada e utiliza limiares demonstrativos para selecionar áreas. Dezessete testes automatizados passaram. O tempo de cruzamento do limiar não é o tempo físico de chegada da água.

Legenda: FastAPI: sete novas rotas V2 e quatro V1 preservadas. 17 testes aprovados.

## 09  /  Resultado para o frontend

No cenário de homologação, foram selecionadas cento e doze áreas, com população estimada de seis mil cento e dezesseis habitantes. O frontend pode apresentar os indicadores, as áreas e os equipamentos associados. Trata-se de uma demonstração acadêmica, sem calibração hidráulica e sem autorização de alerta público.

Legenda: 112 áreas selecionadas; 6.116 habitantes estimados; 462 registros viários; 8 candidatos de ensino e 8 UBS próximas.