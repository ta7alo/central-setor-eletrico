"""Índices que movem o CVU das térmicas, só de fontes abertas: EIA, ACER, Comissão Europeia, Banco Mundial, Banco Central e BLS.

A CCEE reajusta o CVU com cotações pagas (Platts e NYMEX), que não podem ser republicadas. Aqui entra, para cada uma, o preço público que anda com ela:
o Brent, o diesel do Golfo do México e o Henry Hub da EIA; o gás natural liquefeito entregue na Europa, da ACER, pelo JKM; o óleo combustível de alto enxofre
do boletim semanal da Comissão Europeia; o carvão da Austrália, do Banco Mundial, que acompanha o índice da CCEE melhor que o da África do Sul. Quanto cada um se
afasta do índice da CCEE quem mede é cvu.py. O dólar (PTAX de venda), o IPCA e o CPI-U são os mesmos.

Cada índice vira bruto/cvu_indices/<chave>.parquet, com dia e valor. A projeção mensal da EIA (STEO) fica com uma edição por arquivo, em bruto/steo/: o teste
do previsor precisa de cada uma como ela saiu.
"""
from __future__ import annotations

import io
import json
import re
from datetime import date, datetime, timedelta
from typing import Callable
from urllib.parse import urljoin

import openpyxl
import pandas as pd

from .. import config
from ..deposito import Relatorio, anotar, brutos, con, gravar_tabela, ler_parquet, manifesto
from ..rede import AcessoBloqueado, Cliente, FalhaRede, NaoEncontrado

DESDE = date(2024, 1, 1)
EIA, SGS = "https://www.eia.gov/dnav/", "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados"
STEO = "https://www.eia.gov/outlooks/steo/archives/{}{:%y}_base.xlsx"
STEO_DESDE = date(2025, 1, 1)
BANCO_MUNDIAL = "https://www.worldbank.org/en/research/commodity-markets"
EUROPA = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"
# O endereço destas planilhas muda quando elas são trocadas: sai da página que as lista.
PLANILHA = {"carvao": re.compile(r'https://[^"]*CMO-Historical-Data-Monthly\.xlsx'), "oleo": re.compile(r'/document/download/[^"]*Weekly_Oil_Bulletin_Prices_History[^"]*\.xlsx')}
_MESES = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
_LINHA = re.compile(r"(\d{4})\s+([A-Z][a-z]{2})-\s*(\d{1,2})\s+to\s")
_STEO = {"NGHHUUS": "hh", "BREPUUS": "brent", "DSWHUUS_$": "diesel"}


# ---------------------------------------------------------------- leitura de cada formato

def eia(b: bytes) -> list[tuple]:
    """A página do preço diário: uma linha por semana, de segunda a sexta. Feriado e dia que ainda não saiu vêm em branco."""
    linhas = []
    for tr in b.decode("utf-8", "replace").split("<tr")[1:]:
        celulas = [re.sub(r"<[^>]*>|&nbsp;", " ", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(celulas) == 6 and (m := _LINHA.search(celulas[0])):
            segunda = date(int(m[1]), _MESES[m[2]], int(m[3]))
            linhas += [(segunda + timedelta(days=i), float(v)) for i, v in enumerate(celulas[1:]) if re.fullmatch(r"-?\d+(\.\d+)?", v)]
    return linhas


def sgs(b: bytes) -> list[tuple]:
    return [(datetime.strptime(r["data"], "%d/%m/%Y").date(), float(r["valor"])) for r in json.loads(b)]


def acer(b: bytes) -> list[tuple]:
    """O preço do GNL entregue na União Europeia, em euros por MWh."""
    t = pd.read_csv(io.BytesIO(b), encoding="latin-1")
    col = next(c for c in t.columns if c.upper().startswith("EU PRICE"))
    v = pd.to_numeric(t[col], errors="coerce")
    return [(date.fromisoformat(d), float(x)) for d, x in zip(t["DATE"], v) if x == x]


def bls(b: bytes) -> list[tuple]:
    j = json.loads(b)
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError("o BLS não atendeu: " + "; ".join(j.get("message") or ["sem motivo"]))
    return [(date(int(r["year"]), int(r["period"][1:]), 1), float(r["value"])) for s in j["Results"]["series"] for r in s["data"] if r["period"] != "M13" and re.fullmatch(r"[\d.]+", r["value"])]


def carvao(b: bytes) -> list[tuple]:
    """A planilha mensal do Banco Mundial: o carvão da Austrália, em dólares por tonelada."""
    linhas = list(openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)["Monthly Prices"].iter_rows(values_only=True))
    topo = next(r for r in linhas if any(str(c).startswith("Coal, Australian") for c in r))
    col = next(i for i, c in enumerate(topo) if str(c).startswith("Coal, Australian"))
    return [(date(int(r[0][:4]), int(r[0][5:]), 1), float(r[col])) for r in linhas if re.fullmatch(r"\d{4}M\d{2}", str(r[0])) and isinstance(r[col], (int, float))]


def oleo(b: bytes) -> list[tuple]:
    """O boletim semanal: o óleo combustível com mais de 1% de enxofre, sem imposto, na média da União Europeia, em euros por tonelada. A semana mais nova vem primeiro."""
    linhas = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)["Prices wo taxes"].iter_rows(values_only=True, max_col=20, max_row=400)
    col = next(linhas).index("EU_price_wo_tax_fuel_oil_2")
    return [(r[0].date(), float(r[col])) for r in linhas if isinstance(r[0], datetime) and isinstance(r[col], (int, float))]


def steo(b: bytes) -> pd.DataFrame:
    """Os preços por mês da edição, do que já passou ao fim da projeção."""
    linhas = list(openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)["2tab"].iter_rows(values_only=True, max_row=45))
    ano = next(int(x) for r in linhas[:6] for x in r if isinstance(x, (int, float)) and 2000 < x < 2100)
    colunas = {_STEO[r[0]]: [x if isinstance(x, (int, float)) else None for x in r[2:74]] for r in linhas if r[0] in _STEO}
    if len(colunas) != len(_STEO):
        raise ValueError("a planilha da EIA mudou de formato")
    t = pd.DataFrame(colunas, dtype=float)
    t.insert(0, "mes", pd.period_range(f"{ano}-01", periods=len(t), freq="M").to_timestamp())
    return t.dropna(subset=["hh"])


# ---------------------------------------------------------------- o que se busca

# chave -> (endereço, leitura, menor e maior valor possíveis, horas entre uma conferência e outra)
def _itens(hoje: date) -> dict[str, tuple[str, Callable[[bytes], list[tuple]], float, float, int]]:
    desde = f"?formato=json&dataInicial={DESDE:%d/%m/%Y}"
    return {
        "brent": (EIA + "pet/hist/rbrted.htm", eia, 5, 300, 5),
        "diesel": (EIA + "pet/hist/eer_epd2dxl0_pf4_rgc_dpgd.htm", eia, 0.2, 15, 5),
        "hh": (EIA + "ng/hist/rngwhhdd.htm", eia, 0.5, 100, 5),
        "gnl": ("https://aegis.acer.europa.eu/terminal/price_assessments/historical_data", acer, 1, 400, 5),
        "dolar": (SGS.format(1) + desde, sgs, 2, 15, 5),
        "euro": (SGS.format(21619) + desde, sgs, 2, 20, 5),
        "ipca": (SGS.format(433) + "?formato=json&dataInicial=01/01/2023", sgs, -3, 5, 20),
        "cpi": (f"https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0?startyear={hoje.year - 3}&endyear={hoje.year}", bls, 250, 800, 20),
        "carvao": (BANCO_MUNDIAL, carvao, 20, 800, 20),
        "oleo": (EUROPA, oleo, 50, 3000, 20),
    }


def _bytes(cliente: Cliente, chave: str, url: str) -> bytes:
    if chave not in PLANILHA:
        return cliente.pedir(url).content
    if not (m := PLANILHA[chave].search(cliente.pedir(url).content.decode("utf-8", "replace"))):
        raise ValueError("a página não traz mais a planilha de preços")
    return cliente.pedir(urljoin(url, m[0].replace("&amp;", "&"))).content


def _vencido(destino: str, horas: float) -> bool:
    r = manifesto().get(destino)
    return not r or not (config.BRUTO / destino).exists() or datetime.now() - datetime.fromisoformat(r["conferido"]) > timedelta(hours=horas)


def _anotar(destino: str, url: str, mudou: bool) -> None:
    agora = datetime.now().isoformat(timespec="seconds")
    antes = manifesto().get(destino, {})
    anotar({destino: {**antes, "url": url, "conferido": agora, **({"baixado": agora} if mudou or "baixado" not in antes else {})}})


def _guardar(chave: str, linhas: list[tuple], minimo: float, maximo: float) -> bool:
    """Grava a série. Diz se ela trouxe algo novo."""
    t = pd.DataFrame(linhas, columns=["dia", "valor"]).drop_duplicates("dia", keep="last").sort_values("dia")
    t = t[t["dia"] >= (date(2023, 1, 1) if chave in ("ipca", "cpi") else DESDE)].reset_index(drop=True)
    if len(t) < 20 or t["valor"].min() < minimo or t["valor"].max() > maximo:
        raise ValueError(f"o índice {chave} veio com {len(t)} valores ou fora do que é possível")
    t["dia"] = pd.to_datetime(t["dia"])
    antes = ler(chave)
    gravar_tabela(t, config.BRUTO / "cvu_indices" / f"{chave}.parquet")
    return not antes.equals(ler(chave))


def _edicoes(cliente: Cliente, rel: Relatorio, hoje: date) -> None:
    """Uma edição da EIA por mês. As passadas não mudam: vêm uma vez só. A do mês sai entre os dias 6 e 14."""
    for p in pd.period_range(STEO_DESDE, hoje, freq="M"):
        destino, d = f"steo/{p}.parquet", p.to_timestamp().date()
        if (config.BRUTO / destino).exists() or (p == pd.Period(hoje, "M") and hoje.day < 6):
            continue
        url = STEO.format(list(_MESES)[d.month - 1].lower(), d)
        try:
            gravar_tabela(steo(cliente.pedir(url).content), config.BRUTO / destino)
            _anotar(destino, url, True)
            rel.novos.append(destino)
        except NaoEncontrado:
            continue  # ainda não saiu, ou não houve edição: a próxima busca é no outro dia


def atualizar(aviso=lambda _: None, hoje: date | None = None) -> Relatorio:
    rel, cliente, hoje = Relatorio("combustiveis"), Cliente("combustiveis"), hoje or date.today()
    procurar = _vencido("cvu_indices/ipca.parquet", 20) or not brutos("steo")  # a edição da EIA se procura uma vez por dia, com os índices mensais
    for chave, (url, leitura, minimo, maximo, horas) in _itens(hoje).items():
        destino = f"cvu_indices/{chave}.parquet"
        if not _vencido(destino, horas):
            rel.iguais += 1
            continue
        aviso(f"Índices do CVU: {chave}")
        try:
            mudou = _guardar(chave, leitura(_bytes(cliente, chave, url)), minimo, maximo)
            _anotar(destino, url, mudou)
            if mudou:
                rel.novos.append(destino)
            else:
                rel.iguais += 1
        except AcessoBloqueado as e:
            rel.bloqueio = str(e)
            return rel
        except (FalhaRede, ValueError, KeyError, StopIteration) as e:
            rel.falhas.append((chave, str(e) or "o arquivo mudou de formato"))
    try:
        if procurar:
            _edicoes(cliente, rel, hoje)
    except AcessoBloqueado as e:
        rel.bloqueio = str(e)
    except (FalhaRede, ValueError, KeyError, StopIteration) as e:
        rel.falhas.append(("steo", str(e) or "a planilha mudou de formato"))
    return rel


# ---------------------------------------------------------------- o que a conta lê

def ler(chave: str) -> pd.Series:
    """A série guardada, por dia. Vazia enquanto ela não veio."""
    a = config.BRUTO / "cvu_indices" / f"{chave}.parquet"
    if not a.exists():
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    with con() as c:
        t = c.execute(f"select dia, valor from {ler_parquet([a])} order by dia").df()
    return pd.Series(t["valor"].to_numpy(float), index=pd.DatetimeIndex(t["dia"]))


def edicoes() -> dict[pd.Period, pd.DataFrame]:
    """mês da edição -> os preços dela, por mês."""
    saida = {}
    with con() as c:
        for a in brutos("steo"):
            t = c.execute(f"select * from {ler_parquet([a])}").df()
            saida[pd.Period(a.stem, "M")] = t.set_index(pd.PeriodIndex(t["mes"], freq="M")).drop(columns="mes")
    return saida
