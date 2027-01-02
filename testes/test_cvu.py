"""CVU previsto: a fórmula de cada usina, a previsão dos próximos PMOs e o teste, num mundo em que a resposta é conhecida; e a leitura de cada fonte de preço."""
import inspect
import io
import json
from datetime import date, datetime

import numpy as np
import openpyxl
import pandas as pd
import pytest

import cvu_falso as falso
from central import config, cvu, estatico, referencias, servidor
from central.deposito import manifesto
from central.fontes import combustiveis
from central.rede import AcessoBloqueado, Cliente, FalhaRede, NaoEncontrado

M = lambda t: pd.Period(t, "M")


_pronto: dict[str, bytes] = {}  # os arquivos de um mundo só, feitos uma vez: a pasta de dados se apaga entre um teste e outro


def _por(nomes: str) -> None:
    for nome, conteudo in _pronto.items():
        if nome.startswith(nomes):
            (config.DADOS / nome).parent.mkdir(parents=True, exist_ok=True)
            (config.DADOS / nome).write_bytes(conteudo)


@pytest.fixture(autouse=True)
def curto(monkeypatch):
    monkeypatch.setattr(cvu, "ORIGENS", 2 if _pronto else 10)  # o mundo guardado traz o teste mais longo


@pytest.fixture
def mundo():
    if not _pronto:
        falso.gravar()
        assert cvu.derivar(hoje=falso.HOJE) == {}
        _pronto.update({a.relative_to(config.DADOS).as_posix(): a.read_bytes() for a in config.DADOS.rglob("*") if a.is_file()})
        for nome in _pronto:
            if not nome.startswith("bruto/"):
                (config.DADOS / nome).unlink()
        cvu.resumo.cache_clear()
    _por("bruto/")
    return falso.indices(), falso.dolar()


def _guardado(_mundo) -> dict:
    return json.loads(_pronto["tabelas/cvu_previsto.json"])


@pytest.fixture
def previsto(mundo):
    _por("")
    r = cvu.resumo()
    return r, {u["cod"]: u for u in r["usinas"]}, *mundo


# ---------------------------------------------------------------- a leitura dos arquivos da CCEE

def test_le_os_tres_arquivos_com_o_cabecalho_de_cada_ano(mundo):
    conj, rev, estr = (cvu.publicado(f"cvu_{q}") for q in ("conjuntural", "revisado", "estrutural"))
    assert len(conj) == 25 * len(falso.USINAS) and len(rev) == 24 * len(falso.USINAS) and len(estr) == 24 * 5 * len(falso.TODAS)
    l = conj.iloc[0]
    assert (l["usina"], l["chave"], l["combustivel"], l["leilao"]) == ("Usina 211", "211|2020-15", "GAS NATURAL", "2O LEILAO DE ENERGIA NOVA") and l["termino"] == M("2030-12")
    assert set(estr["ano"]) == set(range(2025, 2032)) and "custo" not in estr


def test_contrato_que_ainda_nao_comecou_nao_toma_o_lugar_do_que_vale():
    t = pd.DataFrame({"mes": [M("2027-01")] * 3, "chave": ["a", "a", "b"], "inicio": [M("2027-03"), M("2020-01"), M("2028-01")], "cvu": [900.0, 500.0, 70.0]})
    assert cvu.vigentes(t).set_index("chave")["cvu"].to_dict() == {"a": 500.0, "b": 70.0}  # sem outro, fica o que há


# ---------------------------------------------------------------- a fórmula

def test_acha_a_formula_de_cada_usina(mundo):
    d = cvu.abrir(falso.HOJE)
    b = cvu.saber(d, falso.FIM, falso.FIM - 1, falso.HOJE)
    principal = {k.split("|")[0]: f.principal for k, f in b.formulas.items()}
    assert [principal[c] for c in ("211", "12", "236", "235", "98", "176", "900", "910")] == ["hh", "jkm", "brent", "diesel", "oleo", "carvao", "jkm", "brl"]
    mista = b.formulas["900|2020-15"]
    assert list(mista.pesos) == ["jkm"] and mista.usd == pytest.approx(6, rel=.05) and mista.brl == pytest.approx(40, rel=.05) and mista.erro < .05
    assert all(f.erro < .05 for f in b.formulas.values())
    andou = b.indices["jkm"] / b.indices["jkm"].iloc[0]  # o índice implícito repete o caminho da cotação que a CCEE não publica
    assert np.allclose(andou, mundo[0]["jkm"].reindex(andou.index) / mundo[0]["jkm"][andou.index[0]], rtol=1e-3)


def test_biomassa_nao_ganha_indice_de_combustivel():
    f = np.linspace(5, 6, 20)
    x = pd.DataFrame({"y": 100 * f, "dolar": f, "hh": 1.0, "jkm": 1.0, "brent": 1.0, "usd": 1.0, 11: 1.0, 1: 1.0})
    assert cvu.formula(x, "GAS NATURAL").principal != "" and cvu.formula(x, "BIOMASSA").principal == ""  # o dólar explicaria, mas ela não o segue


def test_media_do_mes_completa_os_dias_que_faltam():
    s = pd.Series(10.0, index=pd.bdate_range("2026-11-02", "2026-12-23"))
    s["2026-12-17":] = 20.0                                       # os últimos cinco pregões
    assert cvu.media(s, M("2026-11"), date(2027, 1, 2)) == 10 and cvu.media(s, M("2027-02"), date(2027, 1, 2)) == 20
    assert cvu.media(s, M("2026-12"), date(2027, 1, 2)) == pytest.approx((12 * 10 + 5 * 20 + 6 * 20) / 23)  # de 24 a 31 não saiu preço
    assert cvu.media(s, M("2026-12"), date(2026, 12, 18)) == pytest.approx((12 * 10 + 20 + 10 * 12) / 23)   # no dia 18 só se viu o do dia 17


def test_imposto_de_cada_usina_sai_do_estrutural_de_janeiro(mundo):
    d = cvu.abrir(falso.HOJE)
    assert {int(k.split("|")[0]): v for k, v in d.aliquota.items()} == {c: v[5] for c, v in falso.TODAS.items()}
    assert d.sem == {"conj": None, "rev": None, "estr": M("2027-01")}


# ---------------------------------------------------------------- a previsão

def test_proximo_pmo_repete_a_regra_e_tira_o_imposto(previsto):
    r, usinas, I, usd = previsto
    assert (r["pmo"], r["revisado"], r["cotacao"], r["meses"][0], r["cotacoes"][0], r["adiante"][:2]) == ("2027-01", "2026-12", "2026-11", "2027-02", "2026-12", [0, 1])
    for c, u in usinas.items():
        carvao = "carvao" in falso.USINAS[c][1]  # no dia 2 o Banco Mundial ainda não deu dezembro: a cotação repete a de novembro
        certo = sum(falso.conjuntural(c, M("2027-02"), M("2026-12"), I.assign(carvao=I["carvao"].shift(1)) if carvao else I, usd))
        folga = 2e-2 if "oleo" in falso.USINAS[c][1] else 2e-3  # o boletim do óleo é semanal: a semana da virada mistura dois meses
        assert u["com_imposto"][0] == pytest.approx(certo, rel=folga), c
        assert u["previsto"][0] == pytest.approx(certo * (1 - falso.USINAS[c][5]), rel=folga), c
        assert sum(u["partes"]) == pytest.approx(u["previsto"][0] - u["publicado"], abs=.05)
    assert r["entra"][:2] == ["2027-01-09", "2027-02-13"] and r["imposto"]["suposto"] is True


def test_contrato_que_acaba_deixa_de_ter_previsao(previsto):
    u = previsto[1][902]
    assert u["termino"] == "2027-02" and u["previsto"][0] is not None and u["previsto"][1:] == [None] * 5


def test_estrutural_so_anda_com_o_dolar_ate_a_troca_da_curva(previsto):
    r, usinas, I, usd = previsto
    assert r["troca"] == [False, False, False, True, False, False] and r["anos"][0] == [2027, 2028, 2029, 2030, 2031]
    for c in (211, 12, 236, 235, 98, 176, 900, 910):
        certo = [falso.estrutural(c, M("2027-02"), a, I, usd) * (1 - falso.USINAS[c][5]) for a in r["anos"][0]]
        assert usinas[c]["estrutural"]["previsto"][0] == pytest.approx(certo, rel=3e-3), c
    antes, depois = usinas[12]["estrutural"]["previsto"][2], usinas[12]["estrutural"]["previsto"][3]
    assert antes == pytest.approx(usinas[12]["estrutural"]["previsto"][1], rel=1e-3) and abs(depois[0] / antes[0] - 1) > 5e-3
    assert usinas[211]["estrutural"]["previsto"][3] == pytest.approx(usinas[211]["estrutural"]["previsto"][2], rel=1e-3)  # a projeção da EIA não mudou


def test_cotacao_que_ja_saiu_no_revisado_vale_como_esta(mundo):
    I, usd = mundo
    custo, outros = falso.conjuntural(12, M("2027-01"), M("2026-12"), I, usd)
    linhas = []
    for c in falso.USINAS:
        x, o = falso.conjuntural(c, M("2027-01"), M("2026-12"), I, usd)
        linhas.append({"MES_REFERENCIA": "202701", "SIGLA_PARCELA": f"Usina {c}", "TIPO_COMBUSTIVEL": falso.USINAS[c][0], "LEILAO": "2º Leilão", "PRODUTO": "2020-15", "INICIO_SUPRIMENTO": "01/01/2020", "TERMINO_SUPRIMENTO": falso.USINAS[c][6], "cod": c, "CUSTO_COMBUSTIVEL": round(1.1 * x, 2), "CVU_CONJUNTURAL": round(1.1 * x + o, 2)})
    falso._ccee("cvu_revisado", linhas, "CODIGO_MODELO_PRECO")
    assert cvu.derivar(hoje=date(2027, 1, 9)) == {}
    r = cvu.resumo()
    u = next(u for u in r["usinas"] if u["cod"] == 12)
    assert r["adiante"][0] == -1 and u["faixa"][0] == 0 and u["com_imposto"][0] == pytest.approx(1.1 * custo + outros, rel=2e-3)  # vale o da CCEE, não o preço aberto
    assert "já saiu no CVU revisado" in " ".join(f["texto"] for f in r["fatos"])


def test_depois_que_o_conjuntural_sai_sem_imposto(mundo):
    I, usd = falso.gravar(fim=M("2027-02"), hoje=date(2027, 2, 20), sem={"rev": M("2027-01"), "conj": M("2027-02")})
    assert cvu.derivar(hoje=date(2027, 2, 20)) == {}
    r = cvu.resumo()
    assert (r["pmo"], r["meses"][0], r["cotacoes"][0]) == ("2027-02", "2027-03", "2027-01") and r["imposto"] == {"conjuntural": "2027-02", "estrutural": "2027-01", "falta": False, "suposto": False}
    assert "O imposto" not in [f["tema"] for f in r["fatos"]] and r["teste"]["por_adiante"][0]["erro"] < r["teste"]["por_adiante"][0]["repetir"] / 2  # o teste devolve o imposto antes de comparar
    for u in r["usinas"]:
        c = u["cod"]
        if c == 902:
            continue  # o contrato dela acabou em fevereiro
        assert u["previsto"][0] == pytest.approx(sum(falso.conjuntural(c, M("2027-03"), M("2027-01"), I, usd)) * (1 - falso.USINAS[c][5]), rel=2e-2), c
        assert u["partes"][2] == 0 and sum(u["partes"]) == pytest.approx(u["previsto"][0] - u["publicado"], abs=.05)


def test_revisado_sem_imposto_confirma_a_queda(mundo):
    falso.gravar(hoje=date(2027, 1, 9), sem={"rev": M("2026-12")})  # a norma não deixa antes de janeiro: não conta
    assert cvu.abrir(date(2027, 1, 9)).sem["rev"] is None
    r = {"imposto": {"falta": True, "suposto": False}}
    textos = {f["tema"]: f["texto"] for f in cvu.fatos({**_guardado(mundo), **r})}
    assert "O estrutural e o revisado já saíram sem eles" in textos["O imposto"] and "supõe" not in textos["O imposto"]


# ---------------------------------------------------------------- os arquivos no formato da CCEE

def _ler(arquivo: dict) -> pd.DataFrame:
    return pd.read_csv(io.StringIO(arquivo["texto"]), dtype=str, keep_default_na=False)


def test_quem_so_esta_no_estrutural_tem_a_propria_formula(previsto):
    r, usinas, I, usd = previsto
    f = cvu.saber(cvu.abrir(falso.HOJE), falso.FIM, falso.FIM - 1, falso.HOJE).so_estrutural["950|POTT2028"]
    assert f.principal == "jkm" and f.erro < .05 and r["so_estrutural"] == 1 and 950 not in usinas
    t = _ler(cvu.para_baixar()["estrutural"]).query("CODIGO_MODELO_PRECO == '950' and MES_REFERENCIA == '202702'")
    assert list(t["CVU_ESTRUTURAL"].astype(float)) == pytest.approx([falso.estrutural(950, M("2027-02"), a, I, usd) for a in range(2027, 2032)], rel=5e-3)
    assert {q["quando"] for q in r["teste"]["so_estrutural"]} <= {"troca", "entre"} and all(q["erro"] < q["repetir"] for q in r["teste"]["so_estrutural"])


def test_o_arquivo_sai_igual_ao_do_portal():
    t = pd.DataFrame({"MES_REFERENCIA": ["202701"] * 2, "SIGLA_PARCELA": ["UTE Pecém II", "Ato 1, parte 2"], "CVU_CONJUNTURAL": [cvu._numero(366.1), cvu._numero(450.0)], "_k": ["a", "b"]})
    assert cvu._ccee([t])["texto"].encode("utf-8") == 'MES_REFERENCIA,SIGLA_PARCELA,CVU_CONJUNTURAL\r\n202701,UTE Pecém II,366.1\r\n202701,"Ato 1, parte 2",450'.encode("utf-8")
    assert [cvu._numero(v) for v in (0, 1200, 4239.3, 18.256)] == ["0", "1200", "4239.3", "18.26"]


def test_arquivo_repete_as_linhas_da_ccee_com_os_valores_da_pagina(previsto):
    r, usinas, *_ = previsto
    a, meses = cvu.para_baixar(), [p.replace("-", "") for p in r["meses"]]
    assert {k: v["nome"] for k, v in a.items()} == {k: f"custo_variavel_unitario_{n}.csv" for k, n in (("conjuntural", "conjuntural_previsto_202702_202707"), ("conjuntural_com_imposto", "conjuntural_previsto_202702_202707_com_pis_cofins"), ("estrutural", "estrutural_previsto_202702_202707"))}
    for qual, campo in (("conjuntural", "previsto"), ("conjuntural_com_imposto", "com_imposto")):
        t, crus = _ler(a[qual]), cvu._crus("cvu_conjuntural", M("2027-01"))
        assert list(t.columns) == [c for c in crus if not c.startswith("_")] and len(t) == a[qual]["linhas"] and list(t["MES_REFERENCIA"].unique()) == meses
        fixas = [c for c in t if c not in ("MES_REFERENCIA", "CUSTO_COMBUSTIVEL", "CVU_CONJUNTURAL")]
        assert t[t["MES_REFERENCIA"] == "202702"][fixas].values.tolist() == crus[fixas].values.tolist()
        cod = next(c for c in t if c.startswith("CODIGO"))
        for d in t.to_dict("records"):
            assert float(d["CVU_CONJUNTURAL"]) == pytest.approx(usinas[int(d[cod])][campo][meses.index(d["MES_REFERENCIA"])], abs=.011) and float(d["CUSTO_COMBUSTIVEL"]) <= float(d["CVU_CONJUNTURAL"])
        assert list(t[t[cod] == "902"]["MES_REFERENCIA"]) == ["202702"]  # o contrato dela acaba em fevereiro
    e = _ler(a["estrutural"])
    assert len(e[e["MES_REFERENCIA"] == "202702"]) == 5 * len(falso.TODAS) and len(e[e["MES_REFERENCIA"] == "202703"]) == 5 * (len(falso.TODAS) - 1)
    for c, u in usinas.items():
        assert list(e[(e["CODIGO_MODELO_PRECO"] == str(c)) & (e["MES_REFERENCIA"] == "202702")]["CVU_ESTRUTURAL"].astype(float)) == pytest.approx(u["estrutural"]["previsto"][0], abs=.011)


def test_usina_com_dois_contratos_sai_em_duas_linhas(mundo):
    arq = next((config.BRUTO / "cvu_conjuntural").glob("2027*"))
    t = pd.read_json(io.StringIO(cvu._crus("cvu_conjuntural", M("2027-01")).drop(columns=["_k", "_de", "_ate"]).to_json(orient="records")), dtype=False)
    novo = t[t.iloc[:, t.columns.str.startswith("CODIGO").argmax()] == "12"].assign(INICIO_SUPRIMENTO="01/04/2027")
    novo["CUSTO_COMBUSTIVEL"], novo["CVU_CONJUNTURAL"] = (str(round(float(novo[c].iloc[0]) / 2, 2)) for c in ("CUSTO_COMBUSTIVEL", "CVU_CONJUNTURAL"))
    t.loc[novo.index, "TERMINO_SUPRIMENTO"] = "31/03/2027"
    falso.gravar_tabela(pd.concat([t, novo], ignore_index=True), arq)
    a = _ler(cvu.arquivos(cvu.calcular(cvu.abrir(falso.HOJE), falso.HOJE), False)["conjuntural"])
    q = a[a[next(c for c in a if c.startswith("CODIGO"))] == "12"]
    assert list(zip(q["MES_REFERENCIA"], q["INICIO_SUPRIMENTO"])) == [("202702", "01/01/2020"), ("202702", "01/04/2027"), ("202703", "01/01/2020"), ("202703", "01/04/2027"), ("202704", "01/04/2027"), ("202705", "01/04/2027"), ("202706", "01/04/2027"), ("202707", "01/04/2027")]
    v = q["CVU_CONJUNTURAL"].astype(float).tolist()
    assert v[1] == pytest.approx(v[0] / 2, rel=.01) and v[3] == pytest.approx(v[2] / 2, rel=.01)


def test_na_virada_do_ano_o_estrutural_troca_o_horizonte(mundo):
    for velho in config.BRUTO.glob("cvu_*/2027*"):
        velho.unlink()
    falso.gravar(fim=M("2026-10"), hoje=date(2026, 10, 2))
    a = cvu.arquivos(cvu.calcular(cvu.abrir(date(2026, 10, 2)), date(2026, 10, 2)), True)
    e = _ler(a["estrutural"])
    for p, anos in (("202612", range(2026, 2031)), ("202701", range(2027, 2032))):
        q = e[e["MES_REFERENCIA"] == p]
        assert q["ANO_HORIZONTE"].astype(int).tolist() == list(anos) * len(falso.TODAS) and q["CODIGO_MODELO_PRECO"].tolist() == [str(c) for c in falso.TODAS for _ in anos] and (q["CVU_ESTRUTURAL"].astype(float) > 0).all()


# ---------------------------------------------------------------- o teste

def test_o_teste_acerta_com_a_cotacao_fechada_e_erra_mais_longe(previsto):
    t = previsto[0]["teste"]
    a = {x["adiante"]: x for x in t["por_adiante"]}
    assert a[0]["erro"] < a[0]["repetir"] / 4 and a[0]["ganhou"] == a[0]["meses"] and a[0]["erro"] < a[1]["erro"] < a[3]["erro"]
    assert {x["chave"] for x in t["indices"]} == set(cvu.INDICES) and all(x["erro"] < (2 if x["chave"] == "oleo" else .5) for x in t["indices"] if x["chave"] != "carvao")
    assert t["entre_trocas"][0]["erro"] < .2 and t["ate"] == "2027-01"
    assert [f == sorted(f) for f in t["faixa"].values()] == [True] * len(t["faixa"])  # a faixa nunca estreita com a distância


def test_a_previsao_de_um_mes_nao_olha_para_o_que_veio_depois(mundo):
    I, usd = mundo
    antes = cvu.testar(cvu.abrir(falso.HOJE), 7)
    J, outro = I.copy(), usd.copy()
    J.loc["2026-07":] *= 2.0          # daqui em diante, outro mundo
    outro["2026-07":] *= 1.3
    falso.gravar(J, outro)
    depois = cvu.testar(cvu.abrir(falso.HOJE), 7)
    chaves = ["tipo", "chave", "pmo", "adiante", "ano"]
    ate = lambda t: t[(t["tipo"] != "indice") & (12 * t["pmo"].dt.year + t["pmo"].dt.month - t["adiante"] <= 12 * 2026 + 8)].set_index(chaves)[["previsto", "repetir"]].sort_index()
    a, b = ate(antes), ate(depois)
    assert len(a) > 500 and a.index.equals(b.index)
    assert np.allclose(a["previsto"], b["previsto"], rtol=2e-3) and np.allclose(a["repetir"], b["repetir"], rtol=2e-3)


def test_o_teste_so_se_refaz_quando_algo_muda(previsto, monkeypatch):
    chamou = []
    monkeypatch.setattr(cvu, "testar", lambda *a, **k: chamou.append(1) or 1 / 0)
    assert cvu.derivar(hoje=falso.HOJE) == {} and not chamou
    falso.gravar(fim=M("2026-12"))    # a CCEE trocou os arquivos
    assert "ZeroDivisionError" in cvu.derivar(hoje=falso.HOJE)["cvu.previsto"] and chamou


# ---------------------------------------------------------------- o que a página lê

def test_frases_e_resposta_sem_buraco(previsto):
    r = previsto[0]
    temas = [f["tema"] for f in r["fatos"]]
    assert temas == ["Próximo ajuste", "O imposto", "Quando entra", "Para que serve cada um", "Estrutural", "Quanto acerta"]
    textos = " ".join(f["texto"] for f in r["fatos"]) + r["veredito"]
    assert not any(x in textos for x in ("nan", "None", "{", "chr(")) and "PMO de fevereiro" in textos and "09/01" in textos and r["veredito"].startswith("Para o próximo ajuste, sim")
    json.dumps(r, allow_nan=False)


def test_resposta_honesta_quando_o_previsor_nao_ajuda():
    g = lambda grupo, erro, repetir: {"grupo": grupo, "erro": erro, "repetir": repetir}
    t = {"por_adiante": [{"adiante": 0, "erro": 5.0, "repetir": 5.1, "ganhou": 9, "meses": 19}], "por_grupo": [g("hh", 3, 9), g("carvao", 6.2, 6.1), g("brl", 1, 1)], "trocas": []}
    texto = cvu.veredito(t)
    assert texto.startswith("Pouco:") and "A exceção é carvão importado" in texto and "vezes mais" not in texto


def test_rota_site_e_referencias(previsto):
    assert servidor.ROTAS["cvu-previsto"]()["pmo"] == "2027-01" and '"cvu-previsto": cvu.resumo' in inspect.getsource(estatico.rotas)
    assert set(servidor.ROTAS["cvu-arquivos"]()) == {"conjuntural", "conjuntural_com_imposto", "estrutural"} and '"cvu-arquivos": cvu.para_baixar' in inspect.getsource(estatico.rotas)
    assert all(x in estatico.LICENCAS for x in ("cvu-previsto", "cvu-arquivos", "ACER", "Comissão Europeia", "Banco Mundial", "BLS"))
    r = referencias.referencias()
    assert (r["cvu.conjuntural"]["edicao"], r["cvu.revisado"]["edicao"], r["cvu.estrutural"]["edicao"], r["cvu.projecao"]["edicao"]) == ("2027-01", "2026-12", "2027-01", "2026-12") and r["cvu.dolar"]["ate"] == "2027-01-01"


def test_fonte_que_parou_de_publicar_aparece(previsto):
    assert previsto[0]["parados"] == []
    assert cvu.derivar(hoje=date(2027, 1, 20)) == {}
    parados = {p["nome"]: p["ate"] for p in cvu.resumo()["parados"]}
    assert "Henry Hub" in parados and parados["JKM"] == "2027-01-01" and "Carvão importado" not in parados


def test_sem_arquivo_ou_sem_preco_a_pagina_espera(mundo):
    (config.BRUTO / "cvu_indices" / "gnl.parquet").unlink()
    assert cvu.derivar(hoje=falso.HOJE) == {}
    with pytest.raises(FileNotFoundError):
        cvu.resumo()


# ---------------------------------------------------------------- as fontes de preço

def _xlsx(folha: str, linhas: list[list]) -> bytes:
    livro = openpyxl.Workbook()
    livro.active.title = folha
    for l in linhas:
        livro.active.append(l)
    b = io.BytesIO()
    livro.save(b)
    return b.getvalue()


PAGINA_EIA = b"<table><tr><td>2026 Dec-28 to Jan- 1</td><td>61.50</td><td>62.10</td><td>&nbsp;</td><td></td><td>60</td></tr><tr><td>2026 Nov- 2 to Nov- 6</td><td>70</td><td>71</td><td>72</td><td>73</td><td>-0.5</td></tr><tr><td>nada</td></tr></table>"


def test_le_cada_formato():
    assert combustiveis.eia(PAGINA_EIA) == [(date(2026, 12, 28), 61.5), (date(2026, 12, 29), 62.1), (date(2027, 1, 1), 60.0), (date(2026, 11, 2), 70.0), (date(2026, 11, 3), 71.0), (date(2026, 11, 4), 72.0), (date(2026, 11, 5), 73.0), (date(2026, 11, 6), -.5)]
    assert combustiveis.sgs(b'[{"data":"02/01/2026","valor":"5.4210"}]') == [(date(2026, 1, 2), 5.421)]
    assert combustiveis.acer("DATE,NWE PRICE,EU PRICE (€/MWh)\n2026-12-22,30.1,31.5\n2026-12-23,30,N/A\n".encode("latin-1", "replace")) == [(date(2026, 12, 22), 31.5)]
    assert combustiveis.bls(json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": [{"year": "2026", "period": "M11", "value": "325.1"}, {"year": "2025", "period": "M13", "value": "320"}, {"year": "2025", "period": "M10", "value": "-"}]}]}}).encode()) == [(date(2026, 11, 1), 325.1)]
    with pytest.raises(ValueError, match="BLS"):
        combustiveis.bls(b'{"status": "REQUEST_NOT_PROCESSED", "message": ["limite"]}')
    assert combustiveis.carvao(_xlsx("Monthly Prices", [["World Bank"], [None, "Crude oil", "Coal, Australian **"], [None, "($/bbl)", "($/mt)"], ["2026M10", 70, 131.5], ["2026M11", 71, "…"]])) == [(date(2026, 10, 1), 131.5)]
    assert combustiveis.oleo(_xlsx("Prices wo taxes", [["Date", "x", "EU_price_wo_tax_fuel_oil_2"], [datetime(2026, 12, 28), 1, 540.25], [None, None, "nota"]])) == [(date(2026, 12, 28), 540.25)]


def test_projecao_da_eia_por_mes():
    linhas = [["Table 2"], [None, None, 2023]] + [[k, "nome", *[v] * 72] for k, v in (("NGHHUUS", 3.2), ("BREPUUS", 74), ("DSWHUUS_$", 2.4))]
    t = combustiveis.steo(_xlsx("2tab", linhas))
    assert len(t) == 72 and t["mes"].iloc[0] == pd.Timestamp("2023-01-01") and t[["hh", "brent", "diesel"]].iloc[-1].tolist() == [3.2, 74, 2.4]
    with pytest.raises(ValueError, match="mudou de formato"):
        combustiveis.steo(_xlsx("2tab", linhas[:3]))


def test_uma_fonte_que_falha_nao_para_as_outras(monkeypatch):
    dias, pedidos = pd.bdate_range("2026-01-01", "2026-12-30"), []
    def pedir(self, url, **k):
        pedidos.append(url)
        if "steo" in url:
            raise NaoEncontrado("404")
        if "bcdata.sgs" in url:
            return type("R", (), {"content": json.dumps([{"data": f"{d:%d/%m/%Y}", "valor": "0.4" if ".433/" in url else "5.5"} for d in dias]).encode()})()
        if "aegis" in url:
            return type("R", (), {"content": ("DATE,EU PRICE\n" + "\n".join(f"{d:%Y-%m-%d},30" for d in dias)).encode()})()
        raise FalhaRede("fora do ar")
    monkeypatch.setattr(Cliente, "pedir", pedir)
    rel = combustiveis.atualizar(hoje=falso.HOJE)
    assert {c for c, _ in rel.falhas} == {"brent", "diesel", "hh", "cpi", "carvao", "oleo"} and not rel.bloqueio
    assert len(combustiveis.ler("gnl")) == len(dias) and combustiveis.ler("dolar").iloc[-1] == 5.5 and combustiveis.ler("hh").empty
    assert "cvu_indices/gnl.parquet" in manifesto() and "cvu_indices/hh.parquet" not in manifesto()
    n = len(pedidos)
    combustiveis.atualizar(hoje=falso.HOJE)  # o que veio há pouco não se pede de novo
    assert not any("sgs" in u or "aegis" in u for u in pedidos[n:])


def test_valor_impossivel_nao_entra_e_bloqueio_para_tudo(monkeypatch):
    with pytest.raises(ValueError, match="fora do que é possível"):
        combustiveis._guardar("brent", [(d.date(), 9999.0) for d in pd.bdate_range("2026-01-01", periods=40)], 5, 300)
    def barrado(self, url, **k):
        raise AcessoBloqueado("403")
    monkeypatch.setattr(Cliente, "pedir", barrado)
    rel = combustiveis.atualizar(hoje=falso.HOJE)
    assert rel.bloqueio == "403" and not rel.falhas
