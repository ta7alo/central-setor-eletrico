// Menu por temas, situação das fontes e atualização.
import { h, s, dados, data, dia, esquecer, estatico, aviso, icone, carregarRefs, ErroDados } from './nucleo.js';
import { esconderDica } from './graficos.js';

// [endereço, nome no menu, ícone]. As previsões se separam pelo horizonte: a de 15 dias sai todo dia; a de meses, uma vez por mês.
const TEMAS = [
  ['', [['mesa', 'Mesa', 'M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z'], ['radar', 'Fora do comum', 'M12 3v2M12 19v2M3 12h2M19 12h2M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z']]],
  ['Água, carga e geração', [['hidrologia', 'Hidrologia', 'M2 7c2 0 3-2 5-2s3 2 5 2 3-2 5-2 3 2 5 2M2 13c2 0 3-2 5-2s3 2 5 2 3-2 5-2 3 2 5 2M2 19c2 0 3-2 5-2s3 2 5 2 3-2 5-2 3 2 5 2'],
    ['ena', 'ENA', 'M3 3v18h18M6 17c2 0 2-7 5-7s3 4 5 4 2-8 5-8M6 19c4 0 5-4 8-4s4 2 7 2'],
    ['chuva-observada', 'Chuva observada', 'M7 3h10v3a5 5 0 0 1-3 4.600V21h-4V10.600A5 5 0 0 1 7 6zM10 14h2M10 17.500h2'],
    ['carga', 'Carga e geração', 'M2 12h4l3-8 5 16 3-8h5'], ['carga-liquida', 'Carga líquida', 'M3 21V9h4v12M10 21v-7h4v7M17 21v-10h4v10M3 5h4M10 3v6l-2-2M10 9l2-2M17 7h4'], ['programa', 'Programa do dia', 'M4 5h16v16H4zM8 2v5M16 2v5M8 12h8M8 16h5'], ['termicas', 'Térmicas', 'M12 3c1 4 5 6 5 11a5 5 0 0 1-10 0c0-2 1-4 2-5 0 2 1 3 2 3 1-3-1-6 1-9z'],
    ['sobra', 'Sobra de energia', 'M13 2L5 13h5l-1 9 8-12h-5zM3 3l18 18']]],
  ['Operação do sistema', [['operacao', 'Operação do dia', 'M4 4h6v5H4zM14 4h6v5h-6zM9 15h6v5H9zM10 6.500h4M7 9l4 6M17 9l-4 6'],
    ['intercambio', 'Intercâmbio e limites', 'M3 8h15M14 4l4 4-4 4M21 16H6M10 12l-4 4 4 4'], ['cascatas', 'Diagramas das usinas', 'M8 3h8l-2.500 5h-3zM12 8v3M8 11h8l-2.500 5h-3zM12 16v2M4 21c2 0 2-2 4-2s2 2 4 2 2-2 4-2 2 2 4 2'],
    ['mapa-usinas', 'Mapa 3D das usinas', 'M3 17l6-3 6 3 6-3V6l-6 3-6-3-6 3zM9 6v8M15 9v8M12 3v3'], ['entenda', 'Entenda a operação', 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.7.300-1 .8-1 1.700M12 16.500v.1']]],
  ['Preço e regulação', [['preco', 'PLD e CMO', 'M3 3v18h18M7 15l4-5 3 3 5-7'], ['pld-estimado', 'PLD estimado', 'M3 3v18h18M6 14l4-4 3 3M15 11l2-2M19 7l1-1M16 16h.01M19 14h.01M13 17h.01'], ['cvu-previsto', 'CVU previsto', 'M9 3c1 4 5 5.5 5 10.5a5 5 0 0 1-10 0c0-2.5 1.5-4 2.5-5.5.5 1.5 1 2 1.5 2.5C9 8.5 9.5 6 9 3zM19 20V9M16 12l3-3 3 3'], ['forma', 'Forma do preço', 'M3 3v18h18M6 17h3v-5h3v3h3V7h3v7h2'],
    ['pmo', 'Projeção do PMO', 'M3 3v18h18M6 15l5-3M11 12l9-7M11 12l9 1M11 12l9 6'], ['gsf', 'GSF', 'M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11zM8.500 14h7'],
    ['regulatorio', 'Regulatório', 'M6 2h9l5 5v15H6zM14 2v6h6M9 13h8M9 17h8']]],
  ['Previsão para 15 dias', [['chuva', 'Chuva', 'M7 15a4 4 0 0 1 .5-8A6 6 0 0 1 19 9a3.5 3.5 0 0 1-1 6.900M8 18l-1 3M13 18l-1 3M18 18l-1 3'],
    ['temperatura', 'Temperatura', 'M14 14V5a2 2 0 0 0-4 0v9a4 4 0 1 0 4 0zM12 9v8'], ['campos', 'Campos meteorológicos', 'M12 12a2.500 2.500 0 1 0-2.500-2.500M12 12a2.500 2.500 0 1 0 2.500 2.500M9.500 9.500C9.500 6 13 3 18 4M14.500 14.500c0 3.500-3.500 6.500-8.500 5.500'],
    ['carga-prevista', 'Carga', 'M2 14h4l3-8 4 12 2-6M17 12h1M20 12h2']]],
  ['Previsão para meses', [['chuva-meses', 'Chuva', 'M4 5h16v16H4zM4 10h16M8 2v5M16 2v5M12 13c-2 2.5-2 4.5 0 4.500s2-2 0-4.5'],
    ['temperatura-meses', 'Temperatura', 'M4 5h16v16H4zM4 10h16M8 2v5M16 2v5M12 13v5M10 18h4']]],
  ['Clima', [['clima', 'El Niño e índices', 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18'],
    ['clima-ena', 'Clima e ENA', 'M3 3v18h18M8 16h.01M10 12h.01M13 13h.01M15 9h.01M18 7h.01'], ['similares', 'Anos de similaridade', 'M3 12a9 9 0 1 0 3-6.700L3 8M3 3v5h5M12 7v5l3 2']]],
  ['Dados', [['series', 'Séries', 'M3 3v18h18M7 16c3 0 3-8 6-8s2 5 6 5'],
    ['catalogo', 'Catálogo', 'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'],
    ['fontes', 'Fontes', 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4']]],
];
const PAGINAS = TEMAS.flatMap(([tema, itens]) => itens.map(([id, nome]) => ({ id, nome, tema })));
// Endereços de antes da separação por temas: links guardados continuam abrindo.
const ANTIGOS = { quinzena: 'chuva', chuva: 'chuva-meses', relacao: 'clima-ena' };
const conteudo = document.getElementById('conteudo'), estado = document.getElementById('estado');
const menu = document.getElementById('menu'), painel = document.getElementById('painel'), abre = document.getElementById('abre');
const situacao = document.getElementById('situacao'), acoes = document.getElementById('acoes');

for (const [tema, itens] of TEMAS) {
  menu.append(h('div', { class: tema ? 'tema' : 'inicio' }, tema ? h('h2', {}, tema) : null,
    itens.map(([id, nome, traco]) => h('a', { href: `#${id}` }, s('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' }, s('path', { d: traco })), nome))));
}

// O menu fica na vertical, ao lado da página. A gota com o raio abre, e ele permanece aberto de uma página para outra e na próxima visita, até outro clique nela.
// Em tela estreita não cabem os dois: ali o menu cobre a página e fecha também ao escolher.
const cabe = matchMedia('(min-width: 761px)'), ONDE = 'central.menu';
const aberto = () => document.body.classList.contains('menu-aberto');
const guardado = () => { try { return localStorage.getItem(ONDE) === 'aberto'; } catch { return false; } }; // navegador que não deixa guardar: começa fechado
function abrirMenu(sim) {
  document.body.classList.toggle('menu-aberto', sim);
  abre.setAttribute('aria-expanded', String(sim));
  if (sim) mostrarAtual();
}
/** Num menu mais alto que a tela, a página aberta aparece sem rolar. */
function mostrarAtual() {
  const a = menu.querySelector('[aria-current]');
  if (a && (a.offsetTop < painel.scrollTop || a.offsetTop + a.offsetHeight > painel.scrollTop + painel.clientHeight)) painel.scrollTop = a.offsetTop - painel.clientHeight / 2;
}
abre.addEventListener('click', () => {
  abrirMenu(!aberto());
  if (cabe.matches) try { localStorage.setItem(ONDE, aberto() ? 'aberto' : 'fechado'); } catch { /* vale só nesta visita */ }
});
menu.addEventListener('click', (e) => { if (!cabe.matches && e.target.closest('a')) abrirMenu(false); });
cabe.addEventListener('change', () => abrirMenu(cabe.matches && guardado()));
abrirMenu(cabe.matches && guardado());

// Aqui o que vem depois do # é a página: seguir o link levaria à Mesa.
document.querySelector('.pular').addEventListener('click', (e) => { e.preventDefault(); conteudo.focus(); });

// ---------------------------------------------------------------- páginas

function endereco() {
  let [id, q] = location.hash.slice(1).split('?');
  const params = Object.fromEntries(new URLSearchParams(q || ''));
  if (id === 'clima' && ANTIGOS[params.parte]) {
    id = ANTIGOS[params.parte]; delete params.parte;
    history.replaceState(null, '', `#${id}${Object.keys(params).length ? `?${new URLSearchParams(params)}` : ''}`);
  }
  return { ...(PAGINAS.find((p) => p.id === id) || PAGINAS[0]), params };
}

let vez = 0;
async function abrir({ rolar = true } = {}) {
  const { id, nome, tema: grupo, params } = endereco(), v = ++vez;
  esconderDica();
  for (const a of menu.querySelectorAll('a')) if (a.hash === `#${id}`) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  mostrarAtual();
  document.title = `${grupo.startsWith('Previsão') ? `${nome}, ${grupo.toLowerCase()}` : nome} · Mileto`;
  conteudo.classList.add('espera');
  let filhos;
  try {
    await carregarRefs();
    filhos = await (await import(`./paginas/${id}.js`)).default(params);
  } catch (e) {
    console.error(e);
    const semDados = e instanceof ErroDados && e.status === 404 && !estatico;
    filhos = semDados && ultima?.progresso.rodando
      ? aviso('neutro', h('strong', {}, 'Baixando os dados pela primeira vez.'), ' São cerca de 1,2 GB, quase tudo do ONS; só o resumo fica guardado. A página abre sozinha quando terminar.')
      : semDados && ultima && !ultima.series.length
        ? aviso('neutro', h('strong', {}, 'Ainda não há dados neste computador.'), ' Clique em Atualizar, no alto da página. A primeira carga baixa cerca de 1,2 GB, guarda só o resumo, e a página abre sozinha quando terminar.')
        : aviso('atencao', e instanceof ErroDados ? e.message : 'A página não abriu por um erro interno. O detalhe está no console do navegador (F12).');
  }
  if (v !== vez) return;
  conteudo.replaceChildren(...[filhos].flat(Infinity).filter(Boolean));
  if (grupo) conteudo.querySelector('.cabeca')?.prepend(h('p', { class: 'trilha' }, grupo));
  conteudo.classList.remove('espera');
  if (rolar) scrollTo(0, 0);
}
addEventListener('hashchange', () => abrir());

// ---------------------------------------------------------------- situação das fontes

const PARADO = 7;       // horas sem site novo até avisar: ele se refaz a cada duas
const CONFERE = 600000; // no site aberto, de quanto em quanto tempo procurar versão nova
let ultima = null, relogio;
const botao = h('button', { type: 'button', class: 'botao', onclick: () => atualizar() }, 'Atualizar');

/** O site se refaz sozinho; a cópia de leitura, não, e por isso não fica parada. */
const siteParado = (st) => !!st.codigo && Date.now() / 1000 - st.segundos > PARADO * 3600;
/** Quando a cópia foi feita. No site, avisa também se ele parou. */
function feitaEm(st) {
  const hora = `${data(st.agora)} às ${st.agora.slice(11, 13)}h${st.agora.slice(14, 16)}`;
  return siteParado(st) ? h('a', { href: '#fontes' }, icone('atencao'), `Site parado desde ${hora}`) : h('span', {}, `${st.codigo ? 'Atualizado em' : 'Cópia de leitura de'} ${hora}`);
}

function mostrarEstado(st) {
  botao.disabled = st.progresso.rodando;
  if (st.progresso.rodando) {
    situacao.replaceChildren(h('span', { title: st.progresso.mensagem }, `Atualizando. ${st.progresso.mensagem}`));
    estado.replaceChildren(h('span', {}, `Atualizando. ${st.progresso.mensagem}`));
    return;
  }
  const ate = st.series.find((x) => x.id === 'ena.subsistema')?.fim; // a data que vale para a mesa: o ONS solta parte dos reservatórios um dia antes
  // Os três portais do setor aparecem sempre; as fontes de clima, só quando há problema.
  const fontes = st.fontes.filter((f) => ['ons', 'ccee', 'aneel'].includes(f.id) || f.pausa || f.bloqueio || f.falhas?.length).map((f) => {
    const bloqueada = f.pausa || f.bloqueio, falhou = f.falhas?.length;
    return bloqueada ? ['critico', `${f.nome} ${f.id === 'ons' ? 'bloqueado' : 'bloqueada'}`] : falhou ? ['atencao', `${f.nome} com falha`]
      : f.conferido ? ['bom', f.id === 'ons' && ate ? `ONS até ${dia(ate)}` : `${f.nome} em dia`] : ['neutro', `${f.nome} ainda sem conferência`];
  });
  estado.replaceChildren(...(estatico ? [feitaEm(st)] : []), ...fontes.map(([tipo, texto]) => h('a', { href: '#fontes' }, icone(tipo), texto)));
  // Na barra, à vista o tempo todo: a hora dos dados e, se houver, o problema.
  const ruins = fontes.filter(([tipo]) => tipo === 'critico' || tipo === 'atencao'), problema = ruins.length > 1 ? `${ruins.length} fontes com falha` : ruins[0]?.[1], parado = estatico && siteParado(st);
  const hora = estatico ? `${dia(st.agora)} às ${st.agora.slice(11, 13)}h${st.agora.slice(14, 16)}` : fontes.find(([, texto]) => texto.startsWith('ONS'))?.[1];
  situacao.replaceChildren(h('a', { href: '#fontes', title: 'Situação de cada fonte' }, icone(ruins.some(([tipo]) => tipo === 'critico') ? 'critico' : problema || parado ? 'atencao' : fontes.some(([tipo]) => tipo === 'bom') ? 'bom' : 'neutro'),
    h('span', {}, h('span', { class: 'hora' }, estatico ? h('span', { class: 'longo' }, parado ? 'Site parado desde ' : 'Atualizado em ') : null, hora), problema ? h('span', { class: 'problema' }, h('span', { class: 'virgula' }, ', '), problema) : null)));
}

async function conferir() {
  clearTimeout(relogio);
  try {
    esquecerSituacao();
    const st = await dados('situacao');
    const mudou = ultima && (ultima.montado !== st.montado || (ultima.progresso.rodando && !st.progresso.rodando));
    if (ultima && ultima.tela !== st.tela) { location.reload(); return; } // a tela mudou de versão: os dados novos podem precisar dela
    ultima = st;
    mostrarEstado(st);
    if (mudou) { esquecer(); abrir({ rolar: false }); }
    if (!estatico || st.codigo) relogio = setTimeout(conferir, estatico ? CONFERE : st.progresso.rodando ? 2500 : 120000);
  } catch (e) {
    if (estatico && ultima) { relogio = setTimeout(conferir, CONFERE); return; } // queda de rede de quem lê: a página continua valendo
    for (const el of [situacao, estado]) el.replaceChildren(h('span', {}, icone('critico'), 'Central fora do ar'));
    if (!estatico) relogio = setTimeout(conferir, 10000);
  }
}
// A situação muda sozinha: nunca fica guardada entre consultas.
function esquecerSituacao() { dados.esquecer('situacao'); }

async function atualizar() {
  botao.disabled = true;
  try { await fetch('atualizar', { method: 'POST', headers: { 'X-Central': '1' } }); } catch { /* conferir() mostra que a central saiu do ar */ }
  setTimeout(async () => {
    await conferir();
    if (ultima && !ultima.series.length) abrir({ rolar: false }); // primeira carga: a página passa a dizer que está baixando
  }, 400);
}

if (!estatico) acoes.append(botao);
await conferir();
abrir();
