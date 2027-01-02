"""Previsão do CVU que a CCEE publica para o PMO: o conjuntural e o estrutural, usina a usina, e o teste contra o que ela já publicou.

A regra (Regras de Comercialização, módulo 16). O CVU soma o custo do combustível e os demais custos. O combustível é fator da usina x cotação em dólar x média da
PTAX de venda. Os demais custos seguem o IPCA, uma vez por ano. Medido nos arquivos dela, o conjuntural do PMO do mês M usa a cotação e o dólar médios de M-2. O
revisado do mês M usa os de M-1: é o mesmo valor do conjuntural do mês seguinte, e o ONS passa a usá-lo na segunda semana operativa do mês.

Seis cotações movem quase tudo: Henry Hub, JKM, Brent, diesel, óleo combustível e carvão importado. Elas são pagas, e a CCEE não as publica. Mas o custo dividido
pelo dólar dá o caminho de cada uma, e as usinas de um índice só contam esse caminho sem erro (INDICES). Com ele a conta acha a fórmula de cada usina (formula) e
mede o quanto o preço aberto que a substitui se afasta (fontes/combustiveis.py).

O estrutural vale do terceiro mês do NEWAVE em diante e tem um valor por ano. Gás e carvão usam a curva futura, que a CCEE só troca nos PMOs de janeiro, maio e
setembro: entre uma troca e outra, só o dólar anda. Óleo e diesel usam, no primeiro ano, a média de 12 meses da cotação, que anda todo mês, e nos outros a
projeção anual da EIA, que muda quando sai edição nova. Na troca da curva, cada ano responde só a uma parte do que o preço à vista andou (respostas).

Desde 1º/01/2027 o CVU não leva mais PIS/Pasep e Cofins (Resolução Normativa ANEEL 1.182/2026, art. 11). O estrutural de janeiro já saiu sem eles, e de lá vem a
alíquota de cada usina: 9,25%, 3,65%, zero ou uma mistura.

Muitas usinas do leilão de capacidade só estão no estrutural, porque o contrato ainda vai começar. A fórmula delas sai dele: cada ano da curva conta como um mês.

O teste refaz a previsão de cada mês passado com o que se sabia no fechamento do mês da cotação, e a compara com repetir o último CVU publicado.
"""
from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .deposito import brutos, con, guardado, ler_json, ler_parquet, salvar_json
from .fontes import combustiveis

# índice -> nome, preço aberto que o substitui, e as usinas que só dependem dele (código do modelo de preço)
INDICES = {
    "hh": ("Henry Hub", "hh", (211, 86, 137, 140, 201, 21, 36)),
    "jkm": ("JKM", "gnl", (12, 241, 97, 47, 63, 260, 334)),
    "brent": ("Brent", "brent", (236, 224)),
    "diesel": ("Diesel", "diesel", (235, 162, 151, 161)),
    "oleo": ("Óleo combustível", "oleo", (98, 170, 73, 70, 53, 55, 49)),
    "carvao": ("Carvão importado", "carvao", (176, 163, 167)),
}
# O que cada combustível pode seguir. Sem isso a conta acharia em uma usina a biomassa o índice que por acaso andou parecido com o reajuste dela.
SEGUE = (("GAS", ("hh", "jkm", "brent"), True), ("DIESEL", ("diesel",), False), ("OLEO", ("oleo",), False), ("CARVAO MINERAL IMPORTADO", ("carvao",), False))
PADRAO = {"GAS": "jkm", "DIESEL": "diesel", "OLEO": "oleo", "CARVAO MINERAL IMPORTADO": "carvao"}  # usina com um mês só de histórico
CURVA = ("hh", "jkm", "brent", "carvao")  # no estrutural, os que seguem a curva futura
TROCA = (1, 5, 9)                         # PMOs em que a CCEE troca a curva
RESPOSTA, PESO = (0.85, 0.45, 0.25, 0.15, 0.1), 0.05  # quanto a curva de cada ano anda com o preço à vista, antes de haver medida, e quanto esse palpite pesa contra ela
ADIANTE = 6                               # PMOs previstos
TIRA_IMPOSTO = pd.Period("2027-01", "M")  # a partir daqui o CVU sai sem PIS/Cofins, pela norma
CHEIA, FAIXAS = 0.0925, (0.0, 0.0365, 0.0925)
REAJUSTES = (11, 1)                       # PMO do reajuste anual: novembro para quase todas, janeiro para o carvão nacional
POUCOS = 8                                # com menos meses que isso, a fórmula olha também o estrutural
CONFIA = 1.5                              # %: fórmula que erra mais que isso não se usa, e a usina fica parada
ORIGENS = 24                              # fechamentos que o teste refaz
PARADO = 14                               # dias sem preço novo a partir dos quais a página avisa: o recesso de fim de ano leva uns dez
SEGURA = 80                               # % dos casos do teste que cabem na faixa mostrada
GRUPOS = {k: v[0] for k, v in INDICES.items()} | {"usd": "Só o dólar", "brl": "Só a inflação", "": "Sem índice identificado"}
# preço aberto -> nome e unidade do que a página mostra
ABERTOS = {"hh": ("Henry Hub à vista, EIA", "US$/MMBtu"), "gnl": ("GNL entregue na União Europeia, ACER", "US$/MMBtu"), "brent": ("Brent à vista, EIA", "US$/barril"), "diesel": ("Diesel no Golfo do México, EIA", "US$/galão"),
           "oleo": ("Óleo combustível na União Europeia, Comissão Europeia", "US$/t"), "carvao": ("Carvão da Austrália, Banco Mundial", "US$/t")}
ARQUIVO, PARA_BAIXAR = config.TABELAS / "cvu_previsto.json", config.TABELAS / "cvu_arquivos.json"
_M = lambda t: pd.Period(t, "M")


# ---------------------------------------------------------------- o que a CCEE publicou

def _limpo(t) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().upper().split())


def _coluna(t) -> str:
    """O cabeçalho muda de um ano para o outro: PREÇO, PRECO e até PREÃ‡O."""
    return "CODIGO_MODELO_PRECO" if (n := _limpo(t).replace(" ", "_")).startswith("CODIGO_MODELO") else n


def _chave(cod: pd.Series, produto: pd.Series) -> pd.Series:
    return cod.astype(int).astype(str) + "|" + produto.map(_limpo).replace({"NAN": "", "NONE": ""})


def publicado(pasta: str) -> pd.DataFrame:
    """Os arquivos da CCEE em uma tabela só: mes, chave, cod, usina, leilao, combustivel, cvu e, no conjuntural, custo; no estrutural, ano."""
    partes = []
    with con() as c:
        for a in brutos(pasta):
            t = c.execute(f"select * from {ler_parquet([a])}").df()
            t.columns = [_coluna(x) for x in t.columns]
            partes.append(t)
    if not partes:
        return pd.DataFrame(columns=["mes", "chave", "cod", "usina", "leilao", "combustivel", "inicio", "termino", "cvu", "custo", "ano"])
    t = pd.concat(partes, ignore_index=True)
    cod = pd.to_numeric(t["CODIGO_MODELO_PRECO"], errors="coerce")
    t = t[cod.notna()].copy()
    vazio = {"NAN": "", "NONE": ""}
    s = pd.DataFrame({
        "mes": pd.PeriodIndex(t["MES_REFERENCIA"].astype(str).str[:6], freq="M"), "cod": cod[t.index].astype(int), "usina": t["SIGLA_PARCELA"].astype(str).str.split("(").str[0].str.strip(),
        "leilao": t["LEILAO"].map(_limpo).replace(vazio), "combustivel": t["TIPO_COMBUSTIVEL"].map(_limpo), "chave": _chave(cod[t.index], t["PRODUTO"])})
    for nome, col in (("inicio", "INICIO_SUPRIMENTO"), ("termino", "TERMINO_SUPRIMENTO")):
        s[nome] = pd.to_datetime(t[col], format="%d/%m/%Y", errors="coerce").dt.to_period("M")
    for nome, col in (("cvu", "CVU_ESTRUTURAL" if "CVU_ESTRUTURAL" in t else "CVU_CONJUNTURAL"), ("custo", "CUSTO_COMBUSTIVEL"), ("ano", "ANO_HORIZONTE")):
        if col in t:
            s[nome] = pd.to_numeric(t[col], errors="coerce")
    return s.dropna(subset=["cvu"]).reset_index(drop=True)


def vigentes(t: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por usina e mês. Quando o arquivo traz duas, a que já vale e a do contrato que ainda vai começar, fica a que já vale."""
    if not len(t):
        return t
    t = t.assign(_depois=(t["inicio"] > t["mes"]).fillna(False)).sort_values(["mes", "chave", "_depois"], kind="stable")
    return t.drop_duplicates(["mes", "chave"] + (["ano"] if "ano" in t else [])).drop(columns="_depois").reset_index(drop=True)


# ---------------------------------------------------------------- índices e câmbio, só com o que se sabia no dia

@dataclass
class Mundo:
    """As séries abertas, para se cortar em qualquer data."""

    diario: dict[str, pd.Series]              # hh, brent, diesel (US$), gnl (US$/MMBtu), oleo (US$/t) e dolar
    mensal: dict[str, pd.Series]              # carvao, ipca e cpi, por mês
    edicoes: dict[pd.Period, pd.Series]       # edição da EIA -> Henry Hub por mês


def mundo() -> Mundo:
    d = {k: combustiveis.ler(k) for k in ("hh", "brent", "diesel", "gnl", "oleo", "dolar", "euro")}
    cruzado = (d.pop("euro") / d["dolar"]).dropna()
    if len(d["oleo"]):  # uma cotação por semana: vale para os dias úteis dela
        d["oleo"] = d["oleo"].reindex(pd.bdate_range(d["oleo"].index[0], d["oleo"].index[-1] + pd.Timedelta(days=4))).ffill()
    for k, divide in (("gnl", 3.41214), ("oleo", 1)):  # de euro para dólar; no gás, de MWh para milhão de BTU
        if len(d[k]):
            d[k] = (d[k] * cruzado.reindex(d[k].index.union(cruzado.index)).ffill().reindex(d[k].index) / divide).dropna()
    m = {k: (s := combustiveis.ler(k)).set_axis(s.index.to_period("M")) for k in ("carvao", "ipca", "cpi")}
    return Mundo(d, m, {p: t["hh"] for p, t in combustiveis.edicoes().items()})


def media(s: pd.Series, p: pd.Period, dia: date, ultimos: int = 5) -> float:
    """Média do mês, como se vê na manhã do `dia`, sem o preço dele. Os dias úteis que faltam até o fim do mês valem a média dos últimos pregões: é o mês em aberto, e o que acabou mas ainda não saiu inteiro. Mês à frente é só ela."""
    s = s[s.index < pd.Timestamp(dia)]
    if not len(s):
        return np.nan
    nivel, tem = float(s.iloc[-ultimos:].mean()), s[s.index.to_period("M") == p]
    if p < _M(dia) - 1:
        return float(tem.mean()) if len(tem) else np.nan
    desde = tem.index[-1] + pd.Timedelta(days=1) if len(tem) else p.start_time
    falta = int(np.busday_count(desde.date(), (p + 1).start_time.date()))
    return (float(tem.sum()) + falta * nivel) / (len(tem) + falta) if len(tem) + falta else nivel


def vistas(w: Mundo, dia: date) -> dict[pd.Period, pd.Series]:
    """As edições da EIA já publicadas no `dia`, da mais nova para a mais velha."""
    return {p: w.edicoes[p] for p in sorted(w.edicoes, reverse=True) if p < _M(dia) or (p == _M(dia) and dia.day >= 14)}


def _antepenultimo(s: pd.Series, p: pd.Period) -> float:
    """O Henry Hub da regra é o do dia em que o contrato seguinte vence, o antepenúltimo dia útil do mês."""
    tem = s[s.index.to_period("M") == p]
    return float(tem.iloc[-3]) if len(tem) >= 15 else np.nan


def _nivel(razao: pd.Series, n: int) -> float:
    r = np.log(razao.astype(float).replace([np.inf, -np.inf], np.nan).dropna().iloc[-n:])
    return float(np.exp(r.median())) if len(r) else np.nan


def prever_indice(k: str, conhecido: pd.Series, w: Mundo, dia: date, meses: list[pd.Period]) -> pd.Series:
    """O índice da CCEE nos `meses`. O que ela já publicou vale como está; o resto sai do preço aberto, no nível dos últimos meses publicados."""
    aberto, aberto_ate = w.diario.get(INDICES[k][1]), _M(dia) - 1
    ultimo, saida = conhecido.index[-1], {}
    if k == "carvao":
        x = w.mensal["carvao"][: aberto_ate if dia.day >= 5 else aberto_ate - 1]  # o do mês sai nos primeiros dias úteis do seguinte
        c = _nivel(conhecido / x, 6)
        for q in meses:
            fonte = x.get(q, x.iloc[-1] if len(x) and x.index[-1] > ultimo else np.nan)
            saida[q] = conhecido.get(q, c * fonte if np.isfinite(c * fonte) else conhecido.iloc[-1])
        return pd.Series(saida)
    if k == "hh":
        visto = aberto[aberto.index < pd.Timestamp(dia)]
        por_mes = {q: _antepenultimo(visto, q) for q in pd.period_range(conhecido.index[0], aberto_ate, freq="M")}
        c = _nivel(conhecido / pd.Series(por_mes), 6)
        edicao = next(iter(vistas(w, dia).values()), None)
        seguinte = pd.Series({q: float(visto[visto.index.to_period("M") == q + 1].mean()) for q in conhecido.index if q + 1 <= aberto_ate})
        c2 = _nivel(conhecido.reindex(seguinte.index) / seguinte, 12)
        for q in meses:
            v = c * por_mes[q] if q in por_mes else c2 * float(edicao.get(q + 1, np.nan)) if edicao is not None else np.nan
            saida[q] = conhecido.get(q, v if np.isfinite(v) else conhecido.iloc[-1])
        return pd.Series(saida)
    x = pd.Series({q: media(aberto, q, dia) for q in pd.period_range(conhecido.index[0], max(max(meses), aberto_ate), freq="M")})
    c = _nivel(conhecido / x, 6)
    for q in meses:
        v = c * x[q]
        saida[q] = conhecido.get(q, v if np.isfinite(v) else conhecido.iloc[-1])
    return pd.Series(saida)


# ---------------------------------------------------------------- o índice implícito e a fórmula de cada usina

def implicitos(custo: pd.DataFrame, dolar: pd.Series) -> pd.DataFrame:
    """[mês da cotação, índice], com 100 no primeiro mês. custo: [mês da cotação, usina], em R$/MWh. Cada passo é a mediana das usinas de um índice só."""
    usd, cods = custo.div(dolar.reindex(custo.index), axis=0), pd.Index([int(k.split("|")[0]) for k in custo.columns])
    saida = {}
    for k, (_, _, sementes) in INDICES.items():
        passo = np.log(usd.loc[:, cods.isin(sementes)].where(lambda t: t > 0)).diff().median(axis=1)
        passo.iloc[:1] = 0.0
        saida[k] = 100 * np.exp(passo.cumsum(skipna=False))
    return pd.DataFrame(saida)


@dataclass
class Formula:
    """custo = dólar x (soma dos pesos x índices + usd x inflação americana) + brl x IPCA. A inflação anda em degraus, no PMO do reajuste."""

    pesos: dict[str, float] = field(default_factory=dict)
    usd: float = 0.0
    brl: float = 0.0
    erro: float = np.nan                      # %, no que já foi publicado
    mes: int = REAJUSTES[0]                   # PMO em que o IPCA entra

    @property
    def confia(self) -> bool:
        return self.erro <= CONFIA

    @property
    def principal(self) -> str:
        """O índice que mais pesa, ou usd, brl, ou nada."""
        if not self.confia:
            return ""
        return max(self.pesos, key=self.pesos.get) if self.pesos else "usd" if self.usd else "brl"

    def custo(self, indices: pd.Series | dict, dolar: float, degrau: pd.Series) -> float:
        return dolar * (sum(p * indices[k] for k, p in self.pesos.items()) + self.usd * degrau["usd"]) + self.brl * degrau[self.mes]


def degraus(w: Mundo, dia: date, meses: pd.PeriodIndex) -> pd.DataFrame:
    """[PMO, mês do reajuste ou usd]: quanto a inflação já subiu, em degraus. Entra o IPCA de 12 meses até outubro e o CPI-U até setembro; o que ainda não saiu vale o último de 12 meses."""
    def doze(p: pd.Period, s: pd.Series, preco: bool) -> float:
        s = s[: _M(dia) - (1 if dia.day >= 15 else 2)]
        if not len(s):
            return 1.0
        p = min(p, s.index[-1])
        if preco:
            a, b = s.get(p), s.get(p - 12)
            return float(a / b) if a and b else 1.0
        u = s[p - 11: p]
        return float(np.prod(1 + u / 100)) if len(u) == 12 else 1.0

    t = pd.DataFrame(1.0, index=meses, columns=[*REAJUSTES, "usd"])
    for p in meses[1:]:
        ano = p.year if p.month == 11 else p.year - 1
        if p.month in REAJUSTES:
            t.loc[p:, p.month] *= doze(_M(f"{ano}-10"), w.mensal["ipca"], False)
        if p.month == 11:
            t.loc[p:, "usd"] *= doze(_M(f"{ano}-09"), w.mensal["cpi"], True)
    return t


def _segue(combustivel: str) -> tuple[tuple[str, ...], bool, str | None]:
    """Os índices que cabem ao combustível, se ele pode ter parcela fixa em dólar e o índice mais comum."""
    for nome, quais, usd in SEGUE:
        if combustivel.startswith(nome):
            return quais, usd, PADRAO[nome]
    return (), False, None


def _ajustar(y: np.ndarray, A: np.ndarray) -> tuple[np.ndarray, float]:
    """Mínimos quadrados com o erro em % do valor: o mês caro não manda sozinho."""
    w, *_ = np.linalg.lstsq(A / y[:, None], np.ones(len(y)), rcond=None)
    return w, 100 * float(np.sqrt(np.mean((A @ w / y - 1) ** 2)))


def formula(x: pd.DataFrame, combustivel: str = "GAS") -> Formula:
    """A conta mais simples que repete os custos publicados da usina. Cada termo a mais precisa pagar o próprio preço. x: uma linha por custo, com ele em y, os índices, o dólar e os degraus."""
    quais, usd, padrao = _segue(combustivel)
    x = x[x["y"] > 0].dropna()
    x = x[x["y"] > 0.2 * x["y"].median()]  # o primeiro mês de uma usina nova pode trazer um valor de enfeite
    if not len(x):
        return Formula()
    f, v = x["dolar"].to_numpy(float), x["y"].to_numpy(float)
    if len(x) == 1:
        return Formula({padrao: float(v[0] / (f[0] * x[padrao].iloc[0]))}, erro=CONFIA) if padrao else Formula()
    if len(x) < 4 and padrao:  # com dois ou três meses, mais de um índice serve por acaso: fica o do combustível, se ele já explica
        w, e = _ajustar(v, (x[padrao].to_numpy(float) * f)[:, None])
        if e <= CONFIA:
            return Formula({padrao: float(w[0])}, erro=e)
    melhor = (np.inf, Formula())
    for n in range(min(len(quais), 2) + 1):
        for escolha in combinations(quais, n):
            for extra in ((), ("usd",), ("brl",), ("usd", "brl")):
                p = n + len(extra)
                if not p or p > max(1, len(v) - 2) or ("usd" in extra and not usd):
                    continue
                for mes in REAJUSTES if extra == ("brl",) and not n else REAJUSTES[:1]:
                    fixos = {"usd": f * x["usd"].to_numpy(float), "brl": x[mes].to_numpy(float)}
                    w, e = _ajustar(v, np.column_stack([x[i].to_numpy(float) * f for i in escolha] + [fixos[q] for q in extra]))
                    if (w < 0).any():
                        continue
                    nota = (e + 0.02) * 1.6 ** (p - 1)
                    if nota < melhor[0]:
                        d = dict(zip(escolha + extra, w))
                        melhor = (nota, Formula({i: float(d[i]) for i in escolha}, float(d.get("usd", 0)), float(d.get("brl", 0)), e, mes))
    return melhor[1]


# ---------------------------------------------------------------- o imposto

def aliquotas(estrutural: pd.DataFrame, conjuntural: pd.DataFrame, formulas: dict[str, Formula], dolar: float, degrau: pd.Series) -> dict[str, float]:
    """chave -> a parte do CVU que era PIS/Cofins. Sai do primeiro PMO em que o estrutural veio sem ele e o conjuntural ainda com."""
    e, c = estrutural[estrutural["mes"] == TIRA_IMPOSTO], conjuntural[conjuntural["mes"] == TIRA_IMPOSTO].set_index("chave")
    if not len(e) or not len(c):
        return {}
    saida, seguem = {}, {}
    anos = e.pivot_table(index="chave", columns="ano", values="cvu", aggfunc="first")
    for chave, linha in anos.iterrows():
        if chave not in c.index:  # as do leilão de capacidade já vinham sem ele: o estrutural delas não caiu em janeiro
            saida[chave] = 0.0
            continue
        cheio, v, f = c.loc[chave], linha.dropna(), formulas.get(chave, Formula())
        if f.pesos and f.confia:
            seguem[chave] = (v, cheio["cvu"] - cheio["custo"], f)
        elif v.max() - v.min() < 0.02:  # sem índice, o estrutural é o próprio conjuntural
            saida[chave] = _encaixar(1 - float(v.iloc[0]) / cheio["cvu"])
    simples = {k: q for k, q in seguem.items() if len(q[2].pesos) == 1 and not q[2].usd and not q[2].brl and q[2].erro < 0.5}
    curva = {i: pd.DataFrame({k: (v / (1 - CHEIA) - o) / f.pesos[i] / dolar for k, (v, o, f) in simples.items() if i in f.pesos}).median(axis=1) for i in INDICES}
    for k, (v, o, f) in seguem.items():  # todas contam a mesma curva: a alíquota é a que as faz concordar
        conta = pd.Series({a: f.custo({i: curva[i].get(a, np.nan) for i in f.pesos}, dolar, degrau) + o for a in v.index})
        saida[k] = min(FAIXAS, key=lambda a: float(np.nan_to_num(np.median(np.abs(v / (1 - a) / conta - 1)), nan=9.0)))
    return saida


def _encaixar(a: float) -> float:
    perto = min(FAIXAS, key=lambda x: abs(x - a))
    return perto if abs(perto - a) < 0.001 else round(min(max(a, 0.0), CHEIA), 4)


def sem_imposto(t: pd.DataFrame, formulas: dict[str, Formula]) -> pd.Period | None:
    """O primeiro mês em que a tabela veio sem PIS/Cofins. As usinas que só seguem o IPCA mostram: o valor delas cai 9,25% de um mês para o outro."""
    fixas = [k for k, f in formulas.items() if f.principal == "brl"]
    v = t[t["chave"].isin(fixas)].pivot_table(index="mes", columns="chave", values="cvu", aggfunc="first").sort_index()
    for antes, m in zip(v.index[:-1], v.index[1:]):
        r = (v.loc[m] / v.loc[antes]).dropna()
        if m >= TIRA_IMPOSTO and len(r) >= 3 and 0.89 < r.median() < 0.93:
            return m
    return None


# ---------------------------------------------------------------- o que se sabe em uma data

@dataclass
class Base:
    """Tudo o que a previsão usa, cortado no que já estava publicado. Os valores têm o imposto de volta."""

    mes: pd.Period                            # último mês de cotação que a CCEE já mostrou
    indices: pd.DataFrame                     # implícitos, até ele
    dolar: pd.Series                          # PTAX média por mês, até ele
    formulas: dict[str, Formula]
    ultimo: pd.DataFrame                      # chave -> pmo, q, custo, outros, cvu, termino e quem é a usina
    depois: pd.DataFrame                      # o mesmo, para o contrato que ainda vai começar
    estrutural: pd.DataFrame                  # o último publicado, [chave, ano]
    pmo_estrutural: pd.Period | None
    curva: pd.DataFrame                       # [ano, índice]: a cotação de cada ano no estrutural
    respostas: dict[str, np.ndarray]          # índice -> quanto cada ano da curva responde ao preço à vista
    so_estrutural: dict[str, Formula]         # a conta do CVU inteiro de quem não está no conjuntural


def _bruto(t: pd.DataFrame, desde: pd.Period | None, aliquota: dict[str, float]) -> pd.DataFrame:
    """Devolve o imposto aos meses que já vieram sem ele, para a série inteira ficar na mesma medida."""
    if desde is None:
        return t
    t, fora = t.copy(), t["mes"] >= desde
    f = 1 - t.loc[fora, "chave"].map(aliquota).fillna(CHEIA)
    for col in ("cvu", "custo"):
        if col in t:
            t.loc[fora, col] = t.loc[fora, col] / f
    return t


def custos(conj: pd.DataFrame, rev: pd.DataFrame) -> pd.DataFrame:
    """[mês da cotação, usina]: o custo do combustível. O conjuntural de M e o revisado de M-1 têm a mesma cotação; vale o conjuntural. As tabelas já vêm só com o que vigora."""
    partes = [t.assign(q=t["mes"] - n).pivot_table(index="q", columns="chave", values="custo", aggfunc="first") for t, n in ((conj, 2), (rev, 1)) if len(t)]
    return partes[0].combine_first(partes[1]).sort_index() if len(partes) == 2 else partes[0].sort_index()


def _curva(estrutural: pd.DataFrame, mes: pd.Period, formulas: dict[str, Formula], outros: pd.Series, dolar: float) -> pd.DataFrame:
    """A cotação de cada ano embutida no estrutural do mês: a mediana das usinas de um índice só."""
    e = estrutural[estrutural["mes"] == mes].pivot_table(index="ano", columns="chave", values="cvu", aggfunc="first")
    saida = {}
    for k in INDICES:
        t = {c: (e[c] - outros[c]) / (dolar * f.pesos[k]) for c in e if c in outros.index and (f := formulas.get(c)) and list(f.pesos) == [k] and not f.usd and not f.brl}
        saida[k] = pd.DataFrame(t).median(axis=1) if t else pd.Series(np.nan, index=e.index)
    return pd.DataFrame(saida)


def respostas(curvas: dict[pd.Period, pd.DataFrame], indices: pd.DataFrame) -> dict[str, np.ndarray]:
    """índice -> quanto cada ano da curva (o do PMO, o seguinte...) anda quando o preço à vista anda 1%. Parte de RESPOSTA e vai para o que as trocas publicadas mostram."""
    saida = {}
    for k in CURVA:
        xy, xx = PESO * np.array(RESPOSTA), np.full(5, PESO)
        for m in sorted(curvas):
            if m.month not in TROCA or (antes := m - 4) not in curvas:
                continue
            x = np.log(indices[k].get(m - 2, np.nan) / indices[k].get(antes - 2, np.nan))
            for j in range(5):
                y = np.log(curvas[m][k].get(m.year + j, np.nan) / curvas[antes][k].get(m.year + j, np.nan))
                if np.isfinite(x * y):
                    xy[j] += x * y
                    xx[j] += x * x
        saida[k] = np.clip(xy / xx, 0, 1.3)
    return saida


@dataclass
class Dados:
    conj: pd.DataFrame
    rev: pd.DataFrame
    estr: pd.DataFrame
    w: Mundo
    aliquota: dict[str, float] = field(default_factory=dict)
    sem: dict[str, pd.Period | None] = field(default_factory=dict)   # tabela -> mês em que o imposto saiu dela

    @property
    def completo(self) -> bool:
        return len(self.conj) > 0 and all(len(s) > 0 for s in self.w.diario.values())


def abrir(hoje: date | None = None) -> Dados:
    d = Dados(publicado("cvu_conjuntural"), publicado("cvu_revisado"), publicado("cvu_estrutural"), mundo())
    return preparar(d, hoje or date.today()) if d.completo else d


def formular(c: pd.DataFrame, conj: pd.DataFrame, estr: pd.DataFrame, w: Mundo, dia: date) -> tuple[pd.DataFrame, pd.Series, dict[str, Formula], dict[pd.Period, pd.DataFrame]]:
    """Os índices implícitos, o dólar por mês, a fórmula de cada usina e a curva de cada PMO, tirados dos custos em `c` e do estrutural."""
    dolar = _mensal(w.diario["dolar"])[: c.index[-1]]
    I, passo = implicitos(c, dolar).dropna(how="all"), degraus(w, dia, pd.period_range(c.index[0] + 2, c.index[-1] + 2, freq="M"))
    X = pd.concat([I, dolar.rename("dolar").reindex(I.index), passo.set_axis(passo.index - 2).reindex(I.index)], axis=1)
    combustivel, ate = conj.drop_duplicates("chave", keep="last").set_index("chave")["combustivel"], conj["mes"].max() - 2  # o revisado de outubro ainda não tem o reajuste de novembro: a fórmula não olha para ele
    custo = {k: _seguido(c[k][:ate].dropna()) for k in c}
    formulas = {k: formula(X.assign(y=y), combustivel.get(k, "GAS")) for k, y in custo.items()}
    for k in conj[conj["mes"] == conj["mes"].max()].query("custo == 0")["chave"]:
        formulas[k] = Formula(brl=1.0, erro=0.0)
    curvas, outros = {}, conj.assign(outros=conj["cvu"] - conj["custo"]).pivot_table(index="mes", columns="chave", values="outros", aggfunc="first")
    for m in estr["mes"].unique():
        if m in outros.index and m - 2 in dolar.index:
            curvas[m] = _curva(estr, m, formulas, outros.loc[m].dropna(), dolar[m - 2])
    # Contrato com poucos meses: cada ano do estrutural conta como mais um custo, e separa os índices que no curto prazo andaram juntos.
    novas = {k for k, y in custo.items() if 1 < len(y) < POUCOS and (f := formulas[k]).pesos and f.erro > 0.05}
    for k in novas:
        partes = [X.assign(y=custo[k])]
        for m in [m for m in sorted(curvas) if m - 2 in custo[k].index][-3:]:
            v = estr[(estr["mes"] == m) & (estr["chave"] == k)].set_index("ano")["cvu"]
            partes.append(curvas[m].assign(dolar=dolar[m - 2], y=v - outros.loc[m, k]).join(pd.DataFrame([passo.loc[m]] * len(curvas[m]), index=curvas[m].index)))
        g = formula(pd.concat(partes, ignore_index=True), combustivel.get(k, "GAS"))
        if g.confia and g.pesos:
            formulas[k] = g
    return I, dolar, formulas, curvas


def so_no_estrutural(estr: pd.DataFrame, curvas: dict[pd.Period, pd.DataFrame], dolar: pd.Series, passo: pd.DataFrame, fora: set[str]) -> dict[str, Formula]:
    """A fórmula de quem está no estrutural e não no conjuntural, quase sempre porque o contrato ainda vai começar. Cada ano da curva conta como um mês, com o CVU inteiro no lugar do custo: os demais custos ficam na parcela do IPCA."""
    meses, saida = sorted(curvas)[-3:], {}
    X = {m: curvas[m].assign(dolar=dolar[m - 2]).join(pd.DataFrame([passo.loc[m]] * len(curvas[m]), index=curvas[m].index)) for m in meses}
    for k, t in estr[estr["mes"].isin(meses) & ~estr["chave"].isin(fora)].groupby("chave"):
        partes = [X[m].assign(y=v.set_index("ano")["cvu"]) for m, v in t.groupby("mes")]
        if t["mes"].max() != meses[-1]:
            continue
        f = formula(pd.concat(partes, ignore_index=True), t["combustivel"].iloc[-1])
        if not f.erro <= 0.05 and len(partes) > 1:  # o contrato mudou no meio: vale o último PMO
            f = min(f, formula(partes[-1], t["combustivel"].iloc[-1]), key=lambda g: np.nan_to_num(g.erro, nan=np.inf))
        saida[k] = f if f.pesos or len(partes) > 1 else Formula()  # com um PMO só e sem índice, não dá para saber se é o dólar ou o IPCA: fica parada
    return saida


def _seguido(y: pd.Series) -> pd.Series:
    """Só os meses desde a última falha: a usina que some da lista volta com outro contrato."""
    corte = [b for a, b in zip(y.index[:-1], y.index[1:]) if (b - a).n > 2]
    return y[corte[-1]:] if corte else y


def preparar(d: Dados, dia: date) -> Dados:
    """Acha o imposto de cada usina e o devolve aos meses que vieram sem ele."""
    antes = vigentes(d.conj[d.conj["mes"] <= TIRA_IMPOSTO])
    c = custos(antes, vigentes(d.rev[d.rev["mes"] < TIRA_IMPOSTO]))
    _, dolar, formulas, _ = formular(c, antes, vigentes(d.estr[d.estr["mes"] < TIRA_IMPOSTO]), d.w, dia)
    degrau = degraus(d.w, dia, pd.period_range(c.index[0] + 2, max(TIRA_IMPOSTO, c.index[-1] + 2), freq="M"))
    d.aliquota = aliquotas(vigentes(d.estr), antes, formulas, dolar.get(TIRA_IMPOSTO - 2, np.nan), degrau.loc[TIRA_IMPOSTO])
    d.sem = {"conj": sem_imposto(vigentes(d.conj), formulas), "rev": sem_imposto(vigentes(d.rev), formulas), "estr": sem_imposto(vigentes(d.estr), formulas)}
    d.conj, d.rev, d.estr = (_bruto(t, d.sem[k], d.aliquota) for t, k in ((d.conj, "conj"), (d.rev, "rev"), (d.estr, "estr")))
    return d


def _mensal(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).mean()


def _quem(t: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"pmo": t["mes"], "q": t["q"], "custo": t["custo"], "outros": t["cvu"] - t["custo"], "cvu": t["cvu"], "inicio": t["inicio"], "termino": t["termino"], "cod": t["cod"], "usina": t["usina"],
                         "leilao": t["leilao"], "combustivel": t["combustivel"]})


def saber(d: Dados, conj_ate: pd.Period, rev_ate: pd.Period, dia: date) -> Base:
    """A base com o conjuntural e o estrutural publicados até o PMO `conj_ate` e o revisado até `rev_ate`."""
    conj_todo, rev_todo = d.conj[d.conj["mes"] <= conj_ate], d.rev[d.rev["mes"] <= rev_ate]
    conj, rev, estr = vigentes(conj_todo), vigentes(rev_todo), vigentes(d.estr[d.estr["mes"] <= conj_ate])
    c = custos(conj, rev)
    I, dolar, formulas, curvas = formular(c, conj, estr, d.w, dia)
    junto = pd.concat([conj.assign(q=conj["mes"] - 2), rev.assign(q=rev["mes"] - 1)])
    junto = junto.sort_values(["q", "mes"], kind="stable").drop_duplicates("chave", keep="last").set_index("chave")
    junto = junto[junto["q"] >= c.index[-1] - 1]  # usina que saiu da lista não se prevê
    for k in junto.index:  # produto novo de usina antiga: a fórmula é a do produto que ela já tinha
        if (f := formulas.get(k, Formula())).erro >= CONFIA or not f.confia:
            irmas = [g for o, g in formulas.items() if o != k and o.split("|")[0] == k.split("|")[0] and g.erro < CONFIA and g.pesos]
            formulas[k] = irmas[0] if irmas else f
    futuro = conj_todo[(conj_todo["mes"] == conj_ate) & (conj_todo["inicio"] > conj_todo["mes"])].drop_duplicates("chave").set_index("chave")
    pmo = max(curvas) if curvas else None
    tabela = estr[estr["mes"] == pmo].pivot_table(index="chave", columns="ano", values="cvu", aggfunc="first") if pmo is not None else pd.DataFrame()
    so = so_no_estrutural(estr, curvas, dolar, degraus(d.w, dia, pd.period_range(c.index[0] + 2, c.index[-1] + 2, freq="M")), set(junto.index))
    return Base(c.index[-1], I, dolar, formulas, _quem(junto), _quem(futuro.assign(q=futuro["mes"] - 2)), tabela, pmo, curvas.get(pmo, pd.DataFrame()), respostas(curvas, I), so)


# ---------------------------------------------------------------- a previsão

@dataclass
class Cenario:
    """Os índices, o dólar e a inflação, do passado publicado até o último mês previsto."""

    indices: pd.DataFrame
    dolar: pd.Series
    degrau: pd.DataFrame                      # por PMO
    edicoes: dict[pd.Period, pd.Series]       # as projeções da EIA já publicadas


def cenario(b: Base, w: Mundo, dia: date, ate: pd.Period) -> Cenario:
    """Meses de cotação até `ate`. O dólar do mês em aberto se completa com o último; o dos seguintes é ele."""
    meses = list(pd.period_range(b.mes + 1, ate, freq="M"))
    dolar = pd.concat([b.dolar, pd.Series({q: media(w.diario["dolar"], q, dia, 1) for q in meses}, dtype=float)])
    I = pd.concat([b.indices, pd.DataFrame({k: prever_indice(k, b.indices[k].dropna(), w, dia, meses) for k in INDICES})]) if meses else b.indices
    return Cenario(I.ffill(), dolar, degraus(w, dia, pd.period_range(b.indices.index[0], max(ate, b.mes) + 2, freq="M")), vistas(w, dia))


def _media_do_ano(c: Cenario, q: pd.Period, ano: int) -> float:
    """O Henry Hub médio do ano na projeção da EIA publicada até o mês `q`. Só com os doze meses."""
    e = next((e for p, e in c.edicoes.items() if p <= q), None)
    v = e[e.index.year == ano] if e is not None else ()
    return float(v.mean()) if len(v) == 12 else np.nan


def _do_contrato(b: Base, c: Cenario, k: str, l: pd.Series, pmo: pd.Period) -> tuple[float, float]:
    """(custo do combustível, demais custos) de um contrato no PMO, a partir do que `l` traz publicado."""
    f, custo, de = b.formulas.get(k, Formula()), l["custo"], l["pmo"]
    if f.confia and custo > 0:
        custo *= f.custo(c.indices.loc[pmo - 2], c.dolar[pmo - 2], c.degrau.loc[pmo]) / f.custo(b.indices.loc[l["q"]], b.dolar[l["q"]], c.degrau.loc[de])
    return custo, l["outros"] * (c.degrau[f.mes][pmo] / c.degrau[f.mes][de] if f.confia else 1.0)


def conjuntural(b: Base, c: Cenario, pmo: pd.Period) -> pd.DataFrame:
    """chave -> o que se prevê para o PMO, com imposto: o custo do combustível e os demais custos."""
    linhas = {}
    for k, l in b.ultimo.iterrows():
        if k in b.depois.index and pmo >= b.depois.loc[k, "inicio"]:
            l = b.depois.loc[k]
        if l["termino"] is pd.NaT or l["termino"] >= pmo:  # senão, o contrato acaba antes
            linhas[k] = _do_contrato(b, c, k, l, pmo)
    return pd.DataFrame.from_dict(linhas, orient="index", columns=["custo", "outros"])


def _cotacao(b: Base, c: Cenario, k: str, pmo: pd.Period, ano: int) -> float:
    """A cotação do índice para um ano do estrutural, no PMO pedido."""
    de, base = b.pmo_estrutural, b.curva[k]
    if k not in CURVA:
        if ano == pmo.year:
            return float(c.indices[k].loc[pmo - 13: pmo - 2].mean())
        return float(base.get(ano, base.iloc[-1]))
    v = float(base.get(ano, base.iloc[-1]))
    for troca in (p for p in pd.period_range(de + 1, pmo, freq="M") if p.month in TROCA) if pmo > de else ():
        antes = max(t for t in pd.period_range(troca - 4, troca - 1, freq="M") if t.month in TROCA)
        if k == "hh":  # o preço à vista do inverno não diz o do ano: a curva do gás americano anda com a projeção da EIA
            r = _media_do_ano(c, troca - 2, ano) / _media_do_ano(c, antes - 2, ano)
            v *= r if np.isfinite(r) else 1.0
        else:
            v *= (c.indices[k][troca - 2] / c.indices[k][antes - 2]) ** b.respostas[k][min(max(ano - troca.year, 0), 4)]
    return v


def estrutural(b: Base, c: Cenario, pmo: pd.Period) -> pd.DataFrame:
    """[chave, ano]: o estrutural previsto para o PMO, com imposto."""
    if b.pmo_estrutural is None:
        return pd.DataFrame()
    de, anos, linhas = b.pmo_estrutural, range(pmo.year, pmo.year + 5), {}
    cot = {k: {a: _cotacao(b, c, k, pmo, a) for a in anos} for k in INDICES}
    for k, linha in b.estrutural.iterrows():
        v, l = linha.dropna(), b.ultimo.loc[k] if k in b.ultimo.index else None
        if not len(v):
            continue
        f = (b.so_estrutural if l is None else b.formulas).get(k, Formula())
        sobe = c.degrau[f.mes][pmo] / c.degrau[f.mes][de] if f.confia else 1.0
        outros = float(l["outros"]) * c.degrau[f.mes][de] / c.degrau[f.mes][l["pmo"]] if l is not None else 0.0
        for a in anos:
            antes, r = float(v.get(a, v.iloc[-1])), 1.0
            if f.confia and (l is None or l["custo"] > 0):
                ref = a if a in b.curva.index else b.curva.index[-1]
                r = f.custo({i: cot[i][a] for i in INDICES}, c.dolar[pmo - 2], c.degrau.loc[pmo]) / f.custo({i: b.curva[i].get(ref, np.nan) for i in INDICES}, b.dolar[de - 2], c.degrau.loc[de])
                r = r if np.isfinite(r) else c.dolar[pmo - 2] / b.dolar[de - 2]
            linhas.setdefault(k, {})[a] = (antes - outros) * r + outros * sobe
    return pd.DataFrame.from_dict(linhas, orient="index")


# ---------------------------------------------------------------- o teste

def testar(d: Dados, origens: int | None = None) -> pd.DataFrame:
    """Uma linha por previsão: tipo, chave, grupo, pmo, adiante (0 = o mês da cotação acabou de fechar), ano, previsto, repetir e publicado, tudo com imposto."""
    conj, estr = vigentes(d.conj), vigentes(d.estr)
    linhas, fim, comeco = [], conj["mes"].max(), conj["mes"].min()
    certo = implicitos(c := custos(conj, vigentes(d.rev)), _mensal(d.w.diario["dolar"])[: c.index[-1]])
    real, real_e = conj.set_index(["mes", "chave"])["cvu"].to_dict(), estr.set_index(["mes", "chave", "ano"])["cvu"].to_dict()
    for t in pd.period_range(max(fim - 2 - (origens or ORIGENS) + 1, comeco + 2), fim - 2, freq="M"):  # t: mês de cotação que acaba de fechar; a CCEE já mostrou o anterior
        dia = (t + 1).start_time.date()
        b = saber(d, t + 1, t, dia)
        c = cenario(b, d.w, dia, t + ADIANTE - 1)
        for h in range(ADIANTE):
            pmo = t + 2 + h
            if pmo > fim:
                break
            for k in INDICES:  # o índice sozinho, contra o caminho que os arquivos mostram hoje
                if np.isfinite(certo[k].get(pmo - 2, np.nan)) and np.isfinite(b.indices[k].iloc[-1]):
                    linhas.append(("indice", k, k, pmo, h, 0, c.indices[k][pmo - 2] / b.indices[k].iloc[-1], 1.0, certo[k][pmo - 2] / certo[k][b.mes]))
            p = conjuntural(b, c, pmo)
            for k, v in (p["custo"] + p["outros"]).items():
                if (pmo, k) in real:
                    linhas.append(("conjuntural", k, b.formulas.get(k, Formula()).principal, pmo, h, 0, v, b.ultimo["cvu"][k], real[pmo, k]))
            for k, linha in estrutural(b, c, pmo).iterrows():
                so, antes = k not in b.ultimo.index, b.estrutural.loc[k].dropna()
                for a, v in linha.items():
                    if (pmo, k, a) in real_e:
                        linhas.append(("so_estrutural" if so else "estrutural", k, (b.so_estrutural if so else b.formulas).get(k, Formula()).principal, pmo, h, int(a) - pmo.year, v, float(antes.get(a, antes.iloc[-1])), real_e[pmo, k, a]))
    return pd.DataFrame(linhas, columns=["tipo", "chave", "grupo", "pmo", "adiante", "ano", "previsto", "repetir", "publicado"])


# ---------------------------------------------------------------- o que a página mostra

def _erros(t: pd.DataFrame, por: list[str]) -> pd.DataFrame:
    """Erro médio e típico (a mediana), em %, do previsor e de repetir o último valor."""
    g = t.groupby(por, observed=True)
    return pd.DataFrame({"erro": g["e"].mean(), "tipico": g["e"].median(), "repetir": g["r"].mean(), "repetir_tipico": g["r"].median(), "casos": g.size()})


def _ganhou(t: pd.DataFrame, por: str) -> pd.DataFrame:
    """Em quantos meses o erro médio do previsor foi menor que o de repetir."""
    m = t.groupby([por, "pmo"], observed=True)[["e", "r"]].mean()
    return (m["e"] < m["r"]).groupby(por, observed=True).agg(ganhou="sum", meses="count")


def _linhas(t: pd.DataFrame, chave: str) -> list[dict]:
    return [{chave: k if isinstance(k, str) else int(k), **{c: int(v) if c in ("casos", "ganhou", "meses") else round(float(v), 2) for c, v in r.items()}} for k, r in t.iterrows()]


def resumir_teste(t: pd.DataFrame) -> dict:
    """O teste em números: por antecedência, por índice, por mês e, no estrutural, nas trocas de curva e entre elas."""
    t = t.assign(e=100 * (t["previsto"] / t["publicado"] - 1).abs(), r=100 * (t["repetir"] / t["publicado"] - 1).abs())
    conj, estr, indice = (t[t["tipo"] == q] for q in ("conjuntural", "estrutural", "indice"))
    seguem, perto = conj[conj["grupo"].isin(INDICES)], conj[conj["adiante"] == 0]
    e0, so = estr[(estr["adiante"] == 0) & estr["grupo"].isin(INDICES)], t[(t["tipo"] == "so_estrutural") & (t["adiante"] == 0)]
    na_troca = e0["pmo"].dt.month.isin(TROCA)
    faixa = lambda q, por: q.groupby(por)["e"].quantile(SEGURA / 100)
    f, fe = faixa(conj, ["grupo", "adiante"]).unstack().reindex(columns=range(ADIANTE)).ffill(axis=1).cummax(axis=1), faixa(estr.assign(troca=estr["pmo"].dt.month.isin(TROCA)), ["grupo", "adiante", "ano"])
    return {
        "de": str(conj["pmo"].min()), "ate": str(conj["pmo"].max()), "meses": int(perto["pmo"].nunique()), "usinas": int(perto["chave"].nunique()), "segura": SEGURA,
        "por_adiante": _linhas(_erros(seguem, ["adiante"]).join(_ganhou(seguem, "adiante")), "adiante"),
        "por_grupo": _linhas(_erros(perto, ["grupo"]).join(_ganhou(perto, "grupo")).join(perto.groupby("grupo")["chave"].nunique().rename("casos_usinas")).reindex([g for g in GRUPOS if g in set(perto["grupo"])]), "grupo"),
        "por_mes": [{"pmo": str(p), "erro": round(float(r["erro"]), 2), "repetir": round(float(r["repetir"]), 2)} for p, r in _erros(seguem[seguem["adiante"] == 0], ["pmo"]).iterrows()],
        "indices": _linhas(_erros(indice[indice["adiante"] == 0], ["chave"]).join(_ganhou(indice[indice["adiante"] == 0], "chave")).reindex(list(INDICES)).dropna(), "chave"),
        "trocas": [{"pmo": str(p), "ano": int(a), "erro": round(float(r["erro"]), 2), "repetir": round(float(r["repetir"]), 2)} for (p, a), r in _erros(e0[na_troca], ["pmo", "ano"]).iterrows()],
        "troca_por_grupo": _linhas(_erros(e0[na_troca & (e0["ano"] == 0)], ["grupo"]).reindex([g for g in INDICES if g in set(e0["grupo"])]).dropna(), "grupo"),
        "entre_trocas": _linhas(_erros(e0[~na_troca].assign(tudo="todas"), ["tudo"]), "tudo"),
        "so_estrutural": _linhas(_erros(so.assign(quando=np.where(so["pmo"].dt.month.isin(TROCA), "troca", "entre")), ["quando"]), "quando"),
        "faixa": {g: [round(float(x), 2) for x in l] for g, l in zip(f.index, f.to_numpy())},
        "faixa_estrutural": {f"{g}|{int(a)}|{int(n)}": round(float(x), 2) for (g, a, n), x in fe.items()},
    }


def _r(v, casas: int = 2) -> float | None:
    return round(float(v), casas) if v is not None and np.isfinite(v) else None


def descrever(f: Formula, indices: pd.Series, dolar: float, degrau: pd.Series) -> list[dict]:
    """Os índices da fórmula e quanto cada um responde do custo do combustível, em %, do maior para o menor."""
    partes = {k: p * indices[k] * dolar for k, p in f.pesos.items()} | {"usd": f.usd * degrau["usd"] * dolar, "brl": f.brl * degrau[f.mes]}
    soma = sum(partes.values())
    return [{"indice": k, "parte": _r(100 * v / soma, 0)} for k, v in sorted(partes.items(), key=lambda q: -q[1]) if v > 0.03 * soma]


def _aberto(k: str, b: Base, w: Mundo) -> pd.Series:
    """O preço aberto por mês, no nível do índice da CCEE: o que a página desenha por cima dele."""
    s = w.mensal["carvao"] if k == "carvao" else w.diario[INDICES[k][1]]
    x = s if k == "carvao" else pd.Series({q: _antepenultimo(s, q) for q in s.index.to_period("M").unique()}).dropna() if k == "hh" else _mensal(s)
    x = x[x.index >= b.indices.index[0]]
    return x * _nivel(b.indices[k] / x, len(x))


def resumir_grupos(usinas: list[dict], meses: int) -> list[dict]:
    """A variação média das usinas de cada índice contra o último CVU publicado, mês a mês, e o que a compõe no próximo."""
    saida = []
    for g, nome in GRUPOS.items():
        u = [x for x in usinas if x["grupo"] == g and x["previsto"][0] is not None]
        if not u:
            continue
        var = lambda campo: [_r(np.mean(v), 1) if (v := [100 * (x[campo][m] / x["publicado"] - 1) for x in u if x[campo][m] is not None]) else None for m in range(meses)]
        e = [x for x in usinas if x["grupo"] == g and x["estrutural"]["previsto"][0]]
        anos = [[_r(np.mean([100 * (x["estrutural"]["previsto"][m][a] / x["estrutural"]["publicado"][a] - 1) for x in e]), 1) for a in range(5)] for m in range(meses)] if e else None
        saida.append({"grupo": g, "nome": nome, "usinas": len(u), "variacao": var("previsto"), "com_imposto": var("com_imposto"), "partes": [_r(np.mean([100 * x["partes"][k] / x["publicado"] for x in u]), 1) for k in range(3)], "estrutural": anos})
    return saida


_MES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
_n = lambda v, casas=0: f"{v:+.{casas}f}".replace("-", "−").replace(".", ",") if round(v, casas) else "0"
_p = lambda v, casas=1: f"{v:.{casas}f}".replace(".", ",")


def _lista(itens: list[str]) -> str:
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def fatos(r: dict) -> list[dict]:
    nome = lambda p: _MES[int(p[5:7]) - 1]
    curto = lambda g: g["nome"][0].lower() + g["nome"][1:] if g["grupo"] in ("diesel", "oleo", "carvao") else g["nome"]
    primeiro = lambda g: g["variacao"][0]
    seguem, prox = sorted((g for g in r["por_indice"] if g["grupo"] in INDICES), key=primeiro), r["meses"][0]
    saida = [{"tema": "Próximo ajuste", "texto": f"O conjuntural do PMO de {nome(prox)} deve sair assim contra o de {nome(r['pmo'])}, na média das usinas de cada índice: {_lista([f'{curto(g)} {_n(primeiro(g))}%' for g in seguem])}."}]
    if r["imposto"]["falta"]:
        outros, fim = ("O estrutural já saiu sem eles", "O conjuntural ainda não. A conta supõe que eles saem no próximo arquivo.") if r["imposto"]["suposto"] else ("O estrutural e o revisado já saíram sem eles", "O conjuntural ainda não: a queda entra no próximo PMO.")
        saida.append({"tema": "O imposto", "texto": f"Parte da queda não é combustível: desde 1º/01/2027 o CVU não leva PIS e Cofins. {outros}, com corte de 9,25% na maioria das usinas. {fim}"})
    sabado = r["entra"][0]
    saida.append({"tema": "Quando entra", "texto": f"A cotação de {nome(r['cotacoes'][0])} {'já saiu no CVU revisado' if r['adiante'][0] < 0 else 'chega primeiro ao CVU revisado'} de {nome(str(pd.Period(prox, 'M') - 1))}. O ONS costuma passar a usá-lo no segundo sábado do mês, {sabado[8:10]}/{sabado[5:7]}, e o PMO de {nome(prox)} parte dele."})
    saida.append({"tema": "Para que serve cada um", "texto": "O conjuntural segue o preço do combustível de agora: vale no despacho e nos dois primeiros meses do NEWAVE. Do terceiro mês em diante o NEWAVE usa o estrutural, que segue o preço futuro e tem um valor por ano."})
    na_troca = next((m for m, x in enumerate(r["troca"]) if x), None)
    if na_troca is not None and (com := [g for g in r["por_indice"] if g["grupo"] in ("jkm", "hh", "brent") and g["estrutural"]]):
        ano, do_ano = r["anos"][na_troca][0], lambda g: g["estrutural"][na_troca][0]
        antes = f"No PMO de {nome(prox)} só o dólar mexe com gás e carvão. " if na_troca else ""
        saida.append({"tema": "Estrutural", "texto": f"{antes}Em {nome(r['meses'][na_troca])} a CCEE troca a curva futura: com os preços de hoje, o valor de {ano} mudaria {_lista([f'{_n(do_ano(g))}% no {curto(g)}' for g in com])}."})
    falta = max(r["adiante"][0], 0)
    if a := next((x for x in r["teste"]["por_adiante"] if x["adiante"] == falta), None):
        quando = ("Com o mês da cotação fechado" if not falta else "Com a cotação ainda em aberto" if falta == 1 else f"Faltando {falta} meses para a cotação fechar") + (", como agora" if r["adiante"][0] >= 0 else "")
        saida.append({"tema": "Quanto acerta", "texto": f"{quando}, o previsor errou {_p(a['erro'])}% em média nos testes, contra {_p(a['repetir'])}% de repetir o último CVU, e foi melhor em {a['ganhou']} de {a['meses']} PMOs."})
    return saida


def veredito(t: dict) -> str:
    """A resposta à pergunta da página, na medida do que o teste mostrou."""
    a, z = t["por_adiante"][0], t["por_adiante"][-1]
    vezes = a["repetir"] / max(a["erro"], 0.1)
    frases = [f"{'Para o próximo ajuste, sim' if a['erro'] < 0.8 * a['repetir'] else 'Pouco'}: com o mês da cotação fechado, ele erra {_p(a['erro'])}% em média, e repetir o último CVU erra {_p(a['repetir'])}%{f', {_p(vezes)} vezes mais' if vezes >= 1.5 else ''}."]
    if empata := [GRUPOS[g["grupo"]].lower() if g["grupo"] in ("diesel", "oleo", "carvao") else GRUPOS[g["grupo"]] for g in t["por_grupo"] if g["grupo"] in INDICES and g["erro"] > 0.95 * g["repetir"]]:
        frases.append(f"A exceção é {_lista(empata)}, em que empata.")
    if z["adiante"]:
        frases.append(f"Quanto mais longe, menos ele ajuda: {z['adiante']} meses antes de a cotação fechar, erra {_p(z['erro'])}%, contra {_p(z['repetir'])}%, e é melhor em {z['ganhou']} de {z['meses']} PMOs.")
    if trocas := [q for q in t["trocas"] if q["ano"] == 0]:
        frases.append(f"No estrutural, ele foi melhor em {sum(q['erro'] < q['repetir'] for q in trocas)} das {len(trocas)} trocas da curva futura.")
    return " ".join(frases)


@dataclass
class Conta:
    """A previsão dos próximos PMOs, de onde saem a página e os arquivos para baixar. Os valores têm o imposto."""

    base: Base
    cenario: Cenario
    pmo: pd.Period                            # o último conjuntural publicado
    meses: list[pd.Period]
    previstos: dict[pd.Period, pd.DataFrame]  # PMO -> custo e outros, por chave
    curva: dict[pd.Period, pd.DataFrame]      # PMO -> estrutural, [chave, ano]
    sem: dict[str, pd.Period]                 # tabela -> PMO em que ela sai, ou se supõe que saia, sem o imposto
    aliquota: dict[str, float]

    def fica(self, tabela: str, k: str, pmo: pd.Period) -> float:
        """O que sobra do valor quando o imposto sai."""
        return 1 - self.aliquota.get(k, CHEIA) if pmo >= self.sem[tabela] else 1.0


def calcular(d: Dados, hoje: date) -> Conta:
    pmo = d.conj["mes"].max()
    b, meses = saber(d, pmo, d.rev["mes"].max(), hoje), list(pd.period_range(pmo + 1, periods=ADIANTE, freq="M"))
    c = cenario(b, d.w, hoje, meses[-1] - 2)
    sem = {n: d.sem[q] or max(TIRA_IMPOSTO, pmo + 1) for n, q in (("conjuntural", "conj"), ("estrutural", "estr"))}
    return Conta(b, c, pmo, meses, {p: conjuntural(b, c, p) for p in meses}, {p: estrutural(b, c, p) for p in meses}, sem, d.aliquota)


def prever(d: Dados, x: Conta, hoje: date, teste: pd.DataFrame, provas: dict) -> dict:
    b, c, conj_ate, meses, sem, previstos, curva, rev_ate = x.base, x.cenario, x.pmo, x.meses, x.sem, x.previstos, x.curva, d.rev["mes"].max()
    adiante = [(p - 2 - _M(hoje)).n + 1 if p - 2 > b.mes else -1 for p in meses]  # -1: a cotação já saiu no revisado
    publicado_ = {q: vigentes(publicado(q)) for q in ("cvu_conjuntural", "cvu_estrutural")}
    fator = {k: 1 - d.aliquota.get(k, CHEIA) for k in b.ultimo.index}
    passado = publicado_["cvu_conjuntural"].pivot_table(index="mes", columns="chave", values="cvu", aggfunc="first")
    perto = teste[(teste["tipo"] == "conjuntural") & (teste["adiante"] == 0)]
    agora = vigentes(d.conj[d.conj["mes"] == conj_ate]).set_index("chave")
    usinas = []
    for k, l in agora.iterrows():
        if k not in b.ultimo.index:
            continue
        f, g = b.formulas.get(k, Formula()), b.formulas.get(k, Formula()).principal
        com = [previstos[p].loc[k].sum() if k in previstos[p].index else np.nan for p in meses]
        valor = [v * (fator[k] if p >= sem["conjuntural"] else 1) for v, p in zip(com, meses)]
        so_cotacao = l["custo"]
        if f.confia and l["custo"] > 0 and np.isfinite(com[0]):
            q0, passo = conj_ate - 2, c.degrau.loc[conj_ate]
            so_cotacao = l["custo"] * f.custo(c.indices.loc[meses[0] - 2], c.dolar[q0], passo) / f.custo(c.indices.loc[q0], c.dolar[q0], passo)
        tem, fica = (fator[k] if p >= sem["conjuntural"] else 1 for p in (conj_ate, meses[0]))  # o que sobra do valor sem o imposto, no publicado e no próximo
        faixa = [0.0 if h < 0 else provas["faixa"].get(g, [np.nan] * ADIANTE)[min(h, ADIANTE - 1)] for h in adiante]
        hoje_ = passado.loc[conj_ate, k]
        e = publicado_["cvu_estrutural"]
        e = e[(e["mes"] == b.pmo_estrutural) & (e["chave"] == k)].set_index("ano")["cvu"]
        h = passado[k].dropna()
        usinas.append({
            "chave": k, "cod": int(l["cod"]), "usina": l["usina"], "combustivel": l["combustivel"], "leilao": l["leilao"], "termino": str(l["termino"]) if l["termino"] is not pd.NaT else None, "grupo": g, "formula": descrever(f, b.indices.loc[conj_ate - 2], b.dolar[conj_ate - 2], c.degrau.loc[conj_ate]) if f.confia and l["custo"] > 0 else [],
            "erro": _r(f.erro), "aliquota": _r(100 * (1 - fator[k])), "medida": k in d.aliquota, "publicado": _r(hoje_), "custo": _r(l["custo"]), "previsto": [_r(v) for v in valor], "com_imposto": [_r(v) for v in com], "faixa": [_r(v) for v in faixa],
            # o que separa o publicado do próximo, na ordem: a cotação, o dólar com a inflação, e o imposto
            "partes": [_r(tem * (so_cotacao - l["custo"])), _r(tem * (com[0] - l["cvu"] - (so_cotacao - l["custo"]))), _r(com[0] * (fica - tem))] if np.isfinite(com[0]) else None,
            "historico": [[str(m), _r(v)] for m, v in h.items()], "teste": [[str(m), _r(v * (fator[k] if d.sem["conj"] and m >= d.sem["conj"] else 1))] for m, v in zip(*(perto[perto["chave"] == k][x] for x in ("pmo", "previsto")))],
            "estrutural": {"anos": [int(a) for a in e.index], "publicado": [_r(v) for v in e], "previsto": [[_r(v * (fator[k] if p >= sem["estrutural"] else 1)) for v in curva[p].loc[k]] if k in curva[p].index else None for p in meses]},
        })
    indices = []
    for k, (nome, aberto, _) in INDICES.items():
        s = d.w.mensal["carvao"] if k == "carvao" else _mensal(d.w.diario[aberto])
        s = s[s.index >= b.indices.index[0]]
        indices.append({"chave": k, "nome": nome, "aberto": ABERTOS[aberto][0], "unidade": ABERTOS[aberto][1], "ate": str(s.index[-1]) if k == "carvao" else combustiveis.ler(aberto).index[-1].date().isoformat(),
                        "implicito": [[str(m), _r(v, 1)] for m, v in b.indices[k].dropna().items()], "previsto": [[str(m), _r(v, 1)] for m, v in c.indices[k][b.mes + 1:].items()], "preco": [[str(m), _r(v)] for m, v in s.items()], "aberto_em_base": [[str(m), _r(v, 1)] for m, v in _aberto(k, b, d.w).items() if m < _M(hoje)],
                        "curva": {str(a): _r(v, 1) for a, v in b.curva[k].items()} if k in b.curva else {}, "usinas": sum(u["grupo"] == k and u["previsto"][0] is not None for u in usinas)})
    r = {
        "hoje": hoje.isoformat(), "pmo": str(conj_ate), "revisado": str(rev_ate), "estrutural": str(b.pmo_estrutural), "cotacao": str(b.mes), "meses": [str(p) for p in meses], "cotacoes": [str(p - 2) for p in meses], "adiante": adiante,
        "entra": [_segundo_sabado(p - 1).isoformat() for p in meses],  # o revisado do mês anterior tem a mesma cotação, e o ONS passa a usá-lo aí
        "anos": [[p.year + j for j in range(5)] for p in meses], "troca": [p.month in TROCA for p in meses],
        "imposto": {"conjuntural": str(sem["conjuntural"]), "estrutural": str(sem["estrutural"]), "falta": d.sem["conj"] is None, "suposto": d.sem["conj"] is None and d.sem["rev"] is None},
        "dolar": {"historico": [[str(m), _r(v, 4)] for m, v in b.dolar[b.indices.index[0]:].items()], "previsto": [[str(m), _r(v, 4)] for m, v in c.dolar[b.mes + 1:].items()], "ate": d.w.diario["dolar"].index[-1].date().isoformat()},
        "edicao": str(max(vistas(d.w, hoje), default="")), "grupos": GRUPOS, "indices": indices, "por_indice": resumir_grupos(usinas, ADIANTE), "usinas": usinas, "so_estrutural": len(set(b.estrutural.index) - set(b.ultimo.index)), "teste": provas,
    }
    velho = lambda i: (_M(hoje) - _M(i["ate"])).n > 2 if i["chave"] == "carvao" else (hoje - date.fromisoformat(i["ate"])).days > PARADO
    return r | {"fatos": fatos(r), "veredito": veredito(provas), "parados": [{"nome": i["nome"], "aberto": i["aberto"], "ate": i["ate"]} for i in indices if velho(i)]}


# ---------------------------------------------------------------- os arquivos no formato da CCEE

def _crus(pasta: str, mes: pd.Period) -> pd.DataFrame:
    """As linhas do PMO como vieram no arquivo da CCEE: as mesmas colunas, a mesma ordem, tudo em texto. Mais três colunas de serviço: _k, _de e _ate."""
    with con() as c:
        for a in reversed(brutos(pasta)):
            t = c.execute(f"select * from {ler_parquet([a])} where MES_REFERENCIA::varchar = '{mes:%Y%m}'").df()
            if len(t):
                break
    t = t.astype(object).where(t.notna(), "")
    nomes = {_coluna(n): n for n in t}
    cod, prazo = pd.to_numeric(t[nomes["CODIGO_MODELO_PRECO"]], errors="coerce"), lambda n: pd.to_datetime(t[n], format="%d/%m/%Y", errors="coerce").dt.to_period("M")
    return t.assign(_k=_chave(cod.fillna(-1), t["PRODUTO"]), _de=prazo("INICIO_SUPRIMENTO"), _ate=prazo("TERMINO_SUPRIMENTO"))


def _numero(v: float) -> str:
    """Até duas casas, com ponto e sem zero à direita, como no portal: 366.1."""
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _ccee(partes: list[pd.DataFrame]) -> dict:
    """O CSV do portal: UTF-8 sem marca, vírgula entre as colunas, ponto no decimal, e nada depois da última linha."""
    t = pd.concat(partes, ignore_index=True)
    return {"linhas": len(t), "texto": t[[n for n in t if not n.startswith("_")]].to_csv(index=False, lineterminator="\r\n").removesuffix("\r\n")}


def _conjuntural_ccee(x: Conta, com_imposto: bool) -> dict:
    t, partes = _crus("cvu_conjuntural", x.pmo), []
    dois = t["_k"].duplicated(keep=False)  # o contrato que vale e o que ainda vai começar, cada um na sua linha
    for p in x.meses:
        vale, linhas = ~(t["_ate"] < p).fillna(False).astype(bool), []
        for k, de, repete, custo, cvu in zip(*(s[vale] for s in (t["_k"], t["_de"], dois, t["CUSTO_COMBUSTIVEL"], t["CVU_CONJUNTURAL"]))):
            if repete and k in x.base.depois.index and de is not pd.NaT and de > p:
                v = _do_contrato(x.base, x.cenario, k, x.base.depois.loc[k], p)
            elif k in x.previstos[p].index:
                v = tuple(x.previstos[p].loc[k])
            else:  # sem código no modelo de preço: fica o que saiu
                v = (float(custo or 0) / x.fica("conjuntural", k, x.pmo), (float(cvu or 0) - float(custo or 0)) / x.fica("conjuntural", k, x.pmo))
            fica = 1.0 if com_imposto else x.fica("conjuntural", k, p)
            linhas.append((_numero(v[0] * fica), _numero(sum(v) * fica)))
        q = t[vale].assign(MES_REFERENCIA=f"{p:%Y%m}")
        q["CUSTO_COMBUSTIVEL"], q["CVU_CONJUNTURAL"] = zip(*linhas)
        partes.append(q)
    return _ccee(partes)


def _estrutural_ccee(x: Conta) -> dict:
    de, partes = x.base.pmo_estrutural, []
    t = _crus("cvu_estrutural", de)
    t["_ano"], quem = t["ANO_HORIZONTE"].astype(int), [n for n in t if n not in ("ANO_HORIZONTE", "CVU_ESTRUTURAL")]
    t["_bloco"] = (t[quem].astype(str) != t[quem].astype(str).shift()).any(axis=1).cumsum()
    for p in x.meses:
        q = t[~(t["_ate"] < p).fillna(False).astype(bool)]
        if p.year > de.year:  # na virada sai o ano que passou e entra mais um, com a mesma usina
            q = pd.concat([q[q["_ano"] >= p.year], *(q[q["_ano"] == de.year + 4].assign(_ano=a) for a in range(de.year + 5, p.year + 5))]).sort_values(["_bloco", "_ano"], kind="stable")
        v = [x.curva[p].at[k, a] * x.fica("estrutural", k, p) if k in x.curva[p].index else float(antes or 0) for k, a, antes in zip(q["_k"], q["_ano"], q["CVU_ESTRUTURAL"])]
        partes.append(q.assign(MES_REFERENCIA=f"{p:%Y%m}", ANO_HORIZONTE=q["_ano"].astype(str), CVU_ESTRUTURAL=[_numero(y) for y in v]))
    return _ccee(partes)


def arquivos(x: Conta, com_imposto: bool) -> dict:
    """Os CVUs previstos nos arquivos que a CCEE publicaria com eles. `com_imposto`: também o conjuntural com PIS e Cofins, enquanto o publicado os tem."""
    nome = lambda tabela, fim="": f"custo_variavel_unitario_{tabela}_previsto_{x.meses[0]:%Y%m}_{x.meses[-1]:%Y%m}{fim}.csv"
    r = {"conjuntural": {"nome": nome("conjuntural")} | _conjuntural_ccee(x, False)}
    if com_imposto:
        r["conjuntural_com_imposto"] = {"nome": nome("conjuntural", "_com_pis_cofins")} | _conjuntural_ccee(x, True)
    if x.base.pmo_estrutural is not None:
        r["estrutural"] = {"nome": nome("estrutural")} | _estrutural_ccee(x)
    return r


# ---------------------------------------------------------------- guardar

def _segundo_sabado(p: pd.Period) -> date:
    return pd.date_range(p.start_time, periods=2, freq="W-SAT")[1].date()


def _assinatura() -> str:
    """Muda quando a CCEE publica, quando chega fonte nova ou quando a conta muda: só então o teste se refaz."""
    s = hashlib.sha1(Path(__file__).read_bytes())
    for pasta in ("cvu_conjuntural", "cvu_revisado", "cvu_estrutural"):
        for a in brutos(pasta):
            s.update(a.name.encode() + a.read_bytes())
    for a in brutos("cvu_indices"):
        s.update(a.name.encode())
    return s.hexdigest()


def derivar(aviso=lambda _: None, hoje: date | None = None) -> dict[str, str]:
    """A previsão e o teste, guardados para a página. Sem os arquivos da CCEE ou sem os índices, fica o que havia."""
    try:
        hoje = hoje or date.today()
        d = abrir(hoje)
        if not d.completo:
            return {}
        aviso("CVU previsto: a conta e o teste")
        guarda, assinatura = config.ESTADO / "cvu_teste.json", _assinatura()
        antes = ler_json(guarda) or {}
        if antes.get("assinatura") == assinatura:
            teste = pd.DataFrame(antes["linhas"], columns=antes["colunas"])
            teste["pmo"] = pd.PeriodIndex(teste["pmo"], freq="M")
        else:
            teste = testar(d)
            salvar_json(guarda, {"assinatura": assinatura, "colunas": list(teste.columns), "linhas": teste.assign(pmo=teste["pmo"].astype(str)).round(4).values.tolist()})
        x = calcular(d, hoje)
        salvar_json(PARA_BAIXAR, arquivos(x, d.sem["conj"] is None))
        salvar_json(ARQUIVO, prever(d, x, hoje, teste, resumir_teste(teste)))
        return {}
    except Exception as e:
        return {"cvu.previsto": f"{type(e).__name__}: {e}"}


@guardado
def resumo() -> dict:
    if not (r := ler_json(ARQUIVO)):
        raise FileNotFoundError("Ainda sem dados do CVU da CCEE ou dos preços de combustível. Atualize a central para baixar.")
    return r


@guardado
def para_baixar() -> dict:
    if not (r := ler_json(PARA_BAIXAR)):
        raise FileNotFoundError("Ainda sem dados do CVU da CCEE ou dos preços de combustível. Atualize a central para baixar.")
    return r
