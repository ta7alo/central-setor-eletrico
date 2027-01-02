"""De quando é cada produto: a rodada do modelo ou até onde vai o dado, e a hora em que a central leu o arquivo.

A tela carimba todo gráfico, mapa e tabela com isto. Cada produto diz a chave; o texto se forma em web/js/nucleo.js.
Rodada diária leva a data e a hora do modelo (00Z). A sazonal sai uma vez por mês e leva o mês, como a edição do PMO.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from . import cascatas, catalogo, config, cvu, dessem, grades, intercambio, regulatorio, series, temperatura
from .deposito import brutos, con, ler_json, ler_parquet, manifesto
from .fontes import acervo, chuva
from .fontes import temperatura as fonte
from .fontes import vento

BRASILIA = timezone(timedelta(hours=-3))
# O que cada carimbo diz além da fonte: pela série ou, na falta, pelo começo do nome dela.
PRODUTOS = {"cmo.semanal": "CMO do DECOMP", "cmo": "CMO do DESSEM", "pld": "PLD", "cvu": "CVU", "despacho": "despacho térmico", "ena": "ENA", "ena.usina": "ENA por usina", "ear": "EAR", "reservatorio": "reservatórios", "carga": "carga", "carga.programada": "carga programada e verificada",
            "programa": "programa do dia", "sobra.cortes": "corte de eólica e solar", "sobra.vertida": "energia vertida", "gsf": "geração do MRE, com a garantia física da CCEE", "pmo": "simulação do PMO",
            "demanda": "demanda", "balanco": "balanço de energia", "intercambio": "intercâmbio", "bandeira": "bandeiras", "clima.roni": "RONI", "clima.oni": "ONI", "clima.nino_semanal": "Niño por semana", "chuva.observada": "pluviômetros", "chuva.merge": "MERGE"}
_ANEEL = {"decisoes": "decisões", "expansao": "expansão", "liberacoes": "liberações", "leiloes_geracao": "leilões de geração", "leiloes_transmissao": "leilões de transmissão", "tarifas": "tarifas"}
NOMES = {"Monitor": "Monitor de teleconexões", "CHC/UCSB": "CHIRPS v3"}


def _lidos() -> dict[str, str]:
    """pasta de bruto/ -> quando a central baixou o arquivo mais novo dela."""
    saida: dict[str, str] = {}
    for destino, r in manifesto().items():
        pasta = destino.split("/")[0]
        saida[pasta] = max(saida.get(pasta, ""), r.get("baixado", ""))
    return saida


def _do_disco(pasta: str) -> str | None:
    """Para o que não passa pelo manifesto: a hora do arquivo mais novo."""
    horas = [a.stat().st_mtime for a in (config.BRUTO / pasta).glob("*") if a.is_file()]
    return datetime.fromtimestamp(max(horas)).isoformat(timespec="seconds") if horas else None


def _das_series(lidos: dict[str, str]) -> dict[str, dict]:
    quais, saida = series.registro(), {}
    for d in series.descrever():
        s = quais[d["id"]]
        horas = [h for o in s.origem if (h := lidos.get(o) or _do_disco(o))]
        produto = PRODUTOS.get(s.id) or PRODUTOS.get(s.id.split(".")[0])
        saida[s.id] = {"nome": NOMES.get(s.fonte, s.fonte) + (f", {produto}" if produto else ""), "ate": d["fim"][:7] if s.frequencia == "M" else d["fim"], "lido": max(horas, default=None)}
    return saida


def _das_rodadas(lidos: dict[str, str]) -> dict[str, dict]:
    """As previsões de 15 dias, sempre das 00Z."""
    saida = {}
    for produto, tem, pasta in (("chuva", chuva.guardadas, "chuva_"), ("temperatura", fonte.guardadas, "temperatura_"), ("vento", vento.guardadas, "vento_")):
        for m, nome in (("gefs", "GEFS"), ("ecmwf", "ECMWF")):
            if r := tem(m):
                saida[f"{produto}.{m}"] = {"nome": nome, "rodada": f"{r[-1]}T00:00Z", "lido": lidos.get(pasta + m) or _do_disco(pasta + m)}
    for m in ("gefs", "ecmwf"):  # da mesma rodada, o vento e a temperatura levam um carimbo só; de rodadas diferentes, cada um diz o que é
        do_vento, da_temperatura = saida.get(f"vento.{m}"), saida.get(f"temperatura.{m}")
        if do_vento and da_temperatura and do_vento["rodada"] != da_temperatura["rodada"]:
            do_vento["nome"] += ", vento"
            da_temperatura["nome"] += ", temperatura"
    return saida


def _do_monitor(lidos: dict[str, str]) -> dict[str, dict]:
    """As rodadas sazonais, e o que o monitor traz pronto. `lido`: quando ele se atualizou."""
    if not (g := grades.abrir()):
        return {}
    pronto = datetime.strptime(g.indices["meta"]["generated"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc).astimezone(BRASILIA).replace(tzinfo=None).isoformat(timespec="seconds")
    saida = {c: {"nome": nome, "rodada": r, "lido": pronto} for c, nome in (("nmme", "NMME"), ("europeus", "Copernicus C3S")) if (r := g.rodada(c))}
    saida["mar"] = {"nome": "ERSST v5", "ate": str(g.mar_recente.meses[-1]), "lido": pronto}
    if a := (g.indices.get("gefs") or {}).get("aao"):
        saida["aao"] = {"nome": "GEFS, índice da NOAA", "rodada": a["init"][:10], "lido": pronto}  # a NOAA publica só a data da rodada
    if j := g.indices.get("mjo"):
        saida["mjo"] = {"nome": "ROMI", "ate": j["dates"][-1], "lido": pronto}
    return saida


def _das_tabelas(lidos: dict[str, str]) -> dict[str, dict]:
    saida = {f"aneel.{nome}": {"nome": f"ANEEL, {_ANEEL[nome]}", "lido": lidos.get(origem)} for nome, (origem, _) in regulatorio.TABELAS.items() if regulatorio.arquivo(nome).exists()}
    for nome in ("cvu", "despacho", "hidro"):
        if h := lidos.get(nome):
            saida[f"ons.{nome}"] = {"nome": "ONS", "lido": h}
    if brutos("pmo"):
        with con() as c:
            saida["ons.pmo"] = {"nome": "ONS, simulação do PMO", "edicao": c.execute(f"select max(pmo) from {ler_parquet(brutos('pmo'))}").fetchone()[0], "lido": lidos.get("pmo")}
    if r := ler_json(cvu.ARQUIVO):
        for nome, pasta, campo in (("conjuntural", "cvu_conjuntural", "pmo"), ("revisado", "cvu_revisado", "revisado"), ("estrutural", "cvu_estrutural", "estrutural")):
            saida[f"cvu.{nome}"] = {"nome": f"CCEE, CVU {nome}", "edicao": r[campo], "lido": lidos.get(pasta)}
        saida["cvu.precos"] = {"nome": "EIA, ACER, Comissão Europeia e Banco Mundial", "ate": min(i["ate"] for i in r["indices"] if len(i["ate"]) == 10), "lido": lidos.get("cvu_indices")}  # até onde vão todos os preços diários
        saida["cvu.dolar"] = {"nome": "PTAX, Banco Central", "ate": r["dolar"]["ate"]}
        saida["cvu.projecao"] = {"nome": "EIA, projeção do Henry Hub", "edicao": r["edicao"], "lido": lidos.get("steo")}
    if limites := regulatorio.limites_pld():
        saida["limites"] = {"nome": "ANEEL, despacho", "ate": max(l["publicacao"] for l in limites)}
    for f in catalogo.PORTAIS:
        if h := catalogo.carregar(f)["obtido"]:
            saida[f"catalogo.{f}"] = {"nome": f"Catálogo {'da' if f != 'ons' else 'do'} {f.upper()}", "lido": h}
    return saida


def _da_operacao(lidos: dict[str, str]) -> dict[str, dict]:
    """As vazões das usinas, que fecham por dia e chegam por hora, a geração de cada uma e o deck de onde vêm os limites de intercâmbio."""
    saida = {}
    if brutos("hidro"):
        saida["usinas.dia"] = {"nome": "ONS, vazões das usinas", "ate": cascatas.diarias()["quando"].max().date().isoformat(), "lido": lidos.get("hidro")}
        if (h := cascatas.horarias()) is not None:
            saida["usinas.hora"] = {"nome": "ONS, vazões por hora", "ate": h["quando"].max().isoformat(), "lido": lidos.get("hidro_hora")}
        saida["usinas.geracao"] = {"nome": "ONS, geração por usina", "ate": cascatas.energia_ate(), "lido": lidos.get("vertida")}
    if (decks := intercambio.guardados()) and acervo.arquivo(decks[-1]).exists():
        saida["dessem.limites"] = {"nome": "Deck do DESSEM, CCEE", "deck": dessem.ler(decks[-1]).carimbo()}
    return saida


def _sem_derrubar(parte, lidos: dict[str, str]) -> dict[str, dict]:
    """As datas saem em todas as páginas: um arquivo novo do ONS fora do padrão tira as da operação, e não o site inteiro. A página dele mostra o erro."""
    try:
        return parte(lidos)
    except Exception as e:
        print(f"Sem as datas da operação do sistema: {type(e).__name__}: {e}", file=sys.stderr)
        return {}


def referencias() -> dict[str, dict]:
    lidos = _lidos()
    saida = {**_das_series(lidos), **_das_rodadas(lidos), **_do_monitor(lidos), **_das_tabelas(lidos), **_sem_derrubar(_da_operacao, lidos)}
    if len(med := temperatura.medida(f"{date.today() - timedelta(days=60)}")["media"]["SIN"].dropna()):
        saida["temperatura.aeroportos"] = {"nome": "Aeroportos (METAR)", "ate": pd.Timestamp(med.index[-1]).date().isoformat(), "lido": lidos.get("metar") or _do_disco("metar")}
        saida["temperatura.medida"] = saida["temperatura.aeroportos"]
    return {k: {c: v for c, v in r.items() if v} for k, r in saida.items() if not k.startswith("ext.")}
