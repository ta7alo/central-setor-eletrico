"""Um mundo em que se sabe a fórmula de cada usina: cotações, dólar e inflação inventados, e os arquivos que a CCEE publicaria com eles."""
from datetime import date

import numpy as np
import pandas as pd

from central import config, cvu
from central.deposito import gravar_tabela

HOJE, FIM = date(2027, 1, 2), pd.Period("2027-01", "M")
IPCA, CPI = 1.004 ** 12, 1.0025 ** 12
MESES = pd.period_range("2023-12", "2027-06", freq="M")
# usina -> combustível, {índice: fator}, parcela fixa em US$, parcela em R$, outros custos, alíquota, fim do contrato
USINAS = {
    **{c: ("Gás Natural", {"hh": 20.0 + i}, 0, 0, 30, .0925, "31/12/2030") for i, c in enumerate((211, 86, 137))}, **{c: ("Gás Natural", {"jkm": 9.0 + i}, 0, 0, 25, .0925, "31/12/2030") for i, c in enumerate((12, 241, 97))},
    **{c: ("Gás Natural", {"brent": 1.5 + i / 10}, 0, 0, 20, .0925, "31/12/2030") for i, c in enumerate((236, 224))}, **{c: ("Diesel", {"diesel": 90.0 + i}, 0, 0, 40, .0925, "31/12/2030") for i, c in enumerate((235, 162))},
    **{c: ("Óleo Combustível", {"oleo": .25 + i / 50}, 0, 0, 35, a, "31/12/2030") for i, (c, a) in enumerate(((98, .0925), (73, .0925), (170, .0365)))}, **{c: ("Carvão Mineral Importado", {"carvao": .4 + i / 50}, 0, 0, 15, .0925, "31/12/2030") for i, c in enumerate((176, 163))},
    900: ("Gás Natural", {"jkm": 7.0}, 6.0, 40.0, 30, .0925, "31/12/2030"), 901: ("Gás Natural", {"jkm": 9.0}, 0, 0, 25, 0.0, "31/12/2030"), 902: ("Gás Natural", {"hh": 22.0}, 0, 0, 30, .0925, "28/02/2027"),
    **{910 + i: ("Biomassa", {}, 0, 0, 200 + 30 * i, .0925, "31/12/2030") for i in range(4)},
}
# do leilão de capacidade: só no estrutural, porque o contrato começa em 2028, e sem imposto desde sempre
SO_ESTRUTURAL = {950: ("Gás Natural", {"jkm": 8.0}, 0, 0, 33, 0.0, "31/07/2043")}
TODAS = USINAS | SO_ESTRUTURAL


def indices() -> pd.DataFrame:
    """A cotação da CCEE, por mês, em dólares."""
    g = np.random.default_rng(7)
    return pd.DataFrame({k: v * np.exp(np.cumsum(g.normal(0, .08, len(MESES)))) for k, v in {"hh": 3.5, "jkm": 12, "brent": 75, "diesel": 2.3, "oleo": 480, "carvao": 110}.items()}, index=MESES)


def dolar() -> pd.Series:
    return pd.Series(5.5 * np.exp(np.cumsum(np.random.default_rng(3).normal(0, .02, len(MESES)))), index=MESES)


def degrau(p: pd.Period, taxa: float) -> float:
    return taxa ** sum(q.month == 11 for q in pd.period_range("2025-02", p, freq="M"))


def conjuntural(c: int, pmo: pd.Period, q: pd.Period, I: pd.DataFrame, usd: pd.Series) -> tuple[float, float]:
    """(custo do combustível, outros custos) pela regra, com imposto."""
    _, pesos, fixo, real, outros, *_ = USINAS[c]
    return usd[q] * (sum(p * I[k][q] for k, p in pesos.items()) + fixo * degrau(pmo, CPI)) + real * degrau(pmo, IPCA), outros * degrau(pmo, IPCA)


def estrutural(c: int, pmo: pd.Period, ano: int, I: pd.DataFrame, usd: pd.Series) -> float:
    """O valor de um ano, com imposto. A curva do gás americano não anda; as outras respondem à metade do preço à vista, só na troca; óleo e diesel usam 12 meses no primeiro ano."""
    _, pesos, fixo, real, outros, *_ = TODAS[c]
    troca = max(p for p in pd.period_range(pmo - 4, pmo, freq="M") if p.month in cvu.TROCA)
    def cotacao(k: str) -> float:
        if k in ("diesel", "oleo"):
            return I[k][pmo - 13: pmo - 2].mean() if ano == pmo.year else I[k].iloc[0]
        return 3.5 if k == "hh" else I[k].iloc[0] * (I[k][troca - 2] / I[k].iloc[0]) ** .5
    return usd[pmo - 2] * (sum(p * cotacao(k) for k, p in pesos.items()) + fixo * degrau(pmo, CPI)) + (real + outros) * degrau(pmo, IPCA)


def _ccee(pasta: str, linhas: list[dict], cabecalho: str) -> None:
    t = pd.DataFrame(linhas).astype(str).rename(columns={"cod": cabecalho})
    for ano, parte in t.groupby(t["MES_REFERENCIA"].str[:4]):
        gravar_tabela(parte.reset_index(drop=True), config.BRUTO / pasta / f"{ano}.parquet")


def gravar(I: pd.DataFrame | None = None, usd: pd.Series | None = None, fim: pd.Period = FIM, hoje: date = HOJE, sem: dict[str, pd.Period] | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """Grava os arquivos da CCEE até o PMO `fim` e as cotações abertas até a véspera de `hoje`. `sem`: o mês em que cada tabela sai sem o imposto; o estrutural, na data da norma."""
    sem = {"estr": cvu.TIRA_IMPOSTO} | (sem or {})
    corte = lambda c, tabela, m: 1 - TODAS[c][5] if tabela in sem and m >= sem[tabela] else 1
    I, usd = indices() if I is None else I, dolar() if usd is None else usd
    quem = lambda c, m: {"MES_REFERENCIA": f"{m:%Y%m}", "SIGLA_PARCELA": f"Usina {c} (antiga Outra)", "TIPO_COMBUSTIVEL": TODAS[c][0], "LEILAO": "2º Leilão de Energia Nova", "PRODUTO": "POTT2028" if c in SO_ESTRUTURAL else "2020-15", "INICIO_SUPRIMENTO": "01/08/2028" if c in SO_ESTRUTURAL else "01/01/2020", "TERMINO_SUPRIMENTO": TODAS[c][6], "cod": c}
    conj, rev, estr = [], [], []
    for m in pd.period_range("2025-01", fim, freq="M"):
        for c in USINAS:
            for nome, tabela, q in (("conj", conj, m - 2), ("rev", rev, m - 1)):
                custo, outros = (v * corte(c, nome, m) for v in conjuntural(c, m, q, I, usd))
                if tabela is conj or m < fim:
                    tabela.append(quem(c, m) | {"CUSTO_COMBUSTIVEL": round(custo, 2), "CVU_CONJUNTURAL": round(custo, 2) + round(outros, 2)})
        for c in TODAS if m.year > 2025 or m.month > 1 else ():
            estr += [quem(c, m) | {"ANO_HORIZONTE": a, "CVU_ESTRUTURAL": round(estrutural(c, m, a, I, usd) * corte(c, "estr", m), 2)} for a in range(m.year, m.year + 5)]
    for pasta, linhas, cabecalho in (("cvu_conjuntural", conj, "CODIGO_MODELO_PREÇO"), ("cvu_revisado", rev, "CODIGO_MODELO_PREÃ\x87O"), ("cvu_estrutural", estr, "CODIGO_MODELO_PRECO")):
        _ccee(pasta, linhas, cabecalho)
    abertas(I, usd, hoje)
    return I, usd


def abertas(I: pd.DataFrame, usd: pd.Series, hoje: date = HOJE) -> None:
    """O preço aberto é o da CCEE em outro nível, igual em todos os dias do mês."""
    dias = pd.bdate_range("2024-01-01", pd.Timestamp(hoje) - pd.Timedelta(days=1))
    p, serie = dias.to_period("M"), lambda v, d=dias: pd.DataFrame({"dia": d, "valor": np.asarray(v, float)})
    semanas, mes = pd.date_range("2024-01-01", dias[-1], freq="W-MON"), pd.period_range("2023-01", dias[-1].to_period("M") - 1, freq="M")
    t = {"hh": serie(1.04 * I["hh"][p]), "brent": serie(1.01 * I["brent"][p]), "diesel": serie(.97 * I["diesel"][p]), "gnl": serie(.9 * I["jkm"][p] * 3.41214 / 1.1), "dolar": serie(usd[p]), "euro": serie(1.1 * usd[p]),
         "oleo": serie(1.1 * I["oleo"][semanas.to_period("M")] / 1.1, semanas), "carvao": serie(1.2 * I["carvao"][mes[mes >= "2024-01"]], mes[mes >= "2024-01"].to_timestamp()),
         "ipca": serie(np.full(len(mes), .4), mes.to_timestamp()), "cpi": serie(300 * 1.0025 ** np.arange(len(mes)), mes.to_timestamp())}
    for k, v in t.items():
        gravar_tabela(v, config.BRUTO / "cvu_indices" / f"{k}.parquet")
    for e in pd.period_range("2025-01", dias[-1].to_period("M"), freq="M"):
        m = pd.period_range(f"{e.year - 3}-01", periods=72, freq="M")
        gravar_tabela(pd.DataFrame({"mes": m.to_timestamp(), "hh": 3.5, "brent": 75.0, "diesel": 2.3}), config.BRUTO / "steo" / f"{e}.parquet")
