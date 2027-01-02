// Térmicas: ordem de mérito, motivo do despacho e CVU por usina.
import { h, dados, serie, num, data, dia, ms, faltantes, NOMES, SUBS, titulo, segmentos, cabeca, tabela, trocar, gravar, secao } from '../nucleo.js';
import { grafico, pilha } from '../graficos.js';
import { veja } from '../partes.js';

const MOTIVOS = [['inflexibilidade', 'Inflexibilidade'], ['merito', 'Ordem de mérito'], ['eletrica', 'Razão elétrica'], ['unit', 'Unit commitment'], ['exportacao', 'Exportação'], ['energetica', 'Garantia energética']];

async function motivos(dim, nome) {
  const d = await serie('despacho.diario', dim, '60d'), c = d.campos;
  const usados = MOTIVOS.map(([k, n], i) => ({ nome: n, v: c[k], cor: `var(--c${i + 1})`, tipo: 'coluna' })).filter((q) => q.v.some((v) => v >= 0.5));
  const outros = d.datas.map((_, i) => ['reserva', 'gfom', 'perdas', 'gsub'].reduce((a, k) => a + (c[k][i] || 0), 0));
  if (outros.some((v) => v >= 0.5)) usados.push({ nome: 'Outros', v: outros, cor: 'var(--neutro)', tipo: 'coluna' });
  const falta = faltantes(d.datas).map(dia);
  const nota = falta.length ? `Sem dado no arquivo do ONS: ${falta.length > 6 ? `${falta.length} dias` : falta.join(', ')}. O espaço vazio não é geração zero.` : null;
  const g = grafico({ nota, titulo: `Geração térmica por motivo de despacho, ${nome}`, sub: `MWmed por dia, últimos 60 dias, até ${data(d.datas.at(-1))}`, unidade: 'MWmed', fonte: 'ONS, geração térmica por motivo de despacho', ref: 'despacho.diario', x: d.datas.map(ms), empilhar: true, series: usados,
    extra: (i) => [[num(c.total[i]), 'total']] });
  g.classList.add('largo');
  return g;
}

export default async function termicas(params) {
  const [m, limites] = await Promise.all([dados('merito'), dados('limites')]), ano = +m.semana.slice(0, 4), lim = limites.find((l) => l.ano === ano);
  let dim = NOMES[params.sub] ? params.sub : 'SIN';
  const alvo = h('div', { class: 'grade' }), itens = m.itens.map((i) => ({ ...i, nome: titulo(i.usina), sub: i.subsistema })), ref = ['cvu.semanal', 'despacho.diario'];
  const desenhar = () => trocar(alvo, async () => {
    const da = itens.filter((i) => dim === 'SIN' || i.subsistema === dim);
    const p = pilha({ titulo: `Ordem de mérito das térmicas, ${NOMES[dim]}`, sub: `CVU da semana até ${data(m.semana)}, em R$/MWh, e disponibilidade programada de ${data(m.dia)}. Só usinas com disponibilidade.`, itens: da, fonte: 'ONS, CVU e geração térmica', ref, refs: lim ? [{ nome: `Teto estrutural do PLD ${ano}:`, valor: lim.maximo_estrutural }] : [] });
    p.classList.add('largo');
    return [p, await motivos(dim, NOMES[dim])];
  });
  await desenhar();
  const tab = tabela({ linhas: itens, nome: `CVU das térmicas ${m.semana}`, altura: '460px', ref, ordem: { id: 'cvu', desc: false }, nota: 'Fonte: ONS. Usinas sem disponibilidade casada pelo código aparecem com traço.',
    colunas: [{ id: 'nome', nome: 'Usina', tipo: 'texto' }, { id: 'subsistema', nome: 'Subsistema', tipo: 'texto' }, { id: 'combustivel', nome: 'Combustível', tipo: 'texto' }, { id: 'cvu', nome: 'CVU, R$/MWh', tipo: 'numero', casas: 2 },
      { id: 'disponivel', nome: 'Disponível, MW', tipo: 'numero' }, { id: 'geracao', nome: 'Geração, MWmed', tipo: 'numero' }, { id: 'inflexivel', nome: 'Inflexível, MWmed', tipo: 'numero' }] });
  return [
    cabeca('Térmicas', 'Quem está na ordem de mérito, quanto custa e por que gerou.', ref),
    h('div', { class: 'filtros', style: { 'margin-top': '0' } }, segmentos({ rotulo: 'Subsistema', valor: dim, opcoes: ['SIN', ...SUBS].map((q) => [q, q === 'SE' ? 'SE/CO' : q]), aoMudar: (v) => { dim = v; gravar({ sub: v }); desenhar(); } })), alvo,
    secao('CVU por usina', `Semana até ${data(m.semana)}. Disponibilidade e geração de ${data(m.dia)}.`, tab),
    veja(['cvu-previsto', 'O próximo ajuste do CVU de cada usina'], ['programa', 'As térmicas no programa de hoje, uma a uma'], ['preco', 'PLD e CMO']),
  ];
}
