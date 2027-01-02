// CVU previsto: o próximo ajuste do CVU conjuntural e do estrutural da CCEE, usina a usina, e a prova contra os arquivos que ela já publicou.
import { h, dados, num, sinal, ms, mes, data, titulo, MESES, segmentos, seletor, cabeca, secao, tabela, trocar, gravar, aviso, estatico, entregar, solta } from '../nucleo.js';
import { grafico, pequenos } from '../graficos.js';
import { calor, divergente } from '../calor.js';
import { comTitulo, largo, veja } from '../partes.js';
import { fatos, fora, notas, opcional } from '../clima/comum.js';

const CCEE = ['cvu.conjuntural', 'cvu.revisado', 'cvu.estrutural'], PRECOS = ['cvu.precos', 'cvu.projecao', 'cvu.dolar'], REF = [...CCEE, ...PRECOS], CONJ = ['cvu.conjuntural', ...PRECOS], ESTR = ['cvu.estrutural', ...PRECOS];
const FONTE = 'cálculo da central com os CVUs da CCEE e preços abertos da EIA, da ACER, da Comissão Europeia, do Banco Mundial e do Banco Central';
const dePmo = (p) => mes(`${p}-01`), curto = (p) => `${MESES[+p.slice(5, 7) - 1]}/${p.slice(2, 4)}`, reais = (v, casas = 2) => `R$ ${num(v, casas)}`, pct = (v, casas = 1) => `${sinal(v, casas)}%`, muda = (novo, antes) => (novo == null || !antes ? null : 100 * (novo / antes - 1));
const nomeDe = (u) => titulo(u.usina) + (u.repete ? `, contrato até ${curto(u.termino)}` : ''), vezes = (n, total) => `${n} de ${total}`;
const segue = (r, u) => (u.formula.length ? u.formula.map((f, i) => `${f.indice === 'usd' ? 'parcela fixa em dólar' : f.indice === 'brl' ? 'parcela com inflação' : r.grupos[f.indice]}${u.formula.length > 1 ? ` ${num(f.parte)}%` : ''}`).join(' + ') : r.grupos[u.grupo]);
const ate = (d) => (d.length > 7 ? data(d) : curto(d)), previstos = (u, comImposto) => (comImposto ? u.com_imposto : u.previsto);

// ---------------------------------------------------------------- o que muda

/** Do que é feita a variação do próximo PMO: a cotação do combustível, o dólar com a inflação, e o imposto que sai da conta. */
function partes(r, comImposto) { // o imposto só entra na figura enquanto o publicado o tem
  const g = r.por_indice, nomes = { hh: 'HH', oleo: 'Óleo', carvao: 'Carvão', usd: 'Dólar', brl: 'IPCA', '': 'Outras' }, breves = { Diesel: 'Dies.', Carvão: 'Carv.', Outras: 'Outr.' }, rotulos = g.map((q) => nomes[q.grupo] ?? q.nome), series = [['Cotação do combustível', 'var(--c1)'], ['Dólar e inflação', 'var(--c4)'], ...(comImposto || !r.imposto.falta ? [] : [['PIS e Cofins', 'var(--contexto)']])];
  return grafico({
    titulo: `O que muda no PMO de ${dePmo(r.meses[0])}`, sub: `% do CVU conjuntural de ${dePmo(r.pmo)}, na média das usinas de cada índice`, ref: CONJ, fonte: FONTE, unidade: '%', casas: 1, altura: 290, tipoX: 'cat', x: g.map((_, i) => i), rotulos, marcasX: (larg) => rotulos.map((n, i) => [i, larg / g.length < 46 ? breves[n] ?? n : n]), empilhar: true,
    formatoX: (i) => `${g[i].nome}, ${g[i].usinas} ${g[i].usinas === 1 ? 'usina' : 'usinas'}`, nomeX: 'Índice', series: series.map(([nome, cor], k) => ({ nome, cor, tipo: 'coluna', v: g.map((q) => q.partes[k]) })), extra: (i) => [[pct((comImposto ? g[i].com_imposto : g[i].variacao)[0]), 'ao todo']],
  });
}

const escalaDe = (v) => { const m = Math.max(10, Math.ceil(Math.max(...v.flat().filter((x) => x != null).map(Math.abs)) / 10) * 10); return divergente(-m, 0, m); };

function porMes(r, comImposto) {
  const g = r.por_indice, v = g.map((q) => (comImposto ? q.com_imposto : q.variacao)), onde = r.adiante.findIndex((a) => a >= 1);
  return calor({
    titulo: 'Os próximos seis PMOs', sub: `Variação do CVU conjuntural contra o de ${dePmo(r.pmo)}, em %, na média das usinas de cada índice${comImposto ? ', com o PIS e a Cofins ainda na conta' : ''}`, ref: CONJ, fonte: FONTE, unidade: '%', escala: escalaDe(v), nomeMeio: 'sem mudança', nomeLinhas: 'Índice',
    linhas: g.map((q) => ({ nome: q.nome })), colunas: r.meses.map((p) => ({ nome: curto(p), completo: `PMO de ${dePmo(p)}` })), divisa: onde > 0 ? onde : undefined,
    nota: `${onde > 0 ? 'À esquerda da linha, a cotação do mês já fechou. À direita' : 'Nos meses cuja cotação ainda não fechou'}, ${r.edicao ? 'o Henry Hub segue a projeção da EIA e ' : ''}os outros índices e o dólar ficam no último preço: é um ponto de partida, não uma aposta.`,
    celula: (i, j) => (v[i][j] == null ? null : { valor: v[i][j], texto: sinal(v[i][j], 1), titulo: `${g[i].nome}, PMO de ${dePmo(r.meses[j])}`, dica: [[pct(v[i][j]), `contra ${dePmo(r.pmo)}`], [dePmo(r.cotacoes[j]), 'mês da cotação e do dólar'], [data(r.entra[j]), 'segundo sábado, quando o ONS costuma adotar']] }),
  });
}

/** O estrutural tem um valor por ano: a variação de cada um, no PMO escolhido. */
function porAno(r, m) {
  const g = r.por_indice.filter((q) => q.estrutural), v = g.map((q) => q.estrutural[m]), anos = r.anos[m];
  return largo(calor({
    titulo: `Estrutural do PMO de ${dePmo(r.meses[m])}`, sub: `Variação contra o de ${dePmo(r.estrutural)}, em %, na média das usinas de cada índice, por ano do horizonte`, ref: ESTR, fonte: FONTE, unidade: '%', escala: escalaDe(v), nomeMeio: 'sem mudança', nomeLinhas: 'Índice',
    linhas: g.map((q) => ({ nome: q.nome })), colunas: anos.map((a) => ({ nome: String(a) })),
    nota: r.troca.slice(0, m + 1).some(Boolean) ? 'Já com a curva futura trocada no PMO de maio, janeiro ou setembro. Cada ano responde só a uma parte do que o preço à vista andou, na medida das trocas passadas.' : 'Antes da próxima troca da curva futura, só o dólar mexe com gás e carvão. Óleo e diesel usam no primeiro ano a média de 12 meses da cotação, que anda todo mês.',
    celula: (i, j) => ({ valor: v[i][j], texto: sinal(v[i][j], 1), titulo: `${g[i].nome}, ${anos[j]}`, dica: [[pct(v[i][j]), `contra o PMO de ${dePmo(r.estrutural)}`]] }),
  }));
}

// ---------------------------------------------------------------- usina a usina

const doGrupo = (r, g) => r.usinas.filter((u) => g === 'todos' || u.grupo === g);

function tabelaConjuntural(r, g, comImposto, escolhida, escolher) {
  const grupo = `Previsto${comImposto ? ', com PIS e Cofins' : ''}, R$/MWh`, v = (u, m) => previstos(u, comImposto)[m], meia = (u) => (v(u, 0) * (u.faixa[0] ?? 0)) / 100;
  return tabela({
    linhas: doGrupo(r, g), nome: `CVU conjuntural previsto ${r.meses[0]}`, ref: CONJ, altura: '520px', ordem: { id: 'muda', desc: false }, escolhida: (u) => u.chave === escolhida, aoClicar: escolher, vazio: 'Nenhuma usina segue este índice.',
    nota: `Faixa: onde coube o erro de ${r.teste.segura}% dos casos do teste, para usinas do mesmo índice. Traço: o contrato acaba antes do PMO. Fonte: ${FONTE}.`,
    colunas: [{ id: 'usina', nome: 'Usina', tipo: 'texto', valor: nomeDe }, { id: 'publicado', nome: `PMO ${curto(r.pmo)}`, tipo: 'numero', casas: 2, grupo: 'Publicado, R$/MWh' },
      { id: 'm0', nome: `PMO ${curto(r.meses[0])}`, tipo: 'numero', casas: 2, grupo, valor: (u) => v(u, 0), ver: (u) => (v(u, 0) == null ? '–' : h('strong', {}, num(v(u, 0), 2))) }, { id: 'muda', nome: 'Variação, %', tipo: 'numero', casas: 1, sinal: true, grupo, valor: (u) => muda(v(u, 0), u.publicado) },
      { id: 'faixa', nome: 'Faixa', tipo: 'numero', grupo, valor: meia, ver: (u) => (v(u, 0) == null ? '–' : `${num(v(u, 0) - meia(u))} a ${num(v(u, 0) + meia(u))}`) }, { id: 'segue', nome: 'O que segue', tipo: 'texto', grupo: ' ', valor: (u) => segue(r, u) }, ...r.meses.slice(1).map((p, k) => ({ id: `m${k + 1}`, nome: curto(p), tipo: 'numero', casas: 2, grupo: 'PMOs seguintes, R$/MWh', valor: (u) => v(u, k + 1) })),
      { id: 'aliquota', nome: 'PIS e Cofins, %', tipo: 'numero', casas: 2, grupo: 'Da usina' }, { id: 'termino', nome: 'Contrato até', tipo: 'texto', grupo: 'Da usina', valor: (u) => u.termino, ver: (u) => (u.termino ? curto(u.termino) : '–') }],
  });
}

function tabelaEstrutural(r, g, m, escolhida, escolher) {
  const anos = r.anos[m], hoje = (u, a) => u.estrutural.publicado[u.estrutural.anos.indexOf(a)] ?? null, v = (u, k) => u.estrutural.previsto[m]?.[k] ?? null;
  return tabela({
    linhas: doGrupo(r, g).filter((u) => u.estrutural.anos.length), nome: `CVU estrutural previsto ${r.meses[m]}`, ref: ESTR, altura: '520px', ordem: { id: 'muda', desc: false }, escolhida: (u) => u.chave === escolhida, aoClicar: escolher, vazio: 'Nenhuma usina segue este índice.', nota: `Publicado no PMO de ${dePmo(r.estrutural)}; previsto para o de ${dePmo(r.meses[m])}. R$/MWh, sem PIS e Cofins, como a CCEE já publica o estrutural. Fonte: ${FONTE}.`,
    colunas: [{ id: 'usina', nome: 'Usina', tipo: 'texto', valor: nomeDe }, { id: 'antes', nome: 'Publicado', tipo: 'numero', casas: 2, grupo: `${anos[0]}, R$/MWh`, valor: (u) => hoje(u, anos[0]) }, { id: 'depois', nome: 'Previsto', tipo: 'numero', casas: 2, grupo: `${anos[0]}, R$/MWh`, valor: (u) => v(u, 0), ver: (u) => (v(u, 0) == null ? '–' : h('strong', {}, num(v(u, 0), 2))) },
      { id: 'muda', nome: 'Variação, %', tipo: 'numero', casas: 1, sinal: true, grupo: `${anos[0]}, R$/MWh`, valor: (u) => muda(v(u, 0), hoje(u, anos[0])) }, { id: 'segue', nome: 'O que segue', tipo: 'texto', grupo: ' ', valor: (u) => segue(r, u) },
      ...anos.slice(1).flatMap((a, k) => [{ id: `h${a}`, nome: 'Publicado', tipo: 'numero', casas: 2, grupo: String(a), valor: (u) => hoje(u, a) }, { id: `p${a}`, nome: 'Previsto', tipo: 'numero', casas: 2, grupo: String(a), valor: (u) => v(u, k + 1) }])],
  });
}

/** O que saiu, o que o previsor teria dito um mês antes, e o que ele diz dos próximos. */
function daUsina(r, u, comImposto) {
  const passado = new Map(u.historico), teste = new Map(u.teste), meses = [...passado.keys(), ...r.meses], v = new Map(r.meses.map((p, k) => [p, k])), prev = previstos(u, comImposto), ultimo = u.historico.at(-1);
  const linha = (f) => meses.map((p) => f(p) ?? null), borda = (sentido) => linha((p) => (v.has(p) ? (prev[v.get(p)] == null ? null : prev[v.get(p)] * (1 + (sentido * (u.faixa[v.get(p)] ?? 0)) / 100)) : p === ultimo[0] ? ultimo[1] : null));
  return grafico({
    titulo: `CVU conjuntural, ${nomeDe(u)}`, sub: `R$/MWh, por PMO. Segue: ${segue(r, u)}.`, ref: CONJ, fonte: FONTE, unidade: 'R$/MWh', casas: 2, altura: 320, x: meses.map((p) => ms(`${p}-01`)), formatoX: (t) => `PMO de ${mes(t)}`, nomeX: 'PMO',
    faixa: { nome: `Faixa de ${r.teste.segura}% dos casos do teste`, min: borda(-1), max: borda(1), cor: 'var(--destaque)' }, marcas: [{ x: ms(`${r.meses[0]}-01`), nome: 'previsão', lado: 'dir' }],
    series: [{ nome: 'Publicado pela CCEE', v: linha((p) => passado.get(p)), cor: 'var(--tinta)', largura: 2.5 }, { nome: 'O que o previsor diria um mês antes', v: linha((p) => teste.get(p)), cor: 'var(--c2)', traco: true }, { nome: 'Previsão', v: linha((p) => (v.has(p) ? prev[v.get(p)] : p === ultimo[0] ? ultimo[1] : null)), cor: 'var(--destaque)', largura: 2.5 }],
    extra: (i) => { const a = passado.get(meses[i]), b = teste.get(meses[i]); return a && b ? [[pct(muda(b, a)), 'erro do previsor']] : []; },
    nota: u.partes && !comImposto && u.partes[2] ? `No PMO de ${dePmo(r.meses[0])}: cotação ${sinal(u.partes[0], 2)}, dólar e inflação ${sinal(u.partes[1], 2)}, PIS e Cofins ${sinal(u.partes[2], 2)}, em R$/MWh.` : null,
  });
}

function anosDaUsina(r, u) {
  const e = u.estrutural, k = r.troca.findIndex(Boolean), quais = [...new Set([0, k > 0 ? k : 0])], anos = r.anos[quais.at(-1)], cores = ['var(--destaque)', 'var(--c2)'];
  if (!e.anos.length || !e.previsto[0]) return aviso('neutro', `${nomeDe(u)} não está no CVU estrutural do PMO de ${dePmo(r.estrutural)}.`);
  return grafico({
    titulo: `CVU estrutural, ${nomeDe(u)}`, sub: 'R$/MWh, por ano do horizonte', ref: ESTR, fonte: FONTE, unidade: 'R$/MWh', casas: 2, altura: 320, tipoX: 'cat', x: anos.map((_, i) => i), rotulos: anos.map(String), nomeX: 'Ano',
    series: [{ nome: `Publicado, PMO de ${dePmo(r.estrutural)}`, v: anos.map((a) => e.publicado[e.anos.indexOf(a)] ?? null), cor: 'var(--tinta)', largura: 2.5 }, ...quais.map((m, i) => ({ nome: `Previsto, PMO de ${dePmo(r.meses[m])}${m ? ', na troca da curva' : ''}`, v: anos.map((a) => e.previsto[m]?.[r.anos[m].indexOf(a)] ?? null), cor: cores[i], largura: 2.5, traco: !m && quais.length > 1 }))],
  });
}

// ---------------------------------------------------------------- baixar como a CCEE publica

/** Um botão por tabela. O arquivo vem pronto da central, para sair igual ao do portal até no separador. */
function baixar(comImposto) {
  const botao = (nome, qual) => h('button', { type: 'button', class: 'botao', style: { 'min-height': '36px' }, onclick: async (e) => {
    const b = e.currentTarget; b.disabled = true;
    try { const a = (await dados('cvu-arquivos'))[qual()]; entregar(new Blob([a.texto], { type: 'text/csv;charset=utf-8' }), a.nome); } catch (x) { alert(x.message); } finally { b.disabled = false; }
  } }, nome);
  return h('div', { class: 'campo' }, h('span', {}, 'Baixar no formato da CCEE'), h('div', { style: { display: 'flex', gap: '8px' } }, botao('CVU conjuntural', () => (comImposto() ? 'conjuntural_com_imposto' : 'conjuntural')), botao('CVU estrutural', () => 'estrutural')));
}

const sobreOArquivo = (r, comImposto) => `Os arquivos no formato da CCEE têm as mesmas colunas, na mesma ordem e com os mesmos separadores dos que a CCEE publica, para os PMOs de ${dePmo(r.meses[0])} a ${dePmo(r.meses.at(-1))}. ${!r.imposto.falta ? '' : comImposto ? 'O conjuntural sai com PIS e Cofins, como na tabela. ' : 'O conjuntural sai sem PIS e Cofins, como na tabela. '}${r.so_estrutural ? `O estrutural traz também ${r.so_estrutural} usinas que ainda não estão no conjuntural. ` : ''}Só o nome do arquivo diz que é previsão. No Excel em português, abra por Dados, De Texto/CSV.`;

// ---------------------------------------------------------------- a prova

const DUAS = [['Previsor', 'erro', 'var(--destaque)'], ['Repetir o último CVU', 'repetir', 'var(--neutro)']], barras = (linhas) => DUAS.map(([nome, c, cor]) => ({ nome, cor, tipo: 'coluna', v: linhas.map((l) => l[c]) }));
const comum = { ref: CCEE, fonte: 'cálculo da central, contra os CVUs publicados pela CCEE', unidade: '%', casas: 1, altura: 270, tipoX: 'cat' };

function provaPorMes(r) {
  const l = r.teste.por_mes;
  return largo(grafico({ ...comum, titulo: 'Erro em cada PMO, com o mês da cotação já fechado', sub: 'Erro médio do CVU conjuntural, em %, nas usinas que seguem alguma cotação', x: l.map((_, i) => i), rotulos: l.map((q) => curto(q.pmo)), formatoX: (i) => `PMO de ${dePmo(l[i].pmo)}`, nomeX: 'PMO', series: barras(l) }));
}

function provaPorAntecedencia(r) {
  const l = r.teste.por_adiante, nome = (k) => (k ? `${k} ${k === 1 ? 'mês' : 'meses'}` : 'Fechado');
  return grafico({ ...comum, titulo: 'Conjuntural: quanto mais longe, mais erro', sub: 'Erro médio, em %, por quantos meses faltam para a cotação fechar', x: l.map((_, i) => i), rotulos: l.map((q) => nome(q.adiante)), formatoX: (i) => (l[i].adiante ? `Cotação de ${nome(l[i].adiante)} à frente` : 'Mês da cotação já fechado'), nomeX: 'Antecedência', series: barras(l),
    extra: (i) => [[vezes(l[i].ganhou, l[i].meses), 'PMOs em que o previsor foi melhor']] });
}

function provaDasTrocas(r) {
  const l = r.teste.trocas.filter((q) => q.ano === 0), e = r.teste.entre_trocas[0];
  return grafico({ ...comum, titulo: 'Estrutural: o primeiro ano, quando a curva troca', sub: 'Erro médio, em %, nos PMOs de janeiro, maio e setembro, com o mês da cotação já fechado', x: l.map((_, i) => i), rotulos: l.map((q) => curto(q.pmo)), formatoX: (i) => `PMO de ${dePmo(l[i].pmo)}`, nomeX: 'PMO', series: barras(l),
    nota: e ? `Entre uma troca e outra só o dólar e as médias andam, e a conta repete o estrutural com erro médio de ${num(e.erro, 2)}%, contra ${num(e.repetir, 2)}% de repetir o último.` : null });
}

const provaPorIndice = (r) => tabela({
  linhas: r.teste.por_grupo, semOrdem: true, nome: 'Erro do CVU previsto por índice', ref: CCEE, nota: `CVU conjuntural, com o mês da cotação já fechado, de ${dePmo(r.teste.de)} a ${dePmo(r.teste.ate)}. Erro típico: a mediana. As que só seguem a inflação mudam uma vez por ano; nos outros meses, os dois acertam. Fonte: cálculo da central.`,
  colunas: [{ id: 'grupo', nome: 'O que a usina segue', tipo: 'texto', valor: (l) => r.grupos[l.grupo] }, { id: 'casos_usinas', nome: 'Contratos', tipo: 'numero' }, { id: 'erro', nome: 'Previsor', tipo: 'numero', casas: 1, grupo: 'Erro médio, %', ver: (l) => h('strong', {}, num(l.erro, 1)) }, { id: 'repetir', nome: 'Repetir', tipo: 'numero', casas: 1, grupo: 'Erro médio, %' },
    { id: 'tipico', nome: 'Previsor', tipo: 'numero', casas: 1, grupo: 'Erro típico, %' }, { id: 'repetir_tipico', nome: 'Repetir', tipo: 'numero', casas: 1, grupo: 'Erro típico, %' }, { id: 'ganhou', nome: 'PMOs em que foi melhor', tipo: 'texto', grupo: ' ', ver: (l) => (['brl', ''].includes(l.grupo) ? '–' : vezes(l.ganhou, l.meses)) }],
});

// ---------------------------------------------------------------- os índices

function caminhos(r) {
  const meses = [...new Set(r.indices.flatMap((i) => [...i.implicito, ...i.previsto].map(([m]) => m)))].sort(), x = meses.map((m) => ms(`${m}-01`));
  const series = [{ nome: 'Índice da CCEE, tirado dos CVUs', cor: 'var(--tinta)', largura: 2.5 }, { nome: 'Preço aberto, no mesmo nível', cor: 'var(--c2)' }, { nome: 'Previsão', cor: 'var(--destaque)', traco: true, largura: 2.5 }];
  return pequenos({ titulo: 'Os seis índices', sub: `Média de cada mês, com ${mes(x[0])} igual a 100. A CCEE usa cotações pagas; o caminho delas sai do custo publicado de cada usina, dividido pelo dólar.`, fonte: FONTE, ref: CONJ, series, mesmaEscala: false,
    itens: r.indices.map((q) => { const a = new Map(q.implicito), b = new Map(q.aberto_em_base), c = new Map([q.implicito.at(-1), ...q.previsto]); return { titulo: q.nome, sub: q.aberto, x, formatoX: mes, unidade: 'base 100', casas: 0, series: [a, b, c].map((t, k) => ({ ...series[k], v: meses.map((m) => t.get(m) ?? null) })) }; }) });
}

const tabelaDosIndices = (r) => {
  const erro = new Map(r.teste.indices.map((e) => [e.chave, e])), fechado = (q) => q.preco.filter(([m]) => m < r.hoje.slice(0, 7)), fim = (q) => fechado(q).at(-1), antes = (q) => fechado(q).at(-2);
  return tabela({ linhas: r.indices, semOrdem: true, nome: 'Índices do CVU', ref: CONJ, nota: `Erro: do preço aberto contra o índice da CCEE, ao fechar o mês, em ${r.teste.indices[0]?.meses ?? 0} meses. Repetir: o erro de supor que o índice não andou. Fonte: ${FONTE}.`,
    colunas: [{ id: 'nome', nome: 'Índice da CCEE', tipo: 'texto' }, { id: 'usinas', nome: 'Usinas', tipo: 'numero' }, { id: 'aberto', nome: 'Preço aberto no lugar dele', tipo: 'texto' }, { id: 'ate', nome: 'Até', tipo: 'texto', grupo: 'Preço aberto', valor: (q) => q.ate, ver: (q) => ate(q.ate) }, { id: 'mes', nome: 'Último mês', tipo: 'texto', grupo: 'Preço aberto', valor: (q) => curto(fim(q)[0]) }, { id: 'preco', nome: 'Média', tipo: 'numero', grupo: 'Preço aberto', valor: (q) => fim(q)[1], ver: (q) => `${num(fim(q)[1], fim(q)[1] < 100 ? 2 : 0)} ${q.unidade}` },
      { id: 'anda', nome: 'No mês, %', tipo: 'numero', casas: 1, sinal: true, grupo: 'Preço aberto', valor: (q) => muda(fim(q)[1], antes(q)?.[1]) }, { id: 'erro', nome: 'Preço aberto', tipo: 'numero', casas: 1, grupo: 'Erro médio, %', valor: (q) => erro.get(q.chave)?.erro }, { id: 'repetir', nome: 'Repetir', tipo: 'numero', casas: 1, grupo: 'Erro médio, %', valor: (q) => erro.get(q.chave)?.repetir }] });
};

// ---------------------------------------------------------------- a página

export default async function cvuPrevisto(params) {
  const r = await (estatico ? opcional : dados)('cvu-previsto');
  const topo = cabeca('CVU previsto', 'O próximo ajuste do CVU conjuntural e do estrutural da CCEE, usina a usina, e a prova contra os arquivos que ela já publicou. É estimativa da central, não o valor oficial.', REF);
  if (!r) return [topo, aviso('neutro', 'A previsão volta quando a central tiver os arquivos de CVU da CCEE e os preços de combustível.'), veja(['termicas', 'Térmicas'], ['preco', 'PLD e CMO'])];
  for (const u of r.usinas) u.repete = !!u.termino && r.usinas.some((q) => q !== u && q.usina === u.usina); // a mesma usina com dois contratos
  const grupos = r.por_indice.map((g) => g.grupo), semIndice = (g) => g || 'nenhum', troca = r.troca.findIndex(Boolean);
  let tipo = params.tipo === 'estrutural' ? 'estrutural' : 'conjuntural', comImposto = r.imposto.falta && params.imposto === 'com', g = grupos.map(semIndice).includes(params.indice) ? (params.indice === 'nenhum' ? '' : params.indice) : 'todos', m = Math.max(0, r.meses.indexOf(params.pmo));
  const maior = [...r.usinas].filter((u) => u.previsto[0] != null).sort((a, b) => Math.abs(muda(b.previsto[0], b.publicado)) - Math.abs(muda(a.previsto[0], a.publicado)))[0];
  let escolhida = r.usinas.find((u) => u.chave === params.usina) ?? r.usinas.find((u) => u.cod === 47) ?? maior;
  const guardar = () => gravar({ tipo: tipo === 'estrutural' ? tipo : null, imposto: comImposto ? 'com' : null, indice: g === 'todos' ? null : semIndice(g), pmo: m ? r.meses[m] : null, usina: escolhida.chave === '47|POTE2026-15' ? null : escolhida.chave });
  const alvos = Object.fromEntries(['filtros', 'muda', 'tabela', 'usina'].map((k) => [k, h('div')])), escolha = h('div'), sobre = h('p', { class: 'fino', style: { 'margin-top': '14px' } });
  alvos.muda.className = alvos.usina.className = 'grade';
  const estrutural = () => tipo === 'estrutural';
  const aMudanca = () => trocar(alvos.muda, async () => (estrutural() ? porAno(r, m) : [partes(r, comImposto), porMes(r, comImposto)]));
  const oArquivo = () => { sobre.textContent = sobreOArquivo(r, comImposto); };
  const aTabela = () => trocar(alvos.tabela, async () => (estrutural() ? tabelaEstrutural(r, g, m, escolhida.chave, escolher) : tabelaConjuntural(r, g, comImposto, escolhida.chave, escolher)));
  const aUsina = () => trocar(alvos.usina, async () => [daUsina(r, escolhida, comImposto), anosDaUsina(r, escolhida)]);
  const oSeletor = () => escolha.replaceChildren(seletor({ rotulo: 'Usina', valor: escolhida.chave, opcoes: grupos.map((q) => ({ grupo: r.grupos[q], itens: r.usinas.filter((u) => u.grupo === q).map((u) => [u.chave, nomeDe(u)]).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')) })), aoMudar: (v) => escolher(r.usinas.find((u) => u.chave === v), true) }));
  function escolher(u, daLista) { escolhida = u; guardar(); aUsina(); if (daLista) aTabela(); else oSeletor(); }
  const osFiltros = () => alvos.filtros.replaceChildren(h('div', { class: 'filtros', style: { 'margin-top': '0' } }, segmentos({ rotulo: 'CVU', valor: tipo, opcoes: [['conjuntural', 'Conjuntural'], ['estrutural', 'Estrutural']], aoMudar: (v) => { tipo = v; guardar(); osFiltros(); aMudanca(); aTabela(); } }),
    estrutural() ? segmentos({ rotulo: 'PMO', valor: m, opcoes: r.meses.map((p, k) => [k, curto(p)]), aoMudar: (v) => { m = v; guardar(); aMudanca(); aTabela(); } })
      : r.imposto.falta && segmentos({ rotulo: 'PIS e Cofins', valor: comImposto, opcoes: [[false, 'Fora da conta'], [true, 'Na conta']], aoMudar: (v) => { comImposto = v; guardar(); aMudanca(); aTabela(); aUsina(); oArquivo(); } })));
  osFiltros(); oSeletor(); oArquivo();
  await Promise.all([aMudanca(), aTabela(), aUsina()]);
  const t = r.teste, a0 = t.por_adiante[0], [entre, troca_] = ['entre', 'troca'].map((q) => t.so_estrutural.find((l) => l.quando === q));
  return [
    topo, r.parados.length ? aviso('atencao', `Sem preço novo há mais de duas semanas: ${r.parados.map((q) => `${q.aberto}, até ${ate(q.ate)}`).join('; ')}. A previsão dessas usinas segue o último preço.`) : null, fatos(r.fatos), alvos.filtros, alvos.muda,
    secao('Usina a usina', 'Clique numa usina para ver o caminho dela logo abaixo.', h('div', { class: 'filtros' }, seletor({ rotulo: 'O que a usina segue', valor: g === 'todos' ? g : semIndice(g), opcoes: [['todos', 'Todas as usinas'], ...grupos.map((q) => [semIndice(q), r.grupos[q]])], aoMudar: (v) => { g = v === 'nenhum' ? '' : v; guardar(); aTabela(); } }), solta ? baixar(() => comImposto) : null), alvos.tabela, solta ? sobre : null),
    h('div', { class: 'filtros' }, escolha), alvos.usina,
    secao('O previsor é eficiente?', `${r.veredito} O teste refaz ${t.meses} PMOs, de ${dePmo(t.de)} a ${dePmo(t.ate)}, cada previsão só com o que se sabia na data dela, e compara com o arquivo que a CCEE publicou depois.`,
      h('div', { class: 'grade' }, provaPorMes(r), provaPorAntecedencia(r), provaDasTrocas(r)), h('div', { style: { 'margin-top': '36px' } }, comTitulo('Por índice', provaPorIndice(r)))),
    secao('Os índices que a CCEE usa', 'As cotações dos seis são pagas e não podem ser republicadas. A central põe no lugar de cada uma o preço público que anda com ela, e mede a diferença.', h('div', { class: 'pilha' }, caminhos(r), tabelaDosIndices(r))),
    secao('Como a conta é feita', null, notas([
      ['A regra está no ', fora('https://www.ccee.org.br/mercado/regras-de-mercado', 'módulo 16 das Regras de Comercialização'), ', da CCEE: o CVU soma o combustível, que é um fator da usina vezes a cotação em dólar vezes a PTAX média, e os demais custos, que seguem o IPCA uma vez por ano.'],
      'O conjuntural do PMO de um mês usa a cotação e o dólar médios de dois meses antes. O CVU revisado usa os do mês anterior: por isso ele já mostra o conjuntural do mês seguinte.',
      'O custo publicado dividido pelo dólar revela o índice de cada usina. A central procura a fórmula mais simples que repete os valores já publicados; na maioria das usinas ela erra menos de 0,1%. As que não repetem nenhum índice ficam paradas no último valor.',
      'O Henry Hub da CCEE é o ajuste do contrato que vence, não a média do mês. Nos meses à frente, a conta segue a projeção mensal da EIA. Os outros índices e o dólar ficam no último preço: nos testes, nenhuma projeção aberta foi melhor que isso.',
      `O estrutural tem um valor por ano. A CCEE troca a curva futura nos PMOs de janeiro, maio e setembro${troca >= 0 ? `: a próxima é em ${dePmo(r.meses[troca])}` : ''}. No óleo e no diesel, os anos seguintes usam a projeção anual da EIA, que a conta mantém até sair outra.`,
      r.so_estrutural && entre && troca_ ? `${r.so_estrutural} usinas só estão no estrutural, quase todas do leilão de capacidade, com contrato que ainda vai começar. A fórmula delas sai do próprio estrutural, e elas aparecem só no arquivo para baixar. No teste, o erro foi de ${num(entre.erro, 1)}% entre as trocas da curva e de ${num(troca_.erro, 1)}% nas trocas; repetir errou ${num(entre.repetir, 1)}% e ${num(troca_.repetir, 1)}%.` : null,
      ['Desde 1º/01/2027 o CVU não leva PIS e Cofins, pela ', fora('https://www.lex.com.br/resolucao-normativa-aneel-no-1-182-de-1o-de-dezembro-de-2026/', 'Resolução Normativa ANEEL 1.182/2026'), '. A alíquota de cada usina saiu do estrutural de janeiro, que já veio sem eles. Algumas usinas da Petrobras não mudaram: nelas a conta tira zero.', r.imposto.suposto ? ' Que o conjuntural também perde o imposto no próximo PMO é suposição: o botão mostra os valores com ele.' : ''],
      'Mês fechado quer dizer com todos os preços dele já publicados, o que leva alguns dias depois da virada. Enquanto isso, a conta completa o mês com os últimos preços.',
      `No teste o imposto foi devolvido aos meses que vieram sem ele, para medir só a previsão da cotação e do dólar. Nos ${a0.meses} PMOs do teste, a faixa de ${t.segura}% mostra o erro que não foi passado em oito de cada dez casos.`,
      'O teste usa a fórmula e o nível aprendidos só com o passado de cada mês, mas a escolha dos preços abertos foi feita olhando todo o período: espere um erro um pouco maior daqui para a frente.',
      'Usina com contrato novo, com reajuste em data própria ou do sistema isolado pode mudar por motivo que os índices não mostram.',
      'É uma estimativa para apoiar a análise da mesa. Não é recomendação de compra ou venda de energia.',
    ])),
    veja(['termicas', 'Térmicas'], ['preco', 'PLD e CMO'], ['pld-estimado', 'PLD estimado'], ['pmo', 'Projeção do PMO']),
  ];
}
