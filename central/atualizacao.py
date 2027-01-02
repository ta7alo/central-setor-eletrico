"""Rotina de atualização: baixa o que mudou, remonta as séries e registra a situação."""
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from . import campos, catalogo, chuva_mensal, config, cvu, ena_diaria, externos, pld_estimado, pmo, previsao, quinzena, regulatorio, series
from .deposito import Relatorio, ler_json, manifesto, salvar_json
from .fontes import acervo, aneel, campos as fonte_campos, carga, ccee, chuva, clima, combustiveis, merge, monitor, ons, temperatura, vento
from .rede import FalhaRede, esquecer, pausa
from .temperatura import derivar as derivar_temperatura

# De quem é cada arquivo, pelo endereço. Vale o primeiro que casar: as chuvas da NOAA vêm antes do endereço geral dela, e o Acervo, antes do da CCEE.
_ENDERECO = {"ons": ("ons-aws-prod", "apicarga.ons"), "acervo": ("www.ccee.org.br",), "ccee": ("ccee.org.br",), "aneel": ("aneel.gov.br",), "gefs": ("noaa-gefs-pds", "noaa-gfs-bdp-pds"), "cpc": ("CPC_UNI_PRCP",), "merge": ("ftp.cptec.inpe.br",), "metar": ("aviationweather.gov",),
             "ecmwf": ("ecmwf-open-data", "data.ecmwf.int"), "chirps": ("data.chc.ucsb.edu",), "noaa": ("noaa.gov",), "monitor": (monitor.endereco(), "unifei.edu.br"),
             "combustiveis": ("www.eia.gov", "acer.europa.eu", "energy.ec.europa.eu", "worldbank.org", "api.bcb.gov.br", "api.bls.gov")}
NOMES = {"ons": "ONS", "ccee": "CCEE", "acervo": "CCEE, deck do DESSEM", "aneel": "ANEEL", "noaa": "NOAA, índices", "gefs": "NOAA, previsões GEFS e GFS", "cpc": "NOAA, chuva por dia", "metar": "NOAA, aeroportos", "ecmwf": "ECMWF",
         "merge": "INPE, chuva do MERGE", "chirps": "CHIRPS, chuva por mês", "monitor": "Monitor de teleconexões",
         "combustiveis": "Preços de combustível e câmbio"}
_PORTAL = {"gefs": "https://registry.opendata.aws/noaa-gefs", "metar": "https://aviationweather.gov", "cpc": "https://psl.noaa.gov/data/gridded/data.cpc.globalprecip.html",
           "ecmwf": "https://www.ecmwf.int/en/forecasts/datasets/open-data", "merge": merge.BASE, "chirps": "https://www.chc.ucsb.edu/data/chirps3", "acervo": acervo.PAGINA, "combustiveis": "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm"}
OPCIONAIS = ("acervo",)  # sem elas a central faz a conta sozinha: a vigia do site não cobra a que nunca respondeu

def _ons(aviso) -> Relatorio:
    rel = carga.atualizar(aviso).juntar(ons.atualizar(aviso))
    ena_diaria.do_site()  # as versões da ENA que passaram com a central fechada
    return rel


# As demoradas ficam por último, para não atrasar o resto: a CCEE atende uma chamada por vez, com espera, e a rodada do ECMWF leva uns três minutos.
ETAPAS = (
    {"ons": _ons, "aneel": aneel.atualizar, "noaa": clima.atualizar, "monitor": monitor.atualizar, "combustiveis": combustiveis.atualizar,
     "gefs": lambda aviso: chuva.gefs(aviso).juntar(temperatura.gefs(aviso)).juntar(vento.atualizar("gefs", aviso)).juntar(fonte_campos.atualizar("gfs", aviso)), "cpc": chuva.observada, "merge": merge.atualizar, "metar": temperatura.observada, "chirps": chuva.mensal},
    {"ccee": ccee.atualizar, "ecmwf": lambda aviso: chuva.ecmwf(aviso).juntar(merge.ecmwf(aviso)).juntar(temperatura.ecmwf(aviso)).juntar(vento.atualizar("ecmwf", aviso)).juntar(fonte_campos.atualizar("ecmwf", aviso))},
    {"acervo": acervo.atualizar},  # sozinho: o site da CCEE e o portal de dados abertos dela não recebem chamada ao mesmo tempo
)

# Dias até a série ser considerada atrasada, pela frequência. Os índices mensais trazem a data do dia 1º do mês e saem
# no mês seguinte; RONI e ONI, no mês central do trimestre; o Atlântico leva mais um mês. As séries previstas terminam no futuro:
# prazo negativo é quanto falta para o fim quando já devia ter saído rodada nova.
_PRAZO = {"D": 4, "H": 4, "T": 4, "S": 9, "M": 45}
_PRAZO_SERIE = {"clima.roni": 105, "clima.oni": 105, "clima.nino": 80, "clima.soi": 80, "clima.pdo": 80, "clima.aao": 80,
                "clima.atlantico": 125, "clima.nino_semanal": 19, "clima.nino_longo": 80, "clima.mar": 80, "clima.padroes": 80, "clima.qbo": 80, "chuva.bacia": 80,
                "clima.atlantico_sul": 110, "clima.anticiclone": 125, "chuva.prevista": -185, "clima.nino_previsto": -185, "chuva.gefs": -12, "temperatura.prevista": -12,
                "carga.programada": 2, "programa.diario": 2, "sobra.cortes": 6, "sobra.vertida": 7, "gsf.mensal": 125}  # o GSF de janeiro espera a CCEE publicar a garantia física do ano, em fevereiro

progresso: dict = {"rodando": False, "mensagem": "", "desde": None}
_so_uma = threading.Lock()


class JaRodando(RuntimeError):
    pass


@contextmanager
def _exclusivo():
    """Uma atualização por vez, mesmo entre processos (servidor e linha de comando)."""
    trava = config.ESTADO / "atualizando.trava"
    if not _so_uma.acquire(blocking=False):
        raise JaRodando("já existe uma atualização em andamento")
    try:
        if trava.exists() and time.time() - trava.stat().st_mtime > 3600:
            trava.unlink(missing_ok=True)  # sobrou de um processo interrompido
        try:
            os.close(os.open(trava, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            raise JaRodando("outro processo está atualizando os dados") from None
        try:
            yield
        finally:
            trava.unlink(missing_ok=True)
    finally:
        _so_uma.release()


def _desligada(fonte: str) -> bool:
    return fonte == "ecmwf" and not config.CFG["previsao"]["ecmwf"] or fonte == "acervo" and not acervo.ligado()


def _guarda():
    return config.ESTADO / "situacao.json"


def _anotar_fonte(fonte: str, rel: Relatorio, inicio: float) -> None:
    s = ler_json(_guarda(), {}) or {}
    agora = datetime.now().isoformat(timespec="seconds")
    antes = s.setdefault("fontes", {}).get(fonte, {})
    s["fontes"][fonte] = {
        # Bloqueio ou falha geral não conta como conferência feita.
        "conferido": antes.get("conferido") if rel.bloqueio or (rel.falhas and not rel.iguais and not rel.novos) else agora,
        "tentativa": agora,
        "segundos": round(time.time() - inicio, 1), "novos": len(rel.novos), "iguais": rel.iguais,
        "falhas": rel.falhas[:30], "bloqueio": rel.bloqueio,
    }
    salvar_json(_guarda(), s)


def montar(aviso=lambda _: None) -> dict[str, str]:
    """Reconstrói séries e tabelas a partir dos arquivos locais, sem acessar a rede."""
    erros = {**chuva_mensal.derivar(aviso), **previsao.derivar(aviso), **quinzena.derivar(aviso), **derivar_temperatura(aviso), **campos.derivar(aviso), **pmo.derivar(aviso), **series.construir(aviso), **regulatorio.construir(aviso)}
    erros |= {**pld_estimado.derivar(aviso), **ena_diaria.derivar(aviso), **cvu.derivar(aviso)}  # usam as séries que acabaram de sair
    erros |= {f"externos/{k}": v for k, v in externos.importar().items()}
    s = ler_json(_guarda(), {}) or {}
    s["erros"] = erros
    s["montado"] = datetime.now().isoformat(timespec="seconds")
    salvar_json(_guarda(), s)
    return erros


def rodar(aviso=print, fontes: tuple[str, ...] | None = None) -> dict[str, Relatorio]:
    config.preparar_pastas()

    def avisar(m: str) -> None:
        progresso["mensagem"] = m
        aviso(m)

    saida: dict[str, Relatorio] = {}
    with _exclusivo():
        progresso.update(rodando=True, mensagem="Começando", desde=datetime.now().isoformat(timespec="seconds"))
        try:
            for etapa in ETAPAS:
                alvo = {k: f for k, f in etapa.items() if (not fontes or k in fontes) and not _desligada(k)}
                if not alvo:
                    continue

                def uma(item):
                    fonte, f = item
                    t = time.time()
                    try:
                        rel = f(avisar)
                    except Exception as e:  # uma fonte fora do ar não impede as outras
                        texto = str(e) if isinstance(e, FalhaRede) else f"{type(e).__name__}: {e}"
                        rel = Relatorio(fonte, falhas=[("todos", texto[:300])])
                    return fonte, rel, t

                with ThreadPoolExecutor(len(alvo)) as ex:
                    for fonte, rel, t in ex.map(uma, alvo.items()):
                        saida[fonte] = rel
                        _anotar_fonte(fonte, rel, t)
                        if not rel.bloqueio and not rel.falhas:
                            esquecer(fonte)
                if any(saida[k].novos for k in alvo) or "ons" in alvo:
                    montar(avisar)
            if "ons" in saida and not (config.ESTADO / "dicionarios_ons.json").exists():
                avisar("ONS: descrições das colunas")
                catalogo.atualizar_dicionarios()
        finally:
            progresso.update(rodando=False, mensagem="", desde=None)
    return saida


def situacao() -> dict:
    """O que a tela de fontes mostra."""
    s = ler_json(_guarda(), {}) or {}
    baixados: dict[str, str] = {}
    for m in manifesto().values():
        fonte = next((f for f, trechos in _ENDERECO.items() if any(t in m.get("url", "") for t in trechos)), None)
        if fonte and m.get("baixado", "") > baixados.get(fonte, ""):
            baixados[fonte] = m["baixado"]
    fontes = []
    for id, nome in NOMES.items():
        if _desligada(id):
            continue
        f = {"id": id, "nome": nome, "opcional": id in OPCIONAIS, "portal": _PORTAL.get(id), **s.get("fontes", {}).get(id, {}), "pausa": pausa(id)}
        f["novidade"] = baixados.get(id)
        if id in catalogo.PORTAIS:
            c = catalogo.carregar(id)
            f |= {"portal": catalogo.PORTAIS[id], "conjuntos": len(c["conjuntos"]), "catalogo": c["obtido"]}
        if id == "monitor" and monitor.endereco().startswith("http"):
            f["portal"] = monitor.endereco().removesuffix("/data")
        fontes.append(f)
    hoje = date.today()
    itens = []
    for d in series.descrever():
        fim = date.fromisoformat(d["fim"][:10])
        prazo = _PRAZO_SERIE.get(d["id"], _PRAZO.get(d["frequencia"], 45))
        atraso = max(0, (hoje - fim).days - prazo) if d["fonte"] != "Interno" else 0  # dias além do prazo
        itens.append({
            "id": d["id"], "nome": d["nome"], "fonte": d["fonte"], "inicio": d["inicio"], "fim": d["fim"],
            "linhas": d["linhas"], "atrasada": atraso > 0, "atraso": atraso,
        })
    return {
        "agora": datetime.now().isoformat(timespec="seconds"), "fontes": fontes, "series": itens,
        "erros": s.get("erros", {}), "montado": s.get("montado"), "progresso": dict(progresso),
    }


def precisa(horas: float) -> bool:
    """Passou o intervalo desde a última conferência do ONS?"""
    f = ((ler_json(_guarda(), {}) or {}).get("fontes") or {}).get("ons", {})
    ultima = f.get("conferido")
    return not ultima or datetime.now() - datetime.fromisoformat(ultima) > timedelta(hours=horas)
