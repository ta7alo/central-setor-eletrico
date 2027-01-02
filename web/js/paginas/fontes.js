// Fontes: o que foi conferido, o que falhou, o bloqueio da CCEE e até quando vai cada série.
import { h, dados, num, data, quando, icone, cabeca, tabela, secao, aviso, estatico } from '../nucleo.js';
import { acervo } from '../partes.js';

function mensagemCCEE(p) {
  return [
    `O portal de dados abertos da CCEE passou a responder "acesso bloqueado" (HTTP ${p.status}) para a nossa rede em ${data(p.desde)} às ${p.desde.slice(11, 16)}, horário de Brasília.`
      + (p.ultima && p.ultima !== p.desde ? ` Última tentativa: ${data(p.ultima)} às ${p.ultima.slice(11, 16)}.` : ''),
    'Endereços: dadosabertos.ccee.org.br e pda-download.ccee.org.br.', p.ip && `IP de saída: ${p.ip}.`, p.codigo && `Código do erro${p.ultima && p.ultima !== p.desde ? ' na última tentativa' : ''}: ${p.codigo}.`,
    p.contexto, 'A ferramenta só lê dados públicos, um arquivo por vez, com intervalo entre as chamadas. Pedimos a liberação e a orientação sobre o limite de chamadas aceito.',
  ].filter(Boolean).join('\n');
}

function bloqueio(f) {
  const p = f.pausa, ccee = f.id === 'ccee', texto = ccee ? mensagemCCEE(p) : '', ok = h('span', { class: 'fino', role: 'status' });
  const post = async (b) => {
    b.disabled = true;
    const r = await fetch(`tentar/${f.id}`, { method: 'POST', headers: { 'X-Central': '1' } }).then((x) => x.json()).catch(() => ({ ok: false, mensagem: 'A central não respondeu.' }));
    ok.textContent = r.ok ? 'Tentando. O resultado aparece no topo da página.' : r.mensagem;
    if (!r.ok) b.disabled = false;
  };
  return h('div', { class: 'aviso', style: { display: 'block' } },
    h('div', { style: { display: 'flex', gap: '10px', 'margin-bottom': '8px' } }, h('span', { style: { 'margin-top': '3px' } }, icone('critico')), h('strong', {}, `${f.nome} bloqueou o acesso desta rede`)),
    h('p', { style: { 'max-width': '90ch' } }, `Nenhuma chamada sai para ${f.id === 'ons' ? 'o' : 'a'} ${f.nome} até ${quando(p.ate)}. Insistir tende a prolongar o bloqueio. ${ccee ? 'Outras pessoas na mesma rede podem estar sem acesso ao portal. ' : `Depois disso a central tenta de novo sozinha. Resposta do portal: HTTP ${p.status}.`}`,
      ccee ? 'Encaminhe a mensagem abaixo à TI ou à própria CCEE: 0800 591 4185 ou atendimento@ccee.org.br.' : null),
    ccee ? h('pre', { style: { margin: '10px 0' } }, texto) : null,
    h('div', { class: 'opcoes', style: { 'margin-top': '10px' } }, !ccee ? null : h('button', { type: 'button', class: 'botao', onclick: async () => { try { await navigator.clipboard.writeText(texto); ok.textContent = 'Mensagem copiada.'; } catch { ok.textContent = 'O navegador não deixou copiar: selecione o texto.'; } } }, 'Copiar mensagem'),
      h('button', { type: 'button', class: 'botao', onclick: (e) => post(e.currentTarget) }, 'Já liberaram: tentar de novo'), ok));
}

/** Como o site se mantém e de quem são os dados. */
function doSite(st) {
  return h('div', { class: 'tese' },
    h('p', {}, `O site se refaz sozinho a cada duas horas. Esta versão é de ${data(st.agora)} às ${st.agora.slice(11, 16)}, horário de Brasília. `, link(`${st.codigo}/actions`, 'Ver as atualizações'), ' · ', link(st.codigo, 'Código, método e limites')),
    h('p', { class: 'fino' }, 'Página independente, sem vínculo com ONS, CCEE ou ANEEL. Confira na fonte antes de usar em contrato. Nada aqui é recomendação de compra ou venda de energia.'));
}

const link = (href, texto) => h('a', { href, target: '_blank', rel: 'noopener' }, texto);
const CCBY = () => link('https://creativecommons.org/licenses/by/4.0/', 'CC BY 4.0');
/** De quem é cada dado e o que a licença pede que se diga. */
const creditos = (deck) => secao('Créditos e licenças', 'A central transforma os dados: soma, calcula médias por bacia e período, compara com referências.', h('dl', { class: 'ficha' }, [
  ['ONS e CCEE', ['Dados abertos em Creative Commons Atribuição, modificados. A carga dos últimos dias e a programada vêm da ', link('https://dados.ons.org.br/dataset/carga-energia-verificada', 'API de carga do ONS'), '. A licença de cada conjunto aparece no ', h('a', { href: '#catalogo' }, 'Catálogo'), '.']],
  ['ANEEL', ['Decisões, expansão, leilões, tarifas e bandeiras; e o lugar e a potência dos parques eólicos, do cadastro de geração (SIGA), que pesam o vento na estimativa de carga líquida. Contém informação dos ', link('https://dadosabertos.aneel.gov.br', 'dados abertos da ANEEL'), ', disponíveis sob a ', link('https://opendatacommons.org/licenses/odbl/1-0/', 'Open Database License (ODbL)'), '. Os arquivos deste site feitos com eles seguem a mesma licença.']],
  ['INPE', ['Chuva observada por dia e por hora, o ', link('https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM', 'MERGE'), ' do CPTEC (', link('https://doi.org/10.1175/2010WAF2222325.1', 'Rozante e outros, 2010'), '), ', CCBY(), ', como informa o ', link('https://data.inpe.br/bdc/stac/v1/collections/prec_merge_daily-1', 'catálogo do INPE'), ', modificada. No último dia, seis das 24 horas podem ser do GFS, da NOAA.']],
  ['NOAA', 'Índices climáticos, previsão GEFS de chuva, temperatura e vento, campos meteorológicos e chuva do GFS, chuva por dia e boletins dos aeroportos. Domínio público.'],
  ['Previsão de carga, carga líquida e PLD estimado', ['As contas são da central. As áreas, a carga de cada uma e parte da temperatura vêm do deck do PrevCargaDESSEM 3.0, publicado pelo ONS no ', link('https://github.com/ONSBR/prevcarga', 'GitHub'), ' em licença Apache 2.0. A identificação das estações é da central.']],
  ...(deck ? [['CCEE, deck do DESSEM', ['Entra na carga líquida prevista e no PLD estimado, e dá os limites de intercâmbio, com a data e a hora em cada gráfico. Vem do ', acervo(), ' e não é dado aberto: vale o ', link('https://www.ccee.org.br/web/guest/termos-de-uso', 'termo de uso'), ' do site dela, que só permite reproduzir sem fim lucrativo e com a fonte, a data e a hora.']]] : []),
  ['ECMWF', ['Previsão de chuva, temperatura, vento e campos meteorológicos para 15 dias. Copyright © European Centre for Medium-Range Weather Forecasts, ', link('https://www.ecmwf.int', 'www.ecmwf.int'), ', ', CCBY(), ', modificada. O ECMWF não responde por erro ou omissão nos dados.']],
  ['Copernicus', 'Previsão sazonal dos modelos europeus. Contém informação modificada do Copernicus Climate Change Service; nem a Comissão Europeia nem o ECMWF respondem pelo uso feito aqui.'],
  ['CVU previsto', ['As fórmulas e a previsão são da central, com os CVUs da CCEE. Os preços vêm da EIA e do BLS, do governo dos Estados Unidos, de domínio público; da ', link('https://aegis.acer.europa.eu/terminal/price_assessments', 'ACER'), ', agência de energia da União Europeia; do ', link('https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en', 'boletim semanal de petróleo da Comissão Europeia'), ' e do ', link('https://www.worldbank.org/en/research/commodity-markets', 'Banco Mundial'), ', os dois em ', CCBY(), ' e modificados; e do Banco Central do Brasil.']],
  ['CHIRPS v3', ['Chuva por mês. ', link('https://doi.org/10.15780/G2JQ0P', 'Climate Hazards Center, UC Santa Barbara'), ', ', CCBY(), ', modificada.']],
  ['UNIFEI', ['Índices do Atlântico Sul: ', link('https://meteorologia.unifei.edu.br/teleconexoes/', 'grupo de Souza e Reboita'), '.']],
  ['IBGE', 'População das cidades, estimativa de 2026, e contornos de bacias e estados. Costa e fronteiras dos países: Natural Earth.'],
  ['Mapa 3D das usinas', ['Relevo: ', link('https://www.ncei.noaa.gov/products/etopo-global-relief-model', 'ETOPO 2022'), ', da NOAA. Rios e lagos: ', link('https://www.naturalearthdata.com', 'Natural Earth'), '. Os dois são de domínio público e foram reduzidos pela central. Imagem de satélite: © ',
    link('https://esa-worldcover.org/en/data-access', 'ESA WorldCover 2021'), ', com dados modificados do Copernicus Sentinel (2021) processados pelo consórcio ESA WorldCover, licença CC BY 4.0; a central reduziu, clareou e sombreou a imagem, pintou as represas e completou a água da costa, onde a imagem acaba. Bacias: IBGE, de 2021, simplificadas.']],
].flatMap(([k, v]) => [h('dt', {}, k), h('dd', {}, v)])));

export default async function fontes() {
  const st = await dados('situacao');
  const situacao = (f) => {
    if (f.pausa) return [icone('critico'), ` Bloqueada até ${quando(f.pausa.ate)}`];
    if (f.bloqueio) return [icone('critico'), ` ${f.bloqueio}`];
    if (f.falhas?.length) return [icone('atencao'), ` ${num(f.falhas.length)} ${f.falhas.length === 1 ? 'falha' : 'falhas'}`];
    return f.conferido ? [icone('bom'), ' Em dia'] : [icone('neutro'), ' Ainda não conferida'];
  };
  const falhas = estatico ? [] : st.fontes.flatMap((f) => (f.falhas || []).map(([nome, erro]) => ({ fonte: f.nome, nome, erro })));
  const erros = Object.entries(st.erros).filter(([k]) => !(k.startsWith('pld.') && st.fontes.find((f) => f.id === 'ccee').pausa));
  const presa = st.fontes.filter((f) => f.pausa);
  return [
    cabeca('Fontes', 'O que a central baixa sozinha, quando conferiu cada fonte e até quando vai cada série.'), st.codigo ? doSite(st) : null, presa.map(bloqueio),
    tabela({ linhas: st.fontes, semOrdem: true, colunas: [
      { id: 'nome', nome: 'Fonte', tipo: 'texto' }, { id: 's', nome: 'Situação', tipo: 'texto', ver: (f) => h('span', { style: { display: 'inline-flex', gap: '6px', 'align-items': 'center' } }, situacao(f)) },
      { id: 'conferido', nome: 'Última conferência', tipo: 'texto', ver: (f) => quando(f.conferido) }, { id: 'novidade', nome: 'Último arquivo novo', tipo: 'texto', ver: (f) => quando(f.novidade) },
      { id: 'conjuntos', nome: 'Conjuntos no catálogo', tipo: 'numero' }, { id: 'portal', nome: 'Portal', tipo: 'texto', ver: (f) => (f.portal ? [h('a', { href: f.portal, target: '_blank', rel: 'noopener' }, f.portal.replace('https://', '')), f.id === 'monitor' ? ' e unifei.edu.br' : null] : f.id === 'monitor' ? 'cópia local do monitor' : 'noaa.gov (CPC, NCEI e PSL)') }] }),
    falhas.length ? secao('Falhas na última atualização', 'O arquivo anterior continua valendo até o novo chegar inteiro.', tabela({ linhas: falhas, colunas: [{ id: 'fonte', nome: 'Fonte', tipo: 'texto' }, { id: 'nome', nome: 'Arquivo', tipo: 'texto' }, { id: 'erro', nome: 'Erro', tipo: 'texto' }] })) : null,
    erros.length ? secao('Séries que não montaram', null, erros.map(([k, v]) => aviso('atencao', h('strong', {}, k), `: ${v}`))) : null,
    series(st), creditos(st.fontes.some((f) => f.id === 'acervo')),
  ];
}

const series = (st) => secao('Séries', 'Atrasada: passou do prazo habitual da fonte.', tabela({ linhas: st.series, altura: '620px', colunas: [
  { id: 'nome', nome: 'Série', tipo: 'texto', ver: (s) => (estatico && s.id === 'reservatorio.diario' ? s.nome : h('a', { href: `#series?id=${encodeURIComponent(s.id)}` }, s.nome)) }, { id: 'fonte', nome: 'Fonte', tipo: 'texto' }, { id: 'inicio', nome: 'Desde', tipo: 'data' }, { id: 'fim', nome: 'Até', tipo: 'data' },
  { id: 'atrasada', nome: 'Situação', tipo: 'texto', valor: (s) => (s.atrasada ? 'Atrasada' : 'Em dia'), ver: (s) => h('span', { style: { display: 'inline-flex', gap: '6px', 'align-items': 'center' } }, icone(s.atrasada ? 'atencao' : 'bom'), s.atrasada ? 'Atrasada' : 'Em dia') }, { id: 'linhas', nome: 'Linhas', tipo: 'numero' }] }));
