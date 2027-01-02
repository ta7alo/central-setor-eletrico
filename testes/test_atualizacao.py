"""Rotina de atualização: uma por vez, uma fonte fora do ar não derruba as outras."""
import os
import time
from datetime import date, datetime, timedelta

import pytest

from central import atualizacao, config
from central.__main__ import FONTES
from central.deposito import Relatorio, anotar, salvar_json
from central.fontes import ccee, ons
from central.rede import registrar_pausa


def fonte_boa(avisar):
    return Relatorio("ons", novos=["a"])


def fonte_fora(avisar):
    raise RuntimeError("sem rede")


def test_falha_de_uma_fonte_nao_para_as_outras(monkeypatch):
    monkeypatch.setattr(atualizacao, "ETAPAS", ({"ons": fonte_boa, "aneel": fonte_fora}, {"ccee": lambda a: Relatorio("ccee", bloqueio="bloqueada")}))
    monkeypatch.setattr(atualizacao.catalogo, "atualizar_dicionarios", lambda: None)
    registrar_pausa("ons", 403, "bloqueado", -1)
    r = atualizacao.rodar(lambda m: None)
    assert r["aneel"].falhas[0][1] == "RuntimeError: sem rede" and r["ccee"].bloqueio
    assert not (config.ESTADO / "pausa_ons.json").exists()  # o ONS respondeu: o bloqueio vencido some
    f = {x["id"]: x for x in atualizacao.situacao()["fontes"]}
    assert f["ons"]["conferido"] and not f["aneel"]["conferido"] and not f["ccee"]["conferido"]
    assert atualizacao.progresso["rodando"] is False and not atualizacao.precisa(3)


def test_uma_atualizacao_por_vez():
    trava = config.ESTADO / "atualizando.trava"
    trava.touch()
    with pytest.raises(atualizacao.JaRodando):
        atualizacao.rodar(lambda m: None, ("noaa",))
    velho = time.time() - 7200
    os.utime(trava, (velho, velho))  # sobra de um computador desligado no meio
    with atualizacao._exclusivo():
        with pytest.raises(atualizacao.JaRodando):
            with atualizacao._exclusivo():
                pass
    assert not trava.exists()


def test_ccee_em_pausa_nao_chama_a_rede():
    registrar_pausa("ccee", 403, "bloqueado", 1)
    assert "pausa" in ccee.atualizar().bloqueio.casefold()


@pytest.mark.parametrize("idade, chamadas", [(1, 0), (7, 1)])
def test_catalogo_da_ccee_so_e_relido_depois_de_seis_horas(monkeypatch, idade, chamadas):
    salvar_json(config.ESTADO / "catalogo_ccee.json", {"obtido": (datetime.now() - timedelta(hours=idade)).isoformat(), "conjuntos": []})
    pedidos = []
    monkeypatch.setattr(ccee.catalogo, "atualizar", lambda fonte, cliente: pedidos.append(fonte))
    monkeypatch.setattr(ccee, "sincronizar", lambda *a, **k: Relatorio("ccee"))
    ccee.atualizar()
    assert len(pedidos) == chamadas


@pytest.mark.parametrize("hoje, recentes", [(date(2026, 12, 27), {"pld_horario_2027"}), (date(2027, 1, 3), {"pld_horario_2026", "pld_horario_2027"}), (date(2027, 2, 1), {"pld_horario_2027"})])
def test_em_janeiro_o_pld_do_ano_que_acabou_ainda_se_confere(hoje, recentes):
    salvar_json(config.ESTADO / "catalogo_ccee.json", {"obtido": "2026-12-27T00:00:00", "conjuntos": [
        {"id": "pld_horario", "titulo": "", "descricao": "", "tags": [], "modificado": "",
         "recursos": [{"id": str(a), "nome": f"PLD_HORARIO_{a}", "formato": "CSV", "url": f"https://x/{a}", "modificado": ""} for a in (2025, 2026, 2027)]}]})
    lista, avisos = ccee.remotos(hoje)
    assert {r.destino.split("/")[1].removesuffix(".parquet") for r in lista if r.recente} == recentes and len(lista) == 3
    assert avisos == [f"{c}: sem arquivos no catálogo" for c in ccee.CONJUNTOS if c != "pld_horario"]


def test_cvu_se_confere_uma_vez_por_dia():
    conjunto = "custo_variavel_unitario_conjuntural"
    salvar_json(config.ESTADO / "catalogo_ccee.json", {"obtido": "2026-12-27T00:00:00", "conjuntos": [
        {"id": conjunto, "titulo": "", "descricao": "", "tags": [], "modificado": "", "recursos": [{"id": str(a), "nome": f"{conjunto}_{a}", "formato": "CSV", "url": f"https://x/{a}", "modificado": ""} for a in (2026, 2027)]}]})
    recentes = lambda: {r.destino for r in ccee.remotos(date(2027, 2, 1))[0] if r.recente}
    destino = f"cvu_conjuntural/{conjunto}_2027.parquet"
    assert recentes() == {destino}
    anotar({destino: {"conferido": (datetime.now() - timedelta(hours=3)).isoformat()}})
    assert recentes() == set()
    anotar({destino: {"conferido": (datetime.now() - timedelta(hours=21)).isoformat()}})
    assert recentes() == {destino}


def _catalogo_ons(*urls):
    salvar_json(config.ESTADO / "catalogo_ons.json", {"obtido": "2026-01-01T00:00:00", "conjuntos": [
        {"id": "geracao-termica-despacho-2", "titulo": "", "descricao": "", "tags": [], "modificado": "",
         "recursos": [{"id": str(i), "nome": u, "formato": u.rsplit(".", 1)[1].upper(), "url": f"https://x/{u}", "modificado": ""} for i, u in enumerate(urls)]}]})


def test_arquivo_anual_e_mensal_nao_se_somam():
    _catalogo_ons("GERACAO_TERMICA_DESPACHO-2_2026_01.parquet", "GERACAO_TERMICA_DESPACHO-2_2026_01.csv", "GERACAO_TERMICA_DESPACHO-2_2026.parquet",
                  "GERACAO_TERMICA_DESPACHO-2_2020_01.parquet")
    lista, avisos = ons.remotos()
    assert [r.destino for r in lista] == ["despacho/2026_01.parquet"]
    assert any("ena-diario-por-subsistema" in a for a in avisos)  # conjunto que sumiu do portal vira aviso


def test_comando_conhece_todas_as_fontes():
    assert sorted(FONTES) == sorted(atualizacao.NOMES) == sorted(f for etapa in atualizacao.ETAPAS for f in etapa)
