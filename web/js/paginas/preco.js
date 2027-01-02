// PLD e CMO: o preço por dia e por hora, o custo semi-horário do DESSEM e o semanal do DECOMP, contra o piso e o teto.
import { h, dados, num, SUBS, CURTOS, cabeca, tabela } from '../nucleo.js';
import { porSubsistema, avisoPLD, veja } from '../partes.js';

export default async function preco() {
  const [lista, limites, semPLD, r] = await Promise.all([dados('series'), dados('limites'), avisoPLD(), dados('resumo')]);
  const doPLD = lista.find((x) => x.id === 'pld.diario'), ano = +(doPLD || lista.find((x) => x.id === 'cmo.diario')).fim.slice(0, 4), lim = limites.find((l) => l.ano === ano), piso = lim ? [{ nome: 'Piso', valor: lim.minimo, casas: 2 }] : [];
  const paineis = await Promise.all([
    doPLD && porSubsistema({ id: 'pld.diario', campo: 'medio', medida: 'PLD médio', periodo: '90d', titulo: 'PLD médio diário, últimos 90 dias', sub: 'R$/MWh, mesma escala nos quatro submercados', fonte: 'CCEE, PLD horário', refs: piso }),
    doPLD && porSubsistema({ id: 'pld.horario', campo: 'pld', medida: 'PLD', periodo: '14d', titulo: 'PLD hora a hora, últimos 14 dias', sub: 'R$/MWh, mesma escala nos quatro submercados', fonte: 'CCEE, PLD horário', refs: piso }),
    porSubsistema({ id: 'cmo.semihorario', campo: 'cmo', medida: 'CMO', periodo: '14d', titulo: 'CMO a cada meia hora, últimos 14 dias', sub: 'R$/MWh, modelo DESSEM, mesma escala nos quatro subsistemas', fonte: 'ONS, CMO semi-horário' }),
    porSubsistema({ id: 'cmo.semanal', campo: 'medio', medida: 'CMO médio', corte: 104, semanal: true, titulo: 'CMO semanal, últimas 104 semanas', sub: 'R$/MWh, modelo DECOMP, média da semana, mesma escala', fonte: 'ONS, CMO semanal', degrau: true })]);
  const linhas = r.linhas.filter((l) => SUBS.includes(l.dim)), n = (id, nome, grupo, valor) => ({ id, nome, grupo, tipo: 'numero', casas: 2, valor });
  const quadro = tabela({ nome: 'PLD e CMO por submercado', semOrdem: true, linhas, ref: [doPLD && 'pld.diario', 'cmo.diario', 'cmo.semanal'], nota: 'Em R$/MWh. Fonte: CCEE (PLD) e ONS (CMO). O CMO é saída de modelo e não tem piso nem teto; o PLD tem os dois.',
    colunas: [{ id: 'd', nome: 'Submercado', tipo: 'texto', valor: (l) => CURTOS[l.dim] }, ...(doPLD ? [n('pd', 'último dia', 'PLD', (l) => l.pld?.dia), n('pm', 'média do mês', 'PLD', (l) => l.pld?.mes), n('pa', 'mês anterior', 'PLD', (l) => l.pld?.mes_anterior), n('pn', 'mesmo período do ano anterior', 'PLD', (l) => l.pld?.mes_ano)] : []),
      n('cd', 'último dia', 'CMO, DESSEM', (l) => l.cmo?.dia), n('c7', 'média de 7 dias', 'CMO, DESSEM', (l) => l.cmo?.media7), n('cs', 'última semana', 'CMO, DECOMP', (l) => l.cmo?.semanal), n('ca', 'semana anterior', 'CMO, DECOMP', (l) => l.cmo?.anterior)] });
  return [
    cabeca('PLD e CMO', lim ? `Em ${ano}, o piso do PLD é R$ ${num(lim.minimo, 2)}/MWh; o teto estrutural, R$ ${num(lim.maximo_estrutural, 2)}; e o horário, R$ ${num(lim.maximo_horario, 2)}.` : 'Preço e custo marginal por submercado.', [doPLD && 'pld.horario', 'cmo.semihorario', 'cmo.semanal']),
    semPLD, quadro, h('div', { class: 'pilha', style: { 'margin-top': '36px' } }, paineis.filter(Boolean)), veja(['pld-estimado', 'O PLD de cada hora dos próximos dias'], ['forma', 'O preço hora a hora e o que cada fonte recebe'], ['pmo', 'O que a simulação do PMO espera'], ['cvu-previsto', 'O próximo ajuste do CVU das térmicas'], ['termicas', 'Ordem de mérito e motivo do despacho'], ['regulatorio?aba=bandeiras', 'Limites do PLD ano a ano']),
  ];
}
