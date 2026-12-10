# Atlas Territorial V2 — integração acadêmica

A V1 permanece inalterada. A V2 acrescenta dados estáticos reais e análise de cenário simulado.
Não usar para alertas públicos, decisões de evacuação ou roteamento operacional.

## Executar
Na raiz do repositório, com o ambiente virtual existente:
`python -m uvicorn agents.territorial.api:app --host 127.0.0.1 --port 8006`
Swagger: http://127.0.0.1:8006/docs. Para frontend remoto, utilizar proxy/backend autorizado;
127.0.0.1 refere-se à máquina que executa a chamada, não à máquina do colega.

## Endpoints
| Método | Rota | Retorno |
|---|---|---|
| GET | /territorial/atlas/v2/summary | Resumos V1, coleta, complemento, configuração e limitações |
| GET | /territorial/atlas/v2/streets | FeatureCollection de trechos OSM |
| GET | /territorial/atlas/v2/localities | Coleções de localidades, interseções e limites UTB |
| GET | /territorial/atlas/v2/facilities | Coleções de ensino candidato e UBS CNES |
| GET | /territorial/atlas/v2/vulnerability | FeatureCollection demográfica parcial |
| GET | /territorial/atlas/v2/areas/{area_id} | Área, demografia, UTBs, localidades, ruas e equipamentos associados |
| POST | /territorial/v2/analyze | Relatório de seleção demonstrativa, áreas ordenadas e entidades associadas |

Os quatro endpoints V1 continuam disponíveis. O POST V2 usa o mesmo ForecastRequest
da V1; enviar forecast_demo.json (JSON, não formulário). Resposta 422 para estação
desconhecida, ambiente real ou contrato inválido. Não enviar alertas externos.
O mapeamento WOKWI-RIO-01 -> serafim_proenca é lógico, não localização de sensor.
A configuração scenario.json define limiares de 150/220/300 cm (alta/média/baixa),
**propostos para demonstração, não calibrados e não aprovados pela equipe**.
Probabilidades são repassadas sem uso como gatilho. Tempo de cruzamento por interpolação
linear não é tempo de chegada da água. Não comparar cm relativos com altitudes absolutas.
A previsão de exemplo seleciona 112 áreas, não uma mancha de inundação.
Frontend: usar selected_area_ids para realçar polígonos de GET /territorial/atlas/areas.
Ruas retornadas podem incluir trechos em outras classes: selected_area_ids indica associação,
e comprimento_m representa o trecho intersectado no Atlas completo, não comprimento inundado.
UBS próximas: distância plana às áreas selecionadas, até 1 km (faixa exploratória).
Campos de cobertura demográfica indicam cobertura espacial, não cobertura populacional.
NULL é indisponível, não zero. População agregada estimada por distribuição uniforme no setor.
O Atlas arquivado tem diferença entre soma e união das áreas inferior a 0,01 m²;
somas por IDs únicos são aproximações, não contagem de pessoas individuais.

## Fontes e limitações
SGB Campinas 2015, PCJ (microbacias), IBGE Censo 2022 e CNEFE,
Prefeitura de Campinas (UTBs/UTRs PD2018), INEP Censo Escolar 2025, CNES 2026-09.
OSM: © OpenStreetMap contributors — https://www.openstreetmap.org/copyright,
ODbL 1.0. Manter dados OSM separados, atribuição e condições de redistribuição;
verificar licenças de todas as fontes antes de publicação pública.
Metadados e relatórios em atlas_v2_data. Não publicar arquivos brutos de endereços.
UTBs não são limites de bairros individuais. CNEFE fornece evidências de localidades.
Ensino: 18 registros candidatos, não 18 escolas validadas; 4 associações nominais INEP.
UBS: 69 cadastradas ativas em setembro/2026, não confirmação de funcionamento atual.
Não há cotas históricas calibradas, referência vertical da estação, tempo físico de chegada,
nem cadastro voluntário real. Idade é indicador agregado parcial, não cadastro de vulneráveis.
Esses requisitos da Issue #6 permanecem parciais/pendentes de aceite de escopo pelo mentor.

## Integração e aceite
Confirmar station_id, ambiente, unidades, horizonte, probabilidade 0–1,
limiares demonstrativos e nomes de campos com #5, #8, #7, #10 e frontend.
Não alterar comportamento V1. Testar simulação sem seleção, seleção parcial e total,
estação desconhecida, ambiente real, NULL, IDs e frontend.
O agente não determina segurança de abrigos/rotas. Não fechar a issue sem aceite explícito
das limitações ou atendimento efetivo dos requisitos restantes.


## Referência visual para o frontend

![Painel sugerido para o cenário homologado](frontend_referencia.png)

A imagem é um mockup estático; o mapa é uma captura do Atlas completo no QGIS, não uma previsão nem uma seleção dinâmica. O frontend deve calcular os cartões a partir da resposta da API e realçar os IDs selecionados no mapa. Nenhum valor deve ser fixado em código.

### Arquivos necessários

No backend/orquestrador, manter `agents/territorial/` completo (incluindo `atlas_data/`, `atlas_v2_data/`, `demo_data/`, modelos e routers), `requirements-territorial.txt` e `forecast_demo.json` para testes. O frontend **não precisa do QGIS, dos arquivos brutos ou do GeoPackage**: consome a API. Se o frontend estiver em outra máquina, configurar um proxy no backend/orquestrador ou uma URL de serviço autorizada; não usar `localhost` remoto nem abrir a API à internet sem proteção. Não alterar CORS indiscriminadamente.

### Fluxo de integração

1. Executar o serviço na porta 8006 e verificar GET `/health`.
2. Carregar GET `/territorial/atlas/areas` para as 171 geometrias GeoJSON (EPSG:4326; longitude, latitude).
3. Carregar GET `/territorial/atlas/v2/summary`, `/streets`, `/localities`, `/facilities` e `/vulnerability` (prefixo `/territorial/atlas/v2`). As coleções são GeoJSON; `localities` contém `localities`, `utb_intersections`, `utb_boundaries`; `facilities` contém `education_candidates` e `ubs_cnes_202609`.
4. Receber a previsão do #5 via orquestrador e fazer POST `/territorial/v2/analyze` com `ForecastRequest` (mesmo contrato da V1). Preservar `event_id`, `station_id`, `issued_at`, `environment`, `measurement_reference` e `points`.
5. Renderizar o relatório e associar `selected_area_ids` a `feature.properties.id_area`. Para ruas, usar `osm_id` e para UBS, `cnes`; para ensino, não assumir nome único, usar a identificação disponível na camada e as associações `area_ids`, sem tratar candidatos INEP como identidade confirmada. `area_ids` nas propriedades pode ser texto separado por vírgulas ou lista, conforme camada. Não recalcular interseções no navegador.
6. Ao clicar em um polígono, consultar GET `/territorial/atlas/v2/areas/{area_id}`; esse endpoint retorna contexto estático e UBS que intersectam a área, não a lista dinâmica de UBS próximas. Exibir as listas do POST para a seleção atual.
7. Atualizar a interface somente com a resposta do evento correspondente. Em HTTP 422, mostrar erro de contrato/estação; em falha de rede, informar indisponibilidade, não exibir zero como resultado.

### Campos para os cartões e listas

| Elemento | Campo da resposta POST | Exemplo homologado |
|---|---|---|
| Áreas selecionadas | `selected_area_ids.length` / total do Atlas | 112/171 |
| População estimada | `population_estimate` | 6.116 (arredondado só na UI) |
| Registros viários | `streets.length` | 462 |
| Ensino candidato | `education_candidates.length` | 8 |
| UBS até 1 km | `ubs_nearby_1km.length` | 8 |
| Crianças 0–4 anos | `children_0_4.estimate` | 272, parcial |
| Pessoas 60+ | `older_people_60_plus.estimate` | 1.294, parcial |
| Áreas com valor demográfico | `areas_with_value` dentro de cada indicador | 95 de 112 |
| Priorização | `areas[].threshold_crossing_minutes`, `susceptibility` | alta: 50 min; média: 111,4 min |
| Tempo físico de chegada | `physical_water_arrival_time_minutes` | null (indisponível) |

Exibir as classes `Alta`, `Media` (rótulo Média), `Baixa`. Agrupar os polígonos por classe e ordenar pela primeira ocorrência de cruzamento de limiar; classe não selecionada deve aparecer como tal. Usar vermelho, laranja e amarelo para classes de suscetibilidade, mas distinguir seleção por contorno/opacidade e rótulos. Oferecer listas de ruas, localidades/UTBs e equipamentos com filtros. Exibir distância `distance_to_selected_areas_m` para UBS e `safe_access_confirmed: false`. Não interpretar `comprimento_m` como extensão inundada ou via bloqueada. Usar `null` como "não disponível", nunca como zero. Mostrar `is_partial` e os contadores de áreas; cobertura de área não é cobertura de pessoas. Manter o aviso permanente "Simulação acadêmica — não é previsão hidráulica nem alerta público" e a atribuição OSM.

### Exemplo de consumo (JavaScript, no backend/proxy ou origem autorizada)

```js
async function analisarTerritorio(baseUrl, forecast) {
  const response = await fetch(`${baseUrl}/territorial/v2/analyze`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(forecast)
  });
  if (!response.ok) throw new Error(`Agente territorial: HTTP ${response.status}`);
  return response.json();
}
function indicadores(report, atlas) {
  const fmt = n => n == null ? "Indisponível" :
    new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0}).format(n);
  return {
    areas: `${report.selected_area_ids.length}/${atlas.features.length}`,
    populacao: fmt(report.population_estimate),
    vias: report.streets.length,
    ensino: report.education_candidates.length,
    ubs: report.ubs_nearby_1km.length,
    criancas: fmt(report.children_0_4.estimate),
    idosos: fmt(report.older_people_60_plus.estimate)
  };
}
```

### Glossário para apresentação

- **Polígono de suscetibilidade:** área delimitada no mapa onde o terreno apresenta propensão a inundação, alagamento e assoreamento, segundo a classificação SGB de 2015. Não significa área atualmente inundada. São 171 feições após recorte e tratamento.
- **Registro viário:** trecho cadastrado do OpenStreetMap associado espacialmente à área suscetível; uma rua pode possuir vários trechos. São 905 registros no Atlas, com 265 nomes distintos normalizados; não são 905 ruas únicas. Interseção 2D não comprova bloqueio.
- **UTB:** Unidade Territorial Básica, recorte municipal de planejamento da base PD2018; não equivale necessariamente ao limite individual de um bairro. Foram obtidas 19 siglas e 20 denominações intersectadas. Localidades CNEFE são evidências de nomes de localidades, não limites oficiais.
- **CNES:** Cadastro Nacional de Estabelecimentos de Saúde. No recorte de setembro de 2026, são 69 UBS cadastradas ativas em Campinas; oito ficam a até 1 km das áreas selecionadas no cenário de teste. Cadastro não comprova funcionamento atual ou acesso seguro.
- **Registros de ensino:** 18 endereços classificados como ensino no CNEFE (IBGE 2022), com quatro associações nominais preliminares ao Censo Escolar INEP 2025. Não são 18 escolas oficialmente geolocalizadas e verificadas. O cenário seleciona oito candidatos.
- **Demografia:** estimativas parciais, por interseção de setores do IBGE, de crianças de 0 a 4 anos e pessoas de 60 anos ou mais; não correspondem a cadastros individuais nem a uma contagem de vítimas.

### Homologação local em 05/12/2026

Commit `9882261` publicado na branch `feature/issue-6-impacto-territorial-v1`, segundo o log de execução. 17 testes aprovados, 40 avisos de descontinuação, 9 GETs com HTTP 200, 11 rotas disponíveis no Swagger. A resposta POST `EVT-DEMO-006` confirmou 112 áreas (12 alta, 100 média), população 6115,899728, 462 registros viários, 8 registros de ensino candidatos, 8 UBS próximas, crianças 271,772159 e idosos 1293,783604 (ambos com valores em 95/112 áreas, parciais). A integração ponta a ponta entre máquinas/agentes e o aceite de escopo ainda estão pendentes.

### Exportar o JSON sem corrupção de caracteres no Windows PowerShell 5.1

Com a API executando, na raiz do repositório:

```powershell
$Destino = "$env:USERPROFILE\Documents\dados-xo-el-nino\processados\homologacao_atlas_v2\analise_territorial_v2_demo_utf8.json"
& curl.exe --fail --silent --show-error `
    -H "Content-Type: application/json" `
    --data-binary "@forecast_demo.json" `
    --output $Destino `
    "http://127.0.0.1:8006/territorial/v2/analyze"
if ($LASTEXITCODE -ne 0) { throw "Falha ao exportar JSON" }
$Analise = Get-Content -LiteralPath $Destino -Raw -Encoding UTF8 | ConvertFrom-Json
$Analise.osm_attribution
$Analise.streets | Where-Object { $_.osm_id -eq "78698973" } | Select-Object nome
```

Esperado: `© OpenStreetMap contributors ...` e `Rua João Quaiati` (se a fonte original estiver íntegra). O JSON exportado anteriormente apresentava mojibake, possivelmente na decodificação HTTP pelo PowerShell. Se a nova exportação continuar com caracteres corrompidos, verificar o arquivo GeoJSON de origem antes de fazer qualquer substituição global.

## Entregável acadêmico e materiais de apoio

- [Documento do Agente de Impacto Territorial (Google Docs)](https://docs.google.com/document/d/1WnvJltaQrh1BED5NFsgpeIZVtWbuGy2DRnOhD5ILcLc/edit) — seção independente, preparada para incorporação ao entregável da equipe. O acesso depende das permissões no Google Drive.
- [Proposta de frontend](frontend_referencia.png) — mockup estático, mapa do Atlas completo.
- [Vídeo: construção do Atlas Territorial no QGIS (MP4)](xo_el_nino_atlas_territorial_video.mp4) — apresentação narrada com capturas reais das etapas; não é gravação de uma sessão ao vivo.
- [Roteiro do vídeo](ROTEIRO_VIDEO.md)

## Adaptações propostas para aceite acadêmico da Issue #6

A implementação pode ser integrada imediatamente, sem que isso represente aceite integral da issue. Solicitar aos mentores validação explícita dos seguintes pontos:

1. Associação lógica do station_id simulado WOKWI-RIO-01 ao território real de Campinas; sem estação física, coordenadas ou referência vertical da medição.
2. Seleção por limiares demonstrativos não calibrados (150/220/300 cm), em substituição às cotas históricas de inundação calibradas; probabilidade de transbordamento informativa, não usada como gatilho.
3. Priorização pelo tempo de cruzamento do limiar, não pelo tempo físico de chegada da água. Não há modelagem da propagação da cheia a montante/jusante.
4. UTBs e localidades CNEFE como referências territoriais, não limites oficiais individuais de bairros. Interseção 2D de vias não comprova inundação ou bloqueio.
5. Registros de ensino candidatos, com conferência nominal INEP; UBS cadastradas no CNES, sem confirmação de atividade atual ou segurança de acesso.
6. Estimativas agregadas e parciais de crianças e idosos em vez de cadastro voluntário de pessoas vulneráveis.

Manter a Issue #6 aberta até decisão sobre o escopo adaptado ou atendimento dos requisitos originais. Homologação ponta a ponta ainda pendente. Não usar resultados para alertas externos, evacuação real ou certificação de rotas/abrigos.
