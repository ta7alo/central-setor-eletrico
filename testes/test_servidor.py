"""Servidor: respostas, erros em português e proteção contra pedidos de fora."""
import io
import re

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from central import config, servidor
from central.rede import pausa, registrar_pausa

web = TestClient(servidor.app)


def test_sem_dados_a_tela_explica():
    r = web.get("/dados/situacao.json").json()
    assert {f["id"] for f in r["fontes"]} == {"ons", "ccee", "acervo", "aneel", "noaa", "gefs", "cpc", "merge", "metar", "ecmwf", "chirps", "monitor", "combustiveis"} and r["series"] == []
    r = web.get("/dados/resumo.json")
    assert r.status_code == 404 and "Ainda sem dados: EAR por subsistema (ONS)" in r.json()["erro"]


@pytest.mark.parametrize("rota", ["dados/expansao.json", "dados/leiloes.json", "dados/decisoes-filtros.json", "dados/tarifas-filtros.json", "consulta/decisoes?texto=x", "consulta/similares", "dados/similares.json", "dados/similares/hidrologia.json", "dados/clima.json",
                                  "dados/previsao.json", "dados/mapa/mar.json", "dados/mapa/meses.json", "dados/mapa/series.json", "dados/quinzena.json", "dados/mapa/quinzena.json", "dados/chuva-observada.json", "dados/mapa/chuva-observada.json",
                                  "dados/campos.json", *(f"dados/mapa/campos-{g}.json" for g in ("250", "500", "850", "superficie", "vertical", "chuva")),
                                  "dados/radar.json", "dados/ena.json", "dados/ena-local/sin.json", "dados/programa.json", "dados/carga-prevista.json", "dados/sobra.json", "dados/forma.json", "dados/pmo.json", "dados/gsf.json",
                                  "dados/cvu-previsto.json", "dados/cvu-arquivos.json", "dados/operacao.json", "dados/intercambio.json", "dados/cascatas.json", "dados/cascata/grande.json", "dados/usinas.json"])
def test_sem_dados_nenhuma_rota_da_erro_interno(rota):
    r = web.get("/" + rota)
    assert r.status_code == 404 and r.json()["erro"].startswith("Ainda sem dados")


@pytest.mark.parametrize("rota", ["nada", "serie/ena.subsistema/marte", "serie", "conjunto/ons/x", "conjunto/../x", "similares/astrologia", "similares/clima", "mapa", "mapa/lua", "cascata", "cascata/nilo"])
def test_rota_errada_e_404_com_mensagem(hidrologia, rota):
    r = web.get(f"/dados/{rota}.json")
    assert r.status_code == 404


def test_serie_e_etag(hidrologia):
    r = web.get("/dados/serie/ena.subsistema/sin/30d.json")
    assert r.json()["campos"]["pct"][-1] == 100 and len(r.json()["datas"]) == 30
    assert web.get("/dados/serie/ena.subsistema/sin/30d.json", headers={"If-None-Match": r.headers["etag"]}).status_code == 304


def test_receitas_e_pesos_pela_rede(hidrologia):
    padrao, hidro = (web.get(f"/dados/{c}.json").json() for c in ("similares", "similares/hidrologia"))
    assert padrao["receita"] == "hidrologia-e-clima" and hidro["receita"] == "hidrologia"
    proprio = web.get("/consulta/similares", params={"meses": 6, "pesos": '{"ear.subsistema": 9}'}).json()
    assert proprio["receita"] is None and proprio["pesos"]["ear.subsistema"] == 5 and proprio["meses"] == 6  # o peso máximo é 5
    r = web.get("/consulta/similares", params={"pesos": '{"ear.subsistema": 0}'})
    assert r.status_code == 422 and "ao menos um fator" in r.json()["detail"]


def test_pedidos_de_fora_sao_recusados(monkeypatch):
    chamadas = []
    monkeypatch.setattr(servidor, "_rodar_quieto", chamadas.append)
    assert web.post("/atualizar").status_code == 403
    assert web.post("/tentar/ccee").status_code == 403
    assert web.get("/dados/situacao.json", headers={"Host": "site-qualquer.com"}).status_code == 400
    assert chamadas == []


def test_tentar_de_novo_encerra_a_pausa(monkeypatch):
    chamadas = []
    monkeypatch.setattr(servidor, "_rodar_quieto", chamadas.append)
    registrar_pausa("ccee", 403, "bloqueado", 12)
    assert web.post("/tentar/marte", headers={"X-Central": "1"}).status_code == 404
    assert web.post("/tentar/ccee", headers={"X-Central": "1"}).json()["ok"] is True
    assert pausa("ccee") is None and chamadas == [("ccee",)]
    assert web.post("/atualizar", headers={"X-Central": "1"}).json()["ok"] is False  # a primeira ainda está marcada como rodando


def test_planilha_da_tela():
    r = web.post("/planilha", json={"nome": "ena sin", "colunas": [["Data", "data"], ["ENA", "numero"]], "linhas": [["2026-12-01", 1.5], ["2026-12-02", None]], "nota": "Fonte: ONS"})
    wb = load_workbook(io.BytesIO(r.content))
    assert "ena_sin.xlsx" in r.headers["content-disposition"] and wb["Dados"]["B2"].value == 1.5 and wb["Fonte"]["A1"].value == "Fonte: ONS"


def test_planilha_do_grafico_traz_casas_decimais():
    """Os gráficos mandam [nome, tipo, casas]; a célula guarda o valor inteiro e só o formato arredonda."""
    r = web.post("/planilha", json={"nome": "ear", "colunas": [["Dia", "texto"], ["2026 (%)", "numero", 1], ["Carga", "numero", 0], ["Outro", "numero", None]], "linhas": [["31/12", 45.678, 91830.4, 2]]})
    assert r.status_code == 200
    ws = load_workbook(io.BytesIO(r.content))["Dados"]
    assert ws["B2"].value == 45.678 and [ws[c].number_format for c in ("B2", "C2", "D2")] == ["#,##0.0", "#,##0", "General"]


def test_consulta_com_erro_volta_em_portugues():
    r = web.get("/consulta/arquivo/ons/a/b")
    assert r.status_code == 422 and "catálogo" in r.json()["erro"]
    assert web.get("/consulta/similares?meses=6&pesos=[]").status_code == 422


def test_links_da_tela_levam_a_paginas_que_existem():
    """Menu, textos e “veja também” apontam por nome; uma página que muda de nome não pode deixar link para trás."""
    pasta = config.RAIZ / "web" / "js"
    paginas = {a.stem for a in (pasta / "paginas").glob("*.js")}
    menu = set(re.findall(r"\['([a-z0-9-]+)', '[^']+', 'M", (pasta / "app.js").read_text("utf-8")))
    assert menu == paginas
    for a in pasta.rglob("*.js"):
        texto = a.read_text("utf-8")
        alvos = set(re.findall(r"href: '#([a-z-]+)", texto)) | {p for v in re.findall(r"veja\((\[.*?\])\)", texto) for p in re.findall(r"\['([a-z-]+)", v)}
        assert alvos <= paginas, a.name


def test_paginas_abrem():
    assert "<title>Mileto · Central do Setor Elétrico</title>" in web.get("/").text
    assert web.get("/js/app.js").status_code == 200 and web.get("/central/config.py").status_code == 404
    assert web.get("/mapa/relevo.webp").headers["content-type"] == "image/webp" and web.get("/mapa/linhas.json").json()["ufs"]
    assert web.get("/mapa/perto/10-10.webp").status_code == 200 and web.get("/mapa/perto/0-19.webp").status_code == 404


def test_abertura_vai_inteira_na_pagina():
    """Ela cobre o site: com o estilo ou a saída em outro arquivo, uma versão antiga dele, guardada no navegador, deixaria o site coberto."""
    cabeca, corpo = web.get("/").text.split("</head>")
    assert ".abertura {" in cabeca and ".abertura.pronta {" in cabeca and "(scripting: none)" in cabeca
    assert corpo.index('id="conteudo"') < corpo.index('id="abertura"') < corpo.index("getElementById('conteudo')") and "tela.remove()" in corpo


@pytest.mark.parametrize("corpo, esperado", [('{"fontes": []}', "central"), ('{"fontes": [], "copia": true}', "outro"), ("[1]", "outro"), ("<html>", "outro")])
def test_porta_ocupada(monkeypatch, corpo, esperado):
    import json
    import socket

    import requests

    class R:
        json = staticmethod(lambda: json.loads(corpo))

    monkeypatch.setattr(requests.Session, "get", lambda *a, **k: R)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        assert servidor._quem_usa(s.getsockname()[1]) == esperado
    assert servidor._quem_usa(1) is None
