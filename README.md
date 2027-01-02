# Mileto, a Central do Setor Elétrico

### [Abrir a central](https://miguel-thales.github.io/central-setor-eletrico/)

Consulta única aos dados abertos de ONS, CCEE e ANEEL para a mesa de trading e o research, com a operação do sistema dia a dia, do intercâmbio à água de cada usina, carga líquida e PLD hora a hora estimados para os próximos dias, índices climáticos, previsão de chuva, de temperatura e de carga para 15 dias, previsão de chuva e de temperatura para os próximos meses e a comparação com anos de similaridade.

O site se refaz sozinho a cada duas horas, no GitHub, sem depender de nenhum computador ligado. O alto da página diz quando foi a última atualização e, se houver, qual fonte falhou. Cada gráfico, mapa e tabela traz a data e a hora da rodada do modelo ou até onde vai o dado.

A gota com o raio, no canto da página, abre o menu, que fica preso à esquerda até você clicar nela de novo. No celular ele cobre a página e fecha quando você escolhe. O botão **Imagem**, em cada gráfico e mapa, faz um PNG com título, legenda, fonte, data e endereço do site, para copiar, baixar ou enviar.

Página independente, sem vínculo com ONS, CCEE ou ANEEL. Confira na fonte antes de usar em contrato. Nada aqui é recomendação de compra ou venda de energia.

## Como o site se mantém

| Rotina | O que faz | Quando |
|---|---|---|
| [Atualizar o site](.github/workflows/atualizar.yml) | Baixa só o que mudou nas fontes, refaz as contas e publica. Se uma fonte falhar, o site sai com o último dado bom dela | Chamada pelo relógio e a cada mudança no código, depois dos testes |
| [Relógio](.github/workflows/relogio.yml) | Espera duas horas, chama a atualização e recomeça | O tempo todo |
| [Vigia](.github/workflows/vigia.yml) | Religa o relógio se ele parou. Uma vez por dia confere o site e falha se algo estiver errado | Cinco vezes por dia |

- **Por que um relógio próprio:** o agendador do GitHub atrasa horas. Em dezembro de 2026, os horários marcados do monitor de teleconexões rodaram de 5 a 9 horas depois. O relógio usa a espera do ambiente `relogio` (Settings > Environments > relogio > Wait timer, 120 minutos), que não atrasa nem ocupa máquina. O agendador fica só para a vigia.
- **Aviso por e-mail:** quando a vigia falha, o GitHub avisa quem mantém o repositório. Ela falha se o site ficar 12 horas parado, se uma fonte passar três dias sem resposta ou se uma série não montar, o que costuma ser mudança no formato do arquivo. O que só a fonte resolve ela repete uma vez por semana. O deck do DESSEM é exceção, porque a central faz a conta sem ele: se o site da CCEE nunca aceitar a rede do GitHub, a vigia não reclama; se aceitar e parar, ela avisa uma vez por semana.
- **Uma vez por ano, à mão:** no fim de dezembro, acrescente a `referencias/limites_pld.csv` o piso e os tetos do PLD do ano seguinte, que a ANEEL publica em despacho. A vigia avisa a partir do dia 26 se a linha faltar. O resto não pede nada.
- **Atualizar na hora:** em Actions, abra Atualizar o site e clique em Run workflow. Leva uns três minutos.
- **Mudar o código:** abra uma PR. Os testes rodam nela e de novo na `main`, antes de o site sair. Para ensaiar a atualização inteira sem publicar, rode Atualizar o site escolhendo o ramo da PR. O ensaio não deixa cópia do site para baixar: o que o GitHub guarda de um repositório público, qualquer um baixa.
- **Pausar:** em Actions, desligue Relógio e Vigia. Para voltar, religue os dois e rode a Vigia.
- **Onde ficam os dados:** os arquivos baixados ficam no cache do GitHub, entre uma atualização e outra. Se ele se perder, a seguinte baixa tudo de novo, cerca de 1,2 GB. O que nenhuma fonte guarda vai para o repositório: as rodadas antigas da previsão sazonal, em `referencias/previsoes/`; a temperatura medida de cada mês, em `referencias/temperatura/`; o PLD que a central estimou para cada dia antes de o preço sair, em `referencias/pld_estimado/`; e o que cada versão do arquivo de ENA por bacia do ONS dizia dos últimos dias, em `referencias/ena_versoes/`. O deck do DESSEM fica só no cache, resumido em 8 kB por dia.

### O que só existe na versão local

Exportar em Excel, abrir e filtrar os arquivos do catálogo, dar pesos próprios em Anos de similaridade, ver as séries horárias além dos últimos 12 meses e a pasta `externos/`, para dados seus. **Nada de `externos/` vai para o site nem para o repositório.**

## Usar na sua máquina

Baixe o repositório (Code > Download ZIP) e dê dois cliques em `iniciar.bat`. Na primeira vez ele instala as bibliotecas em `%USERPROFILE%\.central-energia\venv` e abre `http://localhost:8055`. Precisa do Python 3.11 ou mais novo. A primeira carga baixa cerca de 1,2 GB, quase tudo do ONS; os arquivos maiores são resumidos na chegada e só o resumo fica no disco.

Com a janela aberta, a central procura arquivos novos a cada três horas. O ONS costuma publicar por volta das 19h. O botão **Atualizar** faz isso na hora.

### Abrir para a mesa

1. Em `config.toml`, mude `rede_local` para `true`.
2. Reinicie e autorize o acesso quando o Firewall do Windows perguntar.
3. Os colegas abrem `http://<nome-do-seu-computador>:8055`.

Não há senha: quem estiver na mesma rede vê tudo, inclusive o que estiver na pasta `externos/`. Para uso permanente, peça à TI uma máquina que fique ligada.

## O que tem em cada página

| Página | Para que serve |
|---|---|
| Mesa | Fatos do dia por assunto, do PLD à chuva prevista, e a situação de CMO, PLD, ENA, EAR e carga por subsistema, sempre contra uma referência |
| Fora do comum | Varredura de bacias, reservatórios e séries: o que está nos extremos já vistos nesta época do ano e os recordes dos últimos 30 dias |
| Operação do dia | O que o ONS programou e o que aconteceu: carga, geração por fonte, troca entre as regiões, reservatórios e água vertida, por dia e por hora |
| Intercâmbio e limites | Quanto passa em cada caminho entre as regiões, quanto podia passar e o que isso fez com o preço |
| Diagramas das usinas | Cada rio com as usinas na ordem da água: quanto chega, quanto gera, quanto verte e o nível, no dia e nas últimas 24 horas |
| Mapa 3D das usinas | As usinas no lugar de cada uma, sobre a imagem de satélite ou o relevo: água, reservatório ou geração, com o contorno das bacias e filtro por bacia |
| Entenda a operação | O que é cada conceito, com exemplos que você mexe e os números do dia |
| Hidrologia | EAR e ENA por subsistema, REE e bacia; matriz de ENA desde 2000; reservatórios com volume, vazão e quanto cada um representa do armazenamento do subsistema |
| ENA | A ENA bruta de cada ano hidrológico sobre os mesmos dias, com filtro de submercado, bacia, usina, mês e ano, em MWmed ou % da MLT; os últimos nove dias; as dez bacias que mais mudaram de um dia para o outro e as dez que o ONS mais corrigiu; de que bacia veio a mudança e a posição do ano desde 2000 |
| Chuva observada | Mapas da chuva das últimas 24 horas e dos últimos 3, 7 e 14 dias pelo MERGE, com a média de cada bacia escrita nela, a soma e o dia a dia por bacia, e a anomalia do GEFS e do ECMWF: o que cada um previa menos o que caiu |
| Carga e geração | Ano contra ano, geração por fonte, dia médio hora a hora e intercâmbio |
| Carga líquida | A carga global menos eólica e solar: estimativa por dia e por hora até o 14º dia, com a folga e, até a sexta-feira, com a previsão do deck do DESSEM; o que já se mediu por subsistema, por que mudou e a rampa do fim da tarde |
| Programa do dia | O que o ONS programou na véspera, por fonte e meia hora; por que cada térmica entra; o corte já programado; a carga medida contra a programada |
| Térmicas | Ordem de mérito, motivo do despacho e CVU por usina |
| Sobra de energia | Água vertida com máquina disponível e corte de eólicas e solares: quanto, em que hora, por quê, onde e o efeito no PLD |
| PLD e CMO | PLD por dia e por hora, CMO semi-horário (DESSEM) e semanal (DECOMP), contra o piso e o teto |
| PLD estimado | O PLD dos próximos dias em cada submercado, por hora e na média do dia, tirado da carga líquida e do custo marginal do DESSEM: mediana, valor esperado, faixa e chance de sair do piso; e o quanto a conta costuma errar |
| CVU previsto | O próximo ajuste do CVU conjuntural e do estrutural da CCEE, usina a usina, para seis PMOs: o que vem da cotação, do dólar e do imposto, a faixa, o teste contra os arquivos que a CCEE já publicou e os previstos para baixar no mesmo formato dela |
| Forma do preço | PLD por hora e mês, horas caras e baratas, horas no piso, o preço que cada fonte recebe e a diferença entre submercados |
| Projeção do PMO | PLD esperado nos cenários do NEWAVE até 2030, o que mudou de uma edição para outra, as premissas e quanto a projeção errou |
| GSF | GSF do MRE por mês, inclusive o corrente, e quanto custa a quem vendeu toda a garantia física |
| Regulatório | Busca nas decisões da Diretoria da ANEEL, expansão, leilões, tarifas, bandeiras e limites do PLD |
| Chuva, 15 dias | Por bacia e semana operativa no GEFS e no ECMWF, o que mudou desde a rodada anterior, mapas, dia a dia e quanto confiar |
| Temperatura, 15 dias | Mapas de calor por subsistema, pelas cidades da previsão de carga do DESSEM e pelas 20 mais populosas; mapas do país; a relação com a carga; quanto confiar |
| Campos meteorológicos | Os sistemas do tempo que o GFS e o ECMWF põem na América do Sul em 14 dias: mapas de altos, médios e baixos níveis, frentes, ciclones, jatos, Alta da Bolívia, VCAN e corredor de umidade (ZCAS); em que dias cada um aparece e quanta chuva leva a cada bacia; e o que segura a chuva: onde o ar desce, bloqueio e alta subtropical |
| Carga, 15 dias | Carga por dia e por semana operativa com a temperatura prevista, como o mês deve fechar, quanto vale 1 °C e quanto confiar |
| Chuva, meses | Chuva por bacia nos modelos sazonais, mapas e a ENA que combina com ela |
| Temperatura, meses | Diferença para a média em cada mês, por subsistema, cidade e mapa, no NMME e nos modelos europeus |
| El Niño e índices | O episódio atual contra os do passado e a previsão, mapa do mar, quadro de índices |
| Clima e ENA | Cada índice por mês, mapa de correlação, episódios passados |
| Anos de similaridade | Quais anos desde 1970 mais se parecem com o atual em ENA e temperatura do mar, a ENA, a EAR e a chuva que vieram depois e se a comparação acertou no histórico |
| Séries | Qualquer série, com agregação, comparação de anos, CSV e Excel |
| Catálogo | Os conjuntos dos três portais; abre, filtra e exporta arquivos Parquet e CSV |
| Fontes | O que foi conferido, o que falhou e até quando vai cada série |

## Preço, operação e carga

### O que é dado e o que é conta da central

| Página | Dado publicado | Conta da central |
|---|---|---|
| ENA | ONS: ENA diária por subsistema, por bacia e por reservatório, com a MLT | A soma das usinas de cada bacia, o % da MLT de um período, a posição entre os anos e quanto o ONS corrigiu de um arquivo para o outro |
| Operação do dia | ONS: balanço de energia, intercâmbio, programação diária, EAR, ENA e dados hidrológicos das usinas, por dia e por hora | A energia da água vertida onde o ONS a deixa em zero, a parte dela que cabia em turbina parada e a comparação com o programa |
| Intercâmbio e limites | ONS: intercâmbio por hora, medido e programado. CCEE: deck do DESSEM | O uso de cada caminho: o que passou dividido pelo limite do deck |
| Diagramas e mapa das usinas | ONS: dados hidrológicos, reservatórios e geração por usina | A ordem das usinas no rio, em `referencias/cascata.csv`; a geração das últimas 24 horas, que é vazão vezes rendimento; o máximo de cada usina nas turbinas |
| Programa do dia | ONS: programação diária, eólica e solar previstas para o programa, API de carga programada e verificada | A fonte de cada conjunto no corte programado: quem tem geração prevista entre 0h e 4h é eólica |
| Sobra de energia | ONS: energia vertida turbinável e geração não realizada por restrição (constrained-off), desde 2024 | A soma das três parcelas e o cruzamento com o PLD da mesma hora |
| Forma do preço | CCEE: PLD horário. ONS: balanço de energia por hora | O preço que cada fonte recebe: o PLD de cada hora ponderado pela geração dela |
| Projeção do PMO | ONS: simulação final do NEWAVE, em média e percentis dos cenários, desde a edição de dezembro de 2025. ANEEL: limites do PLD | O PLD esperado |
| GSF | ONS: geração hidráulica. CCEE: garantia física sazonalizada do MRE | O GSF e o custo da diferença |
| Campos meteorológicos | GFS e ECMWF: vento, altura, temperatura, umidade, pressão, movimento vertical e chuva | Os sistemas, achados por regra, a parte da chuva de cada um e o que está por cima das bacias onde o ar desce |
| Carga, 15 dias | ONS: carga por dia e API de carga. GEFS e ECMWF: temperatura | A previsão inteira |
| Carga líquida | ONS: balanço de energia por hora, carga programada, eólica e solar previstas para o programa. GEFS e ECMWF: vento. ANEEL: lugar e potência dos parques. CCEE: deck do DESSEM | A subtração e tudo o que vem depois do último programa do ONS |
| PLD estimado | CCEE: PLD horário e CMO do DESSEM. ANEEL: limites do PLD | A estimativa inteira |
| CVU previsto | CCEE: CVU conjuntural, revisado e estrutural. EIA: Brent, diesel, Henry Hub e projeção mensal. ACER: GNL. Comissão Europeia: óleo combustível. Banco Mundial: carvão. Banco Central: dólar, euro e IPCA. BLS: CPI-U | A fórmula de cada usina, a previsão e o teste |
| Fora do comum | As séries da própria central | A posição entre os anos e os recordes |

### Operação do sistema

- **O que segue do IPDO.** As páginas trazem o que o informativo diário do ONS traz, montado com os dados abertos: programado e verificado, intercâmbios, reservatórios e os diagramas com afluente, defluente e vertimento. O informativo sai de manhã com números provisórios; os dados abertos fecham um ou dois dias depois. Por isso os dois podem diferir.
- **As últimas 24 horas** vêm do arquivo por hora, que o ONS publica sem conferir. A central descarta leitura repetida e usina que copia o número de outra. Usinas do Sul costumam chegar algumas horas depois das outras.
- **Água vertida em energia.** O ONS deixa em zero a energia vertida de várias usinas que vertem, como Jupiá e Ilha Solteira. Quando o valor dele fica abaixo de 20% de vazão vezes rendimento, a central usa a própria conta e avisa. Em 26/12/2026 isso levou o total do SIN de 22,3 para 26,1 GWmed.
- **Os limites vêm do deck do DESSEM,** restrição por restrição, meia hora por meia hora: Norte e Nordeste para o Sudeste, Nordeste para o Sudeste, Norte e Nordeste entre si, Sudeste e Sul, e as linhas de Belo Monte. O portal do ONS não os publica. A central guarda um dia por dia desde a primeira coleta; antes dela, só mostra o limite que não muda ao longo do dia.
- **O limite é o do plano, e não o do tempo real.** Na operação o ONS o refaz conforme as usinas e as linhas do momento, e por isso o medido pode passar dele por algumas horas.
- **O máximo de cada usina nas turbinas** é o maior dia dela nos últimos dez anos, sem os casos isolados. Não é o engolimento de projeto.
- **O mapa 3D** é desenhado no próprio navegador, sem biblioteca nem serviço de mapa. Em computador sem placa de vídeo compatível, abre um mapa plano com os mesmos números. O relevo tem a altura exagerada, para se ver; as posições são as que o ONS publica.
- **As bacias do mapa.** Treze têm contorno, o do IBGE, e as outras só entram na lista do filtro. A bacia de cada usina é a do cadastro do ONS, com os rios que ele conta à parte na bacia em que correm (Antas no Jacuí; Ijuí no Uruguai; Aripuanã, Comemoração, Guaporé e Jamari no Madeira) e a usina Juruena separada do Teles Pires. O IBGE não separa o Paranaíba do Paraná: a central achou essa divisa pela altura do terreno, e o Paranaíba sai com 224 mil km², perto dos 223 mil da bacia oficial.
- **A imagem de satélite** é a mediana de 2021 do Sentinel-2, com 450 m por ponto, e não muda com os dados. As represas são pintadas no contorno do Natural Earth, que não acompanha o nível do reservatório.

### ENA por ano hidrológico

- **De onde sai:** o submercado, do arquivo do ONS por subsistema; a bacia e a usina, do arquivo por reservatório, que costuma chegar um dia depois. A bacia é a soma das usinas dela. Tocantins, São Francisco, Paranapanema e Jequitinhonha ficam em dois submercados, e a central mostra a bacia inteira e cada parte.
- **A soma confere.** De outubro de 2000 em diante, as usinas somam o submercado no Sul, no Nordeste e no Norte, com menos de 1 MWmed de diferença em qualquer dia. No SE/CO falta a parte da bacia do Teles Pires que o ONS não abre por usina: 35 MWmed em média em 2026.
- **O ano hidrológico** vai de outubro a setembro. Os anos se comparam nos mesmos dias, e o % da MLT de um período é a soma da ENA dividida pela soma da MLT. A posição é em % da MLT, porque o arquivo tinha 76 usinas em 2000 e tem 154 em 2026.
- **O fim da série muda.** O ONS revê os últimos dias: entre os arquivos de 27 e de 28 de dezembro de 2026, a ENA do SE/CO no dia 24 baixou 2,1%. E às vezes solta o último dia antes de receber todas as usinas; a página avisa quando falta 1% da MLT ou mais.
- **As bacias de um dia para o outro** vêm do arquivo do ONS por bacia, que chega junto com o de subsistema. Incremento é a ENA do último dia menos a da véspera. Correção é o que o ONS mudou em um mesmo dia entre o arquivo atual e o último que ainda terminava na véspera. Ele grava cada arquivo por cima do anterior e não mantém as versões: a central anota os cinco últimos dias de cada uma desde 01/01/2027. A bacia que ainda não chegou vem com zero no arquivo; ela sai da conta, e a página diz qual falta.

### Projeção do PMO

- **PLD esperado** é a média dos cenários de CMO depois de limitar cada um ao piso e ao teto estrutural do ano. A média do CMO não serve de preço, porque conta como zero o cenário que o PLD paga ao piso: para junho de 2028, a edição de dezembro de 2026 tem CMO médio de R$ 52 e PLD esperado de R$ 87. Para os anos que a ANEEL ainda não fixou, valem os limites do último ano fixado.
- **Não é curva forward nem previsão da central.** É o que o modelo oficial enxerga com as premissas daquele mês. Ele é mensal e não vê a forma do dia: em um mês com a manhã no piso e a noite cara, o PLD que ocorre pode ficar acima do esperado.
- **Quanto errou**, no SE/CO: R$ 47/MWh em média no próprio mês, R$ 77 de 1 a 3 meses antes, R$ 100 de 4 a 6 e R$ 140 de 7 a 12. É pouca história, 13 edições e os meses de 2026: a edição de dezembro de 2025 ficou abaixo do preço que ocorreu até junho e acima dele de julho em diante. A página refaz a conta a cada edição nova.
- **A carga do SE/CO na simulação** inclui o consumo do Paraguai atendido por Itaipu. Por isso a central só compara carga medida e carga do PMO no Sul, no Nordeste e no Norte.

### GSF

A central divide a geração hidráulica do SIN, que o ONS publica todo dia, pela garantia física sazonalizada do MRE, que a CCEE fixa para o ano em fevereiro. A geração do ONS inclui usinas fora do MRE e não desconta perdas. Nos 12 meses que a CCEE já contabilizou, de março de 2025 a fevereiro de 2026, a estimativa errou 0,6 ponto em média e 1,7 no pior mês. Esses meses ficam em `referencias/gsf_oficial.csv`, copiados do InfoMercado, e só servem para conferir: acrescentar os seguintes é opcional.

### Carga nos próximos 15 dias

- **A conta:** uma regressão por subsistema explica a carga do dia pela temperatura do dia e dos dois anteriores, pelo dia da semana, feriados, festas de fim de ano, época e tendência. O que ela errou nas últimas duas semanas corrige o nível. No dia que o programa do ONS já cobre, vale a média entre os dois.
- **Quanto confiar.** Erro médio no SIN em 238 previsões de teste, de janeiro de 2025 a dezembro de 2026, cada uma só com o que se sabia na véspera:

| | 1 dia | 2 e 3 dias | 4 a 7 dias | 8 a 11 dias | 12 a 15 dias |
|---|---|---|---|---|---|
| Esta previsão | 1,2% | 1,7% | 1,9% | 2,3% | 2,6% |
| Com a temperatura da época | 1,4% | 2,2% | 2,5% | 2,6% | 2,7% |
| Repetir a última semana | 3,6% | 3,7% | 3,7% | 3,9% | 4,0% |
| Programa do ONS, no nível da carga medida | 1,3% | | | | |

- **Limite do teste:** a temperatura que entra em cada previsão de teste não é a de uma rodada antiga. É a medida, só com a parte do desvio que a previsão costuma acertar em cada antecedência.

### Carga líquida

- **Duas réguas.** O que já se mediu vem do balanço de energia do ONS, por hora e subsistema, com uns três dias de atraso e já sem o que foi cortado. Os próximos dias ficam na régua do programa do ONS para o SIN, com eólica e solar antes dos cortes: entre as medidas testadas, é a que mais acompanha o PLD hora a hora. Os níveis são diferentes, e a página não os mistura.
- **Depois do programa,** que o ONS publica no começo da noite para o dia seguinte, a central estima cada parte. A carga é a da página Carga, 15 dias, no nível em que o ONS costuma programar. A solar é a média dos últimos dias. A eólica sai do vento previsto pelo GEFS e pelo ECMWF em sete regiões de parques, com cada parque pesando pela potência, por uma conta ajustada contra a previsão do próprio ONS em 273 rodadas de cada modelo, de outubro de 2024 a dezembro de 2026.
- **Quanto confiar.** Erro médio da média do dia no SIN, em GWmed, contra o que o ONS programou depois, de fevereiro de 2025 a dezembro de 2026. Cada previsão de teste só viu o que se sabia no dia:

| | 1 dia | 3 dias | 6 dias | 10 dias | 14 dias |
|---|---|---|---|---|---|
| Esta estimativa | 1,4 | 1,7 | 2,0 | 2,7 | 2,8 |
| Repetir o último dia | 4,6 | 7,5 | 5,7 | 6,7 | 4,3 |
| Repetir o mesmo dia da semana anterior | 4,3 | 3,7 | 4,6 | 4,3 | 4,3 |

- **Até a sexta-feira,** a previsão que vem no deck do DESSEM se mistura com a da central e baixa esse erro: ver [Deck do DESSEM](#deck-do-dessem).
- **Só o SIN.** O programa do ONS não abre por subsistema a previsão de eólica e solar.

### PLD estimado

- **A conta:** com pouca carga líquida o preço fica no piso; de certo ponto em diante, sobe depressa. Esse ponto anda com a chuva, os reservatórios e as térmicas, e por isso a curva sai sempre dos últimos 45 dias, com mais peso para os recentes. Para cada hora à frente, a central lê o preço das horas passadas de carga líquida parecida. Quanto mais longe o dia, mais ela olha também cargas líquidas acima e abaixo da estimada, porque a própria estimativa pode errar.
- **Mediana e valor esperado.** A mediana é o palpite que menos erra uma hora. O valor esperado é a média de tudo o que pode acontecer: fica acima dela quando a hora pode sair do piso e o preço, disparar. O mapa da média do dia abre no valor esperado porque, com o preço no piso, a mediana é o próprio piso todos os dias.
- **Quanto confiar.** Erro médio por hora no SE/CO, em R$/MWh, nos mesmos dias do teste da carga líquida, com PLD médio de R$ 207:

| | 1 dia | 3 dias | 6 dias | 10 dias | 14 dias |
|---|---|---|---|---|---|
| Esta estimativa, mediana | 26 | 33 | 41 | 51 | 60 |
| Repetir o último preço | 38 | 60 | 59 | 73 | 68 |
| Repetir o mesmo dia da semana anterior | 53 | 56 | 53 | 64 | 68 |
| Acertou se a hora ficava no piso, % das horas | 93 | 90 | 90 | 87 | 87 |

- **Quando o preço está parado no piso,** repetir a véspera erra quase o mesmo. O ganho da conta aparece quando a carga líquida muda.
- **Até a sexta-feira,** o custo marginal que o DESSEM já calculou entra na conta e baixa esse erro: ver [Deck do DESSEM](#deck-do-dessem).
- **O que ela não vê,** depois da sexta-feira ou sem o deck: restrição de transmissão, manutenção de usinas e o valor da água que uma revisão do PMO ainda vai trazer. Quando ele muda, a curva só acompanha depois que o preço novo aparece. Não é o preço oficial, que a CCEE publica por volta das 16h30 da véspera.
- **O placar** guarda o que a central estimou para cada dia antes das 16h da véspera e compara com o que saiu.
- **Limite do teste:** três coisas vêm do período inteiro, e por isso o erro de verdade pode ser um pouco maior: o peso de cada modelo de vento, os parâmetros da curva do preço e o cadastro de parques, que é o de hoje. Tudo fica em `referencias/carga_liquida.npz`; refaça com `central.bat prova <pasta>` se o GEFS ou o ECMWF trocar de versão ou se houver muito parque novo.

### CVU previsto

- **A regra** está no módulo 16 das Regras de Comercialização. O CVU soma o combustível (um fator da usina vezes a cotação em dólar vezes a PTAX média) e os demais custos, que seguem o IPCA uma vez por ano. O conjuntural do PMO de um mês usa a cotação de dois meses antes; o revisado, a do mês anterior. O conjuntural vale no despacho e nos dois primeiros meses do NEWAVE; o estrutural, do terceiro em diante.
- **Os índices** são Henry Hub, JKM, Brent, diesel, óleo combustível e carvão importado, mais o dólar, o IPCA e a inflação americana. As cotações são pagas e a CCEE não as publica. O caminho de cada uma sai do custo publicado das usinas, dividido pelo dólar; daí em diante a conta usa o preço aberto que anda com ela. O NBP está na regra, mas nenhuma usina publicada mostrou depender dele.
- **A fórmula de cada usina** é a mais simples que repete os valores já publicados. As que não repetem nenhum índice ficam paradas no último valor.
- **O teste** refaz cada PMO só com o que se sabia na data e compara com o arquivo que a CCEE publicou depois. De julho de 2025 a janeiro de 2027, erro médio do conjuntural nas usinas que seguem alguma cotação, em %:

| Quanto falta para a cotação do mês fechar | Fechada | 1 mês | 2 meses | 3 meses | 4 meses | 5 meses |
|---|---|---|---|---|---|---|
| Esta previsão | 3,5 | 9,7 | 12,7 | 16,3 | 18,6 | 20,5 |
| Repetir o último CVU | 9,8 | 14,8 | 19,2 | 21,8 | 22,6 | 24,6 |
| PMOs em que a previsão foi melhor | 17 de 19 | 15 de 18 | 14 de 17 | 10 de 16 | 9 de 15 | 7 de 14 |

- **Por índice,** com a cotação fechada, previsão contra repetir: Henry Hub 3,7% e 15,6%; JKM 3,9% e 8,7%; Brent 0,5% e 8,9%; diesel 1,8% e 7,7%; óleo combustível 2,8% e 5,8%. No carvão importado, 6,2% e 6,1%: não ajuda.
- **Estrutural:** a CCEE troca a curva futura nos PMOs de janeiro, maio e setembro. Entre uma troca e outra só o dólar e as médias andam, e o erro é de 0,06%. Nas cinco trocas do teste, o primeiro ano errou de 3,9% a 7,2%, contra 4,3% a 27,3% de repetir; em setembro de 2026 repetir foi melhor.
- **Usinas que só estão no estrutural,** quase todas do leilão de capacidade, com contrato que ainda vai começar: a fórmula sai do próprio estrutural, em que cada ano conta como um mês. No teste, 0,2% de erro entre as trocas da curva e 3,9% nas trocas, contra 1,0% e 11,6% de repetir.
- **Para baixar:** o conjuntural e o estrutural previstos saem nas colunas, na ordem e com os separadores do portal da CCEE, com os seis PMOs (`dados/cvu-arquivos.json`). O gravador repete byte a byte os arquivos de janeiro de 2027. Só o nome do arquivo diz que é previsão.
- **PIS e Cofins** saem do CVU desde 01/01/2027, pela Resolução Normativa ANEEL 1.182/2026. A alíquota de cada usina vem do estrutural de janeiro, que já saiu sem eles. Enquanto o conjuntural não vier sem o imposto, a retirada no PMO seguinte é suposição, e a página mostra os valores com e sem.
- **O que a conta não vê:** contrato novo, reajuste em data própria e as usinas do sistema isolado. A escolha dos preços abertos olhou todo o período do teste: espere um erro um pouco maior daqui para a frente.

### Deck do DESSEM

- **O que é.** Toda tarde a CCEE põe no [Acervo](https://www.ccee.org.br/web/guest/acervo-ccee) os arquivos com que o DESSEM formou o PLD do dia seguinte: a entrada, com a carga, a eólica e a solar que o ONS previu, e o resultado, com o custo marginal (CMO) de cada hora até a sexta-feira. A central lê os dois uma vez por dia, a partir das 16h: uns 11 MB. Se o deck não vier, as duas páginas seguem com a conta da central e dizem isso.
- **Na carga líquida,** a previsão do deck se mistura com a da central. No segundo dia, o deck pesa 60% na carga e 70% na eólica; dali em diante, menos. Na solar ele pesa tudo até o quarto dia, e 90% depois. O primeiro dia dele é, na prática, o programa do ONS: a diferença não chega a 0,1 GW.
- **No PLD,** as horas do deck entram na mesma procura das horas passadas, cada uma com a carga líquida que o modelo atendeu e o CMO entre o piso e o teto. As do próprio dia estimado valem quatro vezes uma hora de hoje; as dos outros dias, metade. O PLD do primeiro dia vem pronto no resultado, antes de sair no portal de dados abertos.
- **A idade conta.** Conforme o ONS publica programas mais novos do que o deck, ele pesa menos; com mais de três dias, sai da conta.
- **Quanto ajuda.** Erro médio por hora em 47 sábados, de 3 de janeiro a 18 de dezembro de 2026, sem o deck e com ele:

| | 1 dia | 2 dias | 3 dias | 4 dias | 5 dias | 6 dias |
|---|---|---|---|---|---|---|
| Carga líquida do SIN, GW | 1,8 → 1,3 | 2,2 → 1,7 | 2,2 → 1,7 | 2,5 → 2,3 | 2,6 → 2,6 | 2,7 → 2,5 |
| PLD do SE/CO, R$/MWh | 15 → 12 | 44 → 38 | 40 → 34 | 45 → 39 | 40 → 36 | 28 → 23 |
| PLD do NE, R$/MWh | 19 → 13 | 50 → 41 | 45 → 38 | 46 → 42 | 44 → 38 | 39 → 31 |

- **Limites do teste.** São só sábados, em que o deck cobre a semana inteira: cada coluna é sempre o mesmo dia da semana, de domingo a sexta, e os outros dias de partida não foram testados. Os pesos saíram dos mesmos sábados. E o valor esperado do PLD, que já ficava abaixo do preço que saiu, fica mais: no SE/CO, de R$ 4 para R$ 11/MWh em média.
- **Na virada da semana** ele ajuda pouco: o deck de sexta-feira só tem a própria sexta, e o de sábado, que cobre a semana seguinte, sai na sexta à noite.
- **Não é dado aberto.** Vale o [termo de uso do site da CCEE](https://www.ccee.org.br/web/guest/termos-de-uso), que só permite reproduzir sem fim lucrativo e com a fonte, a data e a hora. O deck não vai para o site nem para o repositório: o site mostra as contas da central feitas com ele. Quatro coisas saem dele sem mistura, hora a hora: a solar do SIN do segundo ao quarto dia; a carga, a eólica e a solar do SIN no primeiro dia, enquanto o ONS não publica o programa nos dados abertos; o PLD do primeiro dia, enquanto o portal da CCEE não o traz; e, em Intercâmbio e limites, quanto o plano põe em cada caminho entre as regiões e o limite dele, que nenhum dado aberto traz. Quem publicar uma cópia deste site precisa conferir se o seu uso cabe no termo; `deck = false`, em `config.toml`, desliga a coleta e a conta.

### Sobra de energia e forma do preço

- **Os cortes** cobrem as usinas que o ONS programa e supervisiona. A geração distribuída não entra. O ONS revisa os números nos meses seguintes.
- **Sobra e preço:** nos 12 meses até dezembro de 2026, com 15 GW ou mais de sobra o PLD do SE/CO ficou no piso em 97% das horas; com menos de 1 GW, em 1%.
- **O preço que cada fonte recebe** compara perfis de entrega. Não é a receita de uma usina, que depende do contrato e da curva dela.

## Tempo e clima

### De onde vem

| Origem | O que traz |
|---|---|
| NOAA, direto | RONI, ONI, regiões Niño por mês e por semana, SOI, Atlântico tropical, PDO e AAO |
| [Monitor de teleconexões](https://miguel-thales.github.io/monitor-teleconexoes) | Temperatura do mar em grade desde 1950; previsão de chuva e temperatura do NMME e dos modelos europeus; AAO prevista pelo GEFS; MJO; e os índices que faltavam: DMI, AMO, MEI, TNI, QBO, calor do Pacífico, Atl3, SAODI e padrões do Hemisfério Norte |
| NOAA, GEFS | Chuva, temperatura e vento previstos dia a dia até 15 dias, média de 31 cenários. Só a rodada das 00Z, que fica pronta de madrugada |
| [ECMWF](https://www.ecmwf.int/en/forecasts/datasets/open-data) | Chuva prevista por semana operativa até 14 dias e temperatura dia a dia até 15, 50 cenários; vento e campos meteorológicos de 6 em 6 horas até 15 dias, um cenário. Só a rodada das 00Z. A chuva são cerca de 110 MB por dia; a temperatura, 800 MB; o vento, com o do GEFS, uns 120 MB; os campos, 350 MB. Temperatura, vento e campos só o robô do site baixa: a versão local lê dele o resultado pronto. `ecmwf = false` em `config.toml` desliga todas |
| NOAA, boletins dos aeroportos (METAR) | Temperatura medida de hora em hora em 28 aeroportos |
| [MERGE](https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM), do INPE | Chuva observada por dia e por hora, de satélite e pluviômetros, em grade de 0,1°. Uns 50 MB na primeira vez e 3 MB por dia |
| NOAA, GFS | Os campos meteorológicos dos próximos 14 dias, um cenário, uns 55 MB por dia, que só o robô do site baixa; e as seis horas de chuva que completam o último dia do MERGE enquanto o do INPE não sai. Só a rodada das 00Z |
| NOAA, CPC | Chuva observada por dia, análise de pluviômetros: completa os dias que já passaram na previsão de 15 dias |
| [CHIRPS v3](https://www.chc.ucsb.edu/data/chirps3), Universidade da Califórnia | Chuva observada por mês desde 1981, de satélite e pluviômetros. O mês entra como preliminar por volta do dia 2 e vira definitivo na terceira semana |
| UNIFEI, direto | SASDI, RG2, RG2+RG3 e IASAS, do Atlântico Sul. O servidor dela manda o certificado sem o do emissor, e no Linux a conexão é recusada; a central leva o que falta em `referencias/certificado_rnp.pem` e confere a cadeia até o fim |

O monitor se refaz uma vez por dia. A central pergunta por ele a cada atualização, confere os arquivos entre si e troca o conjunto inteiro ou nada: se algo não casa, vale o que já estava guardado e a página Fontes avisa. O endereço fica em `config.toml`, na seção `[monitor]`; pode ser a pasta `site/data` dele, se você rodar o monitor nesta máquina.

A chuva mensal até 1980 é a PREC/L, da NOAA, levada ao nível do CHIRPS pela razão entre as médias das duas de 1991 a 2020. O histórico até dezembro de 2025 acompanha a central, em `referencias/chuva_mensal.npz`; ela só baixa os meses seguintes, uns 3 MB cada. O site do monitor continua com a PREC/L, por isso a chuva observada de lá não bate com a daqui.

O RONI é o índice com que a NOAA classifica El Niño e La Niña desde fevereiro de 2026. O ONI fica para comparar com textos antigos.

### Chuva observada

- **O dia** vai das 9h da véspera às 9h, em Brasília (12Z), e leva a data em que acaba. As “últimas 24 horas” são o último dia completo.
- **Qual MERGE.** O do dia sai por volta das 13h20 e é refeito antes da meia-noite. Até lá vale o MERGE+GFS, que a central monta com o que já está no ar perto das 7h30: 18 horas do MERGE por hora, até as 3h, e as 6 seguintes, até as 9h, previstas pelo GFS das 00Z. A página avisa quando o último dia é o montado.
- **O montado soma menos.** Em 40 dias de janeiro, fevereiro e novembro de 2026, ele deu de 81% a 90% do MERGE do dia; de 21/12/2026 a 01/01/2027, cerca de 55%. Como isso muda, a central monta também os dias que já têm o do INPE e mostra na página quanto um somou do outro nos últimos 14.
- **A anomalia** é o previsto menos o observado, em mm. Cada período se compara com a rodada das 00Z de tantos dias antes quantos ele tem: os últimos 7 dias, com a de 7 dias atrás. O previsto é a média dos 31 cenários do GEFS e dos 50 do ECMWF, como eles publicam.
- **Um pouco de excesso é o comum.** GEFS e ECMWF previram cerca de 30% mais chuva do que o MERGE mediu nos dias 1 a 7, e 45% mais nos dias 8 a 14.
- **O número escrito no mapa** é a média da área em que ele está. Nas tabelas, Paraná até Itaipu inclui Paranaíba, Grande, Tietê e Paranapanema, como na ENA dele; no mapa, essas quatro têm o número delas, e o do Paraná é só o da área entre elas e Itaipu, 35% do total. A nota embaixo dos mapas dá os dois.
- **Grades:** 0,25° no mapa de quanto choveu; 0,5° na anomalia e nas médias por bacia, para o observado e os dois modelos estarem nas mesmas células.
- **Do ECMWF** vem só a soma de cada período, que são dois passos da rodada, uns 54 MB. O robô do site faz a conta e a versão local lê dele o resultado.

### Chuva nos próximos 15 dias

- **A % da média é contra o próprio modelo.** GEFS e ECMWF previram cerca de 30% mais chuva do que o CPTEC mediu nos dias 1 a 7, e 45% mais nos dias 8 a 14. Contra a média observada, quase tudo pareceria acima do normal. Por isso cada modelo é comparado com o que ele mesmo costuma prever para a época. Os mm são os que o modelo publica.
- **Essa média vem pronta** em `referencias/chuva_modelos.npz`. Foi feita com 216 rodadas do GEFS, 143 do ECMWF e o normal de 1991 a 2020 do CHIRPS v3. Quando um dos modelos trocar de versão, o viés muda: refaça com `central.bat medias <pasta>`.
- **Acerto**, em 101 rodadas de dezembro de 2024 a março de 2025 e de novembro de 2025 a novembro de 2026: com os dois modelos em até 80% da média, choveu abaixo dela em 96% dos casos nos dias 1 a 7 e em 91% nos dias 8 a 14; com os dois em 120% ou mais, choveu acima em 86% e 76%. Com um modelo só, os números caem para 74% e 80% na seca e para 62% e 48% na chuva.
- **O dia da chuva** vai das 9h da véspera às 9h, em Brasília, como nos pluviômetros. A semana operativa vai de sábado a sexta.

### Campos meteorológicos

- **Duas rodadas, um cenário cada.** GFS e ECMWF das 00Z, com vento a 250 e 850 hPa, altura a 500, temperatura e umidade a 850, movimento vertical a 500, pressão e chuva, de 6 em 6 horas. Não é a média dos cenários: serve para ver que sistema traz a chuva e quando. Depois do dia 7, o dia e o lugar de cada um mudam bastante de uma rodada para a outra. Os campos, menos a chuva, são suavizados para a escala desses sistemas, de uns 300 km.
- **Os sistemas saem de regras,** em `central/sinotica.py`, com os limites à vista na página. Alta da Bolívia e VCAN: o vento de 250 hPa fecha uma volta em torno do centro. Frente: faixa de contraste de temperatura potencial equivalente em 850 hPa, que junta calor e umidade, em que o vento gira no sentido do ciclone. Só com a temperatura, as frentes do verão no Sudeste não aparecem. Corredor de umidade: faixa contínua de chuva do interior ao Atlântico, com ar úmido em 850 hPa; com quatro dias no mesmo lugar, é o padrão da ZCAS.
- **De quem é a chuva.** A cada 6 horas, a de cada ponto vai para o primeiro sistema que o alcança, nesta ordem: frente, ciclone, corredor, VCAN, Alta da Bolívia e jato em altitude. O que sobra é convecção local e outros, inclusive a ZCIT. É uma divisão da central: muda com a ordem e com o alcance de cada um.
- **O que segura a chuva.** Onde o ar desce a 500 hPa, 0,5 hPa por hora ou mais na média do dia, o céu limpa e chove menos. Em cada bacia e dia em que isso acontece, a página diz o que está por cima da metade dela ou mais, na ordem: VCAN, lado sul do corredor de umidade, ar frio atrás de uma frente, bloqueio, dorsal de passagem e alta pressão à superfície. Bloqueio é uma dorsal de 500 hPa de 700 mil km² ou mais entre 15 e 35°S, no mesmo lugar por quatro dias seguidos. A alta subtropical conta quando a isóbara de 1016 hPa, na média de 15 a 25°S, chega a 40°O. Estar por cima não prova que é a causa.
- **O que foi conferido.** A regra da ZCAS contra os registros do INMET e da UFG de 1º de janeiro a 25 de março de 2026, na previsão do GFS para o primeiro dia: ela achou 24 dias, 23 deles entre os 33 registrados. Os limites foram escolhidos com esse mesmo período, e por isso o acerto em outros pode ser menor. Frentes, ciclones e vórtices não foram comparados com cartas feitas por meteorologistas.
- **O ar que desce contra a chuva medida,** em 417 dias de outubro a abril de 2025 e 2026 e nas 13 bacias, com o GFS da véspera e o CPC: com o ar descendo, choveu 38% da média do mês nesses dois anos; sem isso, 134%. Com um dos sistemas por cima, 23%; sem nenhum claro, 51%, e é o caso de metade das descidas, mais ainda na Amazônia. Com a chuva do MERGE, dá quase o mesmo.
- **O bloqueio contra episódios de 2026:** a regra acusou os 7 dias de 14 a 20 de julho, registrados pela UFG, os 5 primeiros da onda de calor que o INMET avisou para 26 de setembro e nenhum dos 33 dias de ZCAS. Acusou também 7 dias em novembro, de que o boletim da UFG não fala. Os limites foram escolhidos com esses mesmos episódios. De maio a setembro ela acusa bloqueio em mais da metade dos dias, e nesses meses não houve comparação com a chuva.
- **O que fica guardado** de cada rodada é o recorte da América do Sul em células de 1° (a chuva, em 0,5°), uns 5,5 MB. O robô do site baixa os campos uma vez por dia e a versão local lê dele o recorte.

### Temperatura nos próximos 15 dias

- **Cidades da previsão de carga do DESSEM.** O ONS faz essa previsão com o PrevCargaDESSEM. A versão 3.0, aprovada para o PMO de fevereiro de 2027, separa o país em 24 áreas, cada uma com a temperatura de um lugar. O ONS publicou os [dados de entrada](https://github.com/ONSBR/prevcarga/releases), mas não a lista de estações. A central as identificou comparando as séries de 2026 com os boletins dos aeroportos: em 21 áreas a temperatura é igual à de um aeroporto em 98% a 99,6% das horas, e a de São Paulo é 60% Presidente Prudente, 30% Campinas e 10% Guarulhos, conta que fecha em 98,9% das horas.
- **As duas exceções.** O oeste da Bahia segue a estação do INMET em Barreiras, identificada com só 52 horas em comum e sem boletim público: aparece só com previsão. Em Minas, o ONS usou a Pampulha até 2024 e, desde 2025, outra estação da região de Belo Horizonte, que não foi identificada; a central usa Confins, e a diferença típica é de 1 °C.
- **Média do subsistema.** Cada área pesa pela carga dela, de novembro de 2025 a outubro de 2026. É escolha da central: o modelo novo prevê a carga de cada área e soma, sem calcular uma temperatura do subsistema.
- **SE/CO, pesos em uso.** A versão atual do modelo trabalha com uma temperatura por subsistema. Os pesos do SE/CO saíram do deck de junho de 2021 que o ONS deixou no GitHub: Vitória 24,4%, Rio 23,1%, Ribeirão Preto 21%, Goiânia 11,8%, Presidente Prudente 10% e Belo Horizonte 9,8%, conta que fecha em 97,7% das horas. Se o ONS os mudou depois, isto não mostra. Os do Sul, do Nordeste e do Norte não são públicos.
- **Do modelo para o termômetro.** O modelo dá a média de uma célula de 25 a 50 km, não a do aeroporto. A máxima, a mínima e a média de cada cidade saem do que o modelo prevê e da época do ano, com uma conta tirada de 735 rodadas do GEFS (de dezembro de 2020 a dezembro de 2026) e 253 do ECMWF (desde novembro de 2024). Ela vem pronta em `referencias/temperatura_modelos.npz`; refaça com `central.bat ajuste <pasta>` se um dos modelos trocar de versão ou se `referencias/cidades.csv` mudar.
- **Quanto confiar.** Erro típico da média do dia, medido no GEFS sempre em um ano que não entrou na conta:

| | 1 dia antes | 6 dias antes | 12 dias antes | Só a média da época |
|---|---|---|---|---|
| SE/CO | 0,5 °C | 0,8 °C | 1,2 °C | 1,4 °C |
| Sul | 0,5 °C | 1,0 °C | 1,6 °C | 1,9 °C |
| Nordeste | 0,3 °C | 0,4 °C | 0,4 °C | 0,5 °C |
| Norte | 0,4 °C | 0,4 °C | 0,5 °C | 0,5 °C |

- **A média da época** é a de 2021 a 2026, nos aeroportos. Nos mapas, cada modelo se compara com a média dele mesmo.
- **O dia** medido vai de 0h a 24h, em Brasília; o previsto, das 21h da véspera às 21h.
- **O NMME não prevê dias**, só meses. Para 15 dias, o modelo da NOAA é o GEFS.

### Próximos meses

- **Chuva por bacia** é a média na área de 13 bacias, com os contornos do IBGE, sobre a grade do CHIRPS e a dos modelos.
- **Cada rodada de previsão fica guardada** em `referencias/previsoes/`, desde dezembro de 2026. A tela mostra o que mudou de uma para outra. Com o tempo dará para medir o acerto; por enquanto ele não foi medido.
- **A ENA que combina com a chuva** sai de uma regressão entre os anos desde 1970, com a ENA do mês atual e a chuva do trimestre. Conhecida a chuva, o erro típico de janeiro a março é de 10 pontos da MLT no SE/CO e 20 no Sul; só com a mediana da história seria de 16 e 39. A previsão de chuva também erra, e esse erro se soma.

### Clima e ENA

São 33 índices, cinco locais e doze meses: quase duas mil correlações, das quais perto de cem passariam do limite de 5% por sorte. Por isso a tela só chama de firme a que resiste ao controle de falsas descobertas. Em 27/12/2026, 138 resistem, e nenhuma delas é de dezembro para a ENA de janeiro a março.

### Anos de similaridade

A conta compara os últimos meses com os mesmos meses de cada ano desde 1970. A tela oferece três receitas e pesos próprios, e repete a conta para cada mês do passado para dizer se a receita acerta mais que a mediana de todos os anos. Em 27/12/2026, com três meses comparados e a ENA dos três meses seguintes:

- **Hidrologia e clima**, a receita padrão, soma a ENA e o padrão do mar: o mapa de temperatura do Pacífico e do Atlântico tropicais, com metade do peso. O erro no SIN cai 13%, contra 9% só com a ENA. No SE/CO, no Nordeste e no Norte as duas dão quase o mesmo: perto de 12%, 23% e 16%.
- O padrão do mar, sozinho, não melhora a conta em nenhum subsistema.
- No Sul, nenhuma receita ganha da mediana. O Niño 3 com peso alto parecia ajudar com dados desde 1981; com a série desde 1950, o ganho cai para perto de 1% e a margem inclui o zero.

### O que ficou só no monitor

Diagrama de Hovmöller, altura de 200 hPa, previsão por modelo do NMME, previsão de índices por regressão e o teste do método de análogos dele.

## Acrescentar meteorologia e outros fatores

Ponha um CSV em `externos/` e descreva em um JSON. O guia está em [externos/LEIA-ME.md](externos/LEIA-ME.md). Com `"fator": true`, a série entra na conta de Anos de similaridade com peso ajustável na tela.

Para uma fonte baixada automaticamente, siga o exemplo dos índices em `central/fontes/clima.py` e registre a série em `central/series.py`.

## Usar em Python

Direto do site, só com pandas e requests. O endereço de cada série está em Séries, em “Usar em Python”:

```python
import pandas as pd, requests

d = requests.get("https://miguel-thales.github.io/central-setor-eletrico/dados/serie/ena.subsistema/se.json").json()
ena = pd.DataFrame(d["campos"], index=pd.to_datetime(d["datas"]))
```

Com a versão local, com o histórico completo:

```python
from central import serie, series_disponiveis

series_disponiveis()                                   # o que existe
ena = serie("ena.subsistema", "SE", de="2020-01-01")   # DataFrame indexado por data
```

Rode a partir desta pasta, com o Python de `%USERPROFILE%\.central-energia\venv\Scripts` ou com o seu, depois de `pip install -r requirements.txt`.

## Comandos

```
central.bat atualizar            baixa o que mudou, sem abrir a tela (serve para o Agendador de Tarefas)
central.bat montar               remonta as séries e lê externos/, sem internet
central.bat situacao             até quando vai cada série
central.bat exportar <pasta>     cópia de leitura, igual ao site, para publicar em um servidor de páginas
central.bat arquivar             copia para referencias/ o que nenhuma fonte guarda: previsão sazonal, temperatura medida, PLD estimado e versões da ENA por bacia; no site é automático
central.bat liberar ccee         encerra a pausa depois que a CCEE liberar o acesso
central.bat reconstruir          refaz a ENA estimada de 1970 a 1999, se o ONS revisar a vazão antiga
central.bat relevo <pasta>       refaz a base do mapa 3D: relevo, rios, imagem de satélite e bacias (quatro minutos; central/relevo.py diz de onde vêm os arquivos)
central.bat medias <pasta>       refaz o histórico da chuva mensal e a média do GEFS e do ECMWF, se uma das fontes trocar de versão (uma hora, uns 3 GB)
central.bat ajuste <pasta>       refaz a conta que leva a temperatura dos modelos para cada cidade (uma hora, uns 5 GB)
central.bat prova <pasta>        refaz a conta do vento e o teste da carga líquida e do PLD estimado (uma hora, uns 3 GB)
```

No PowerShell, escreva `.\central.bat`. Para os testes, instale `pytest` e `httpx` no mesmo Python e rode `python -m pytest testes`.

## Cuidados com os dados

- **CMO não é PLD.** O CMO vem do ONS e não tem piso nem teto. O PLD é da CCEE.
- **PLD conferido em 27/12/2026.** De 01/01/2021 a 27/12/2026 não falta nenhuma hora. O menor valor de cada ano é o piso, nenhum passa do teto horário, o preço de cada hora acompanha o CMO da mesma hora e as médias de outubro de 2024 são iguais às de uma tabela da CCEE. A cada atualização a central confere os limites de novo e, na dúvida, não grava: linha ilegível, submercado desconhecido ou valor fora do piso e do teto da ANEEL viram aviso na página Fontes.
- **Limites do PLD** ficam em `referencias/limites_pld.csv` e são mantidos à mão, uma linha por ano, com o endereço da notícia ou do documento de onde veio cada um. Confirme no ato da ANEEL antes de usar em contrato.
- **Carga:** até fev/2021 a série não inclui usinas não despachadas pelo ONS; desde 29/04/2023 inclui a MMGD estimada. A comparação entre anos usa só 2024 em diante.
- **Carga dos últimos dias** vem da API do ONS e é provisória: fica cerca de 1,6% acima da série diária. A central a traz para o nível da série antes de somar ou prever; na página Programa do dia, medida e programada saem da mesma API.
- **Dia sem geração distribuída:** às vezes o ONS publica um dia sem a MMGD e a carga sai muito abaixo da real. Foi assim em 09/11/2024 e 25/12/2026. Esses dias ficam fora da carga e do balanço, com aviso, e voltam sozinhos quando o ONS completa o arquivo. Pelo mesmo motivo, a demanda máxima horária fica em branco quando vem abaixo de 80% da instantânea.
- **ENA em %** de mês, semana ou SIN sai da razão das somas (MWmed sobre MLT), nunca da média de percentuais. A MLT é um valor por mês: no dia 1º o percentual muda de patamar mesmo com a afluência estável.
- **Representatividade do reservatório** é a parte da EAR máxima do subsistema que cabe nele: a capacidade, e não o que está guardado hoje. A água que ainda gera em usinas de outro subsistema conta nos dois: Três Marias, no SE/CO, tem 1% dele e 30% do NE. A soma dos reservatórios fecha com a EAR máxima que o ONS publica por subsistema. A tabela mostra os de 300 hm³ ou mais, que somam de 93% a 100% de cada um.
- **ENA de 1970 a 1999 é estimada.** O ONS publica ENA em dados abertos desde 2000. Antes disso, a central multiplica a vazão natural do ONS pela produtibilidade das usinas de hoje. Comparada com a ENA publicada de 2000 em diante, mês a mês, a estimativa erra em média 0,2 ponto da MLT no Nordeste, 1,9 no Sul, 2,7 no SE/CO e 5,6 no Norte. Ela só aparece em Clima e ENA, em Chuva para meses, em Anos de similaridade e na série “ENA desde 1970”.
- **Chuva por bacia** vem de grade, de 0,5° na chuva de cada mês e nos próximos 15 dias e de 2° na previsão dos próximos meses: serve para comparar períodos, anos e modelos, não para medir um posto.
- **Chuva observada por mês** é a do CHIRPS v3. Em 25 meses conferidos, sem contar os secos, a % da média ficou a uma distância típica de 6 a 17 pontos da do CPTEC, conforme a bacia; com a PREC/L, usada até 27/12/2026, a distância era de 10 a 28. Os pontos fracos são o Teles Pires e o Norte em setembro e outubro de 2026: Xingu com 62% e 71%, contra 112% e 90% no CPTEC. Em mm, o CHIRPS soma de 16% a 51% mais que o CPTEC: compare em % da média.
- **Mês preliminar:** o mês mais novo aparece marcado até sair o dado definitivo. Em 15 meses, um diferiu do outro em 11 pontos da média, em média, e em 5 de dezembro a março. O pior foi setembro de 2026: o Tietê passou de 91% para 228%.
- **Chuva observada por dia** tem duas fontes. Em Chuva observada é o MERGE, do INPE. Nos dias que já passaram de Chuva, 15 dias, é a análise de pluviômetros da NOAA, que soma de 10% a 15% menos que o MERGE e tem poucos postos no Tocantins, no Teles Pires e no Xingu. As duas aparecem só em mm, sem % da média.
- **Previsão dos europeus**, de chuva e de temperatura, é diferença para a média de 1993 a 2016; a do NMME e a chuva observada, para a de 1991 a 2020. De janeiro a março, uma média de chuva difere da outra em até 4%.
- **RONI previsto** é conversão da central a partir do Niño 3.4 dos modelos, com erro típico de 0,07 °C só nessa conversão.
- **SASDI** tem o sinal que a UNIFEI publica: nordeste menos sudoeste do Atlântico Sul. Parte dos estudos usa o contrário.
- **CMO semanal** tem a data da sexta-feira que encerra a semana operativa.
- **Geração incompleta:** quando a soma das fontes não fecha com a carga em um dia, a central avisa no gráfico e na nota da série.
- **Expansão (RALIE):** a viabilidade média concentra datas que parecem limite de outorga, e não previsão de obra.

## Limites de acesso

O portal da CCEE bloqueia chamadas em rajada. A central faz uma por vez, espera entre elas e, se vier “acesso bloqueado”, para por 12 horas. A página Fontes traz a mensagem pronta para a TI ou para a CCEE. Não reduza o intervalo em `config.toml`: o bloqueio vale para a rede inteira.

## Pastas

```
central/       coleta, contas e servidor
web/           a tela
externos/      seus dados
referencias/   limites do PLD, GSF contabilizado e a ordem das usinas nos rios, mantidos à mão; carga programada de cada dia desde 2021; ENA estimada de 1970 a 1999; chuva de cada mês de 1950 a 2025; média dos modelos de chuva; cidades, pesos e temperatura medida desde 2021; conta que leva a temperatura dos modelos para as cidades; conta que leva o vento à geração eólica e os erros da carga líquida e do PLD estimados; rodadas da previsão sazonal; PLD estimado de cada dia; versões da ENA por bacia; contornos de bacias e estados (IBGE) e da costa e dos países (Natural Earth)
testes/        testes automáticos
.github/       as rotinas que mantêm o site
dados/         o que foi baixado, cerca de 340 MB; fica fora do repositório e a central baixa tudo de novo
```

## Créditos e licenças

ONS e CCEE publicam os dados em Creative Commons Atribuição; a licença de cada conjunto dos três portais aparece no Catálogo. A central os transforma: soma, calcula médias e compara com referências.

Decisões, expansão, leilões, tarifas e bandeiras contêm informação dos [dados abertos da ANEEL](https://dadosabertos.aneel.gov.br), disponíveis sob a [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). Os arquivos do site feitos com eles seguem a mesma licença, e também `referencias/carga_liquida.npz`, que leva o lugar e a potência dos parques eólicos do cadastro de geração (SIGA).

O repositório [Dados-Abertos-Setor-Eletrico-Brasileiro](https://github.com/diegonerii/Dados-Abertos-Setor-Eletrico-Brasileiro) serviu de mapa das fontes. Os conectores daqui são próprios.

O [monitor de teleconexões](https://github.com/miguel-thales/monitor-teleconexoes) (licença MIT) trata os dados de NOAA e Copernicus que a central mostra em Clima e nas previsões para meses. Contém informação modificada do Copernicus Climate Change Service; nem a Comissão Europeia nem o ECMWF respondem pelo uso feito aqui.

A previsão de 15 dias usa dados abertos do ECMWF (Copyright © European Centre for Medium-Range Weather Forecasts, www.ecmwf.int, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), do GEFS e do GFS (NOAA), modificados pela central: médias por bacia, por cidade, por região de parques eólicos e por período, e sistemas do tempo achados por regra. O ECMWF não responde por erro ou omissão nos dados.

As áreas, a carga e parte da temperatura medida vêm do deck do [PrevCarga-DESSEM](https://github.com/ONSBR/prevcarga), Copyright 2026 Operador Nacional do Sistema Elétrico - ONS, [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), modificados pela central. O resto da temperatura medida vem dos arquivos horários da NOAA e do [arquivo de METAR da Universidade Estadual de Iowa](https://mesonet.agron.iastate.edu/request/download.phtml?network=BR__ASOS); a população, da estimativa de 2026 do IBGE.

A chuva observada por dia é a do [MERGE](https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM), do INPE/CPTEC, em [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), como informa o [catálogo do INPE](https://data.inpe.br/bdc/stac/v1/collections/prec_merge_daily-1), modificada pela central: somas por período, médias por bacia e em células maiores e, no último dia, seis horas do GFS (NOAA) no lugar das que ainda não saíram. Referência: [Rozante e outros, 2010](https://doi.org/10.1175/2010WAF2222325.1).

A chuva observada por mês e a média com que a previsão de chuva de 15 dias se compara vêm do [CHIRPS v3](https://doi.org/10.15780/G2JQ0P) (Climate Hazards Center, UC Santa Barbara, CC BY 4.0), modificado pela central: médias em células de 0,5°, por bacia e por período.

O relevo do mapa 3D vem do [ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model), da NOAA, e os rios e lagos, do [Natural Earth](https://www.naturalearthdata.com), reduzidos pela central. Os dois são de domínio público. A imagem de satélite é a do [ESA WorldCover 2021](https://esa-worldcover.org/en/data-access): © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); a central a reduziu, clareou e sombreou, pintou as represas e completou a água da costa, onde a imagem acaba. Os contornos das bacias são os do IBGE, de 2021, simplificados.
