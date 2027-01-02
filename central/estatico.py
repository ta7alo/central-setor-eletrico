"""Cópia de leitura: a mesma tela, com os dados gravados em arquivos.

É assim que o site se publica (.github/workflows/atualizar.yml), e serve também para uma intranet, sem Python.
Não leva a pasta externos/, que pode ter dado interno, nem o texto das falhas, que pode trazer endereço de rede e caminho de pasta.
O que o servidor consulta em banco aqui vai pronto, e o navegador filtra (web/js/consultas.js). Ficam fora os pesos próprios de
Anos de similaridade, a abertura de arquivos do catálogo e a exportação em Excel.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import traceback
from pathlib import Path

from . import campos, carga_prevista, cascatas, catalogo, chuva_observada, cvu, ena, ena_diaria, forma, gsf, indices, intercambio, liquida, mapas, operacao, painel, pld_estimado, pmo, previsao, programa, quinzena, radar, referencias, regulatorio, series, similaridade, sobra, temperatura, vento
from .atualizacao import situacao
from .fontes import campos as fonte_campos
from .fontes import merge
from .fontes import temperatura as fonte
from .fontes import vento as fonte_vento
from .servidor import WEB, _conjunto, _lista_catalogo, texto_json

MARCA = ".copia-da-central"
DIAS_FINOS = 366    # séries horárias e semi-horárias: só o fim, para a cópia continuar leve
JANELAS = (3, 6, 12, 24)  # meses comparados que a página Anos de similaridade oferece
FORA = {"reservatorio.diario", "ena.usina"}  # fora do explorador, por serem grandes demais; Hidrologia mostra cada reservatório, e ENA, cada usina
ESSENCIAIS = ("resumo", "series", "referencias")  # sem estas a cópia não sai: melhor o site de duas horas atrás do que um quebrado
LICENCAS = """Os arquivos desta pasta foram calculados a partir de dados abertos.

decisoes, tarifas, expansao, leiloes e serie/bandeira.mensal vêm dos dados abertos da ANEEL (https://dadosabertos.aneel.gov.br),
disponíveis sob a Open Database License (ODbL): https://opendatacommons.org/licenses/odbl/1-0/. carga-liquida-prevista, pld-estimado e
pronto/vento_* usam a posição e a potência dos parques eólicos do cadastro dela. Todos estes arquivos seguem a mesma licença.

temperatura, carga-prevista, carga-liquida-prevista, pld-estimado, pronto/temperatura_ecmwf e serie/temperatura.* usam as áreas de carga, a carga e a temperatura do PrevCarga (https://github.com/ONSBR/prevcarga),
Copyright 2026 Operador Nacional do Sistema Elétrico - ONS, Apache License 2.0 (https://www.apache.org/licenses/LICENSE-2.0), modificadas pela central.

carga-liquida-prevista, pld-estimado e intercambio usam também o deck do DESSEM, do Acervo da CCEE (https://www.ccee.org.br/web/guest/acervo-ccee), quando o campo "deck" deles está preenchido:
ele traz a data do deck, a hora em que o modelo rodou e a hora da leitura. Em intercambio, vêm dele todos os limites; "limite_de" diz de que deck é o de cada dia. O deck não é dado aberto. O que vem dele segue o termo de uso do site da CCEE
(https://www.ccee.org.br/web/guest/termos-de-uso), que só permite reproduzir sem fim lucrativo e com a fonte, a data e a hora.

cvu-previsto e cvu-arquivos, este com os valores previstos no formato dos arquivos da CCEE, usam os arquivos de CVU da CCEE (https://dadosabertos.ccee.org.br), de onde saem os índices implícitos, e preços abertos: EIA e BLS, do governo dos Estados Unidos, de domínio público; GNL da ACER
(https://aegis.acer.europa.eu/terminal), reprodução livre com a fonte; óleo combustível do boletim semanal da Comissão Europeia e carvão do Banco Mundial, Creative Commons Atribuição 4.0; dólar, euro e IPCA do Banco Central do Brasil.

A pasta mapa/ traz o relevo do ETOPO 2022 (NOAA) e os rios e lagos do Natural Earth, reduzidos pela central. Os dois são de domínio público. Nela, satelite.webp e perto/ são a imagem do Sentinel-2:
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, Creative Commons Atribuição 4.0 (https://creativecommons.org/licenses/by/4.0/).
A central reduziu, clareou e sombreou a imagem, pintou as represas e completou a água da costa, onde a imagem acaba. bacias.json vem das bacias hidrográficas do IBGE, de 2021, simplificadas; a divisa entre o Paranaíba e o Paraná é cálculo da central.

chuva-observada, mapa/chuva-observada e serie/chuva.merge usam o MERGE, do INPE/CPTEC (https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM), Creative Commons Atribuição 4.0
(https://creativecommons.org/licenses/by/4.0/), como informa o catálogo do INPE (https://data.inpe.br/bdc/stac/v1/collections/prec_merge_daily-1), modificado pela central: somas por período, médias por bacia e
em células maiores e, no último dia, seis horas do GFS (NOAA) no lugar das que ainda não saíram. Referência: Rozante e outros (2010), https://doi.org/10.1175/2010WAF2222325.1.

campos, mapa/campos-* e pronto/campos_* vêm das rodadas das 00Z do GFS, da NOAA, de domínio público, e do ECMWF: Copyright © European Centre for Medium-Range Weather Forecasts (ECMWF), www.ecmwf.int,
Creative Commons Atribuição 4.0 (https://creativecommons.org/licenses/by/4.0/). O ECMWF não responde por erro ou omissão nos dados. A central recortou a área, juntou em células maiores, tirou médias e somas e achou os
sistemas do tempo por regra. mapa/america, a costa e as fronteiras dos países, é do Natural Earth, de domínio público, reduzido pela central.

Os demais vêm de ONS e CCEE (Creative Commons Atribuição), NOAA (domínio público), ECMWF, Copernicus, CHIRPS e UNIFEI.
Os créditos completos estão na página Fontes.
"""


def _codigo() -> str | None:
    """Endereço do repositório, quando é o GitHub que gera o site. Em cópia feita à mão não há de onde vir atualização."""
    r = os.environ.get("GITHUB_REPOSITORY")
    return f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{r}" if r else None


def _tela() -> str:
    """Muda quando o código da tela muda: a página aberta há dias sabe que precisa recarregar."""
    return hashlib.sha1(b"".join(a.read_bytes() for a in sorted(WEB.rglob("*")) if a.is_file())).hexdigest()[:12]


def _situacao() -> dict:
    s = situacao()
    s["series"] = [i for i in s["series"] if not i["id"].startswith("ext.")]
    s["erros"] = {k: v if v.startswith("sem dados") else "ficou com os dados anteriores" for k, v in s["erros"].items() if not k.startswith("externos/")}
    s["progresso"], s["copia"] = {"rodando": False, "mensagem": "", "desde": None}, True
    s["fontes"] = [{**{k: f.get(k) for k in ("id", "nome", "opcional", "conferido", "novidade", "portal", "conjuntos")},
                    "falhas": [nome for nome, _ in f.get("falhas") or []], "bloqueio": "Acesso recusado pelo portal" if f["pausa"] or f.get("bloqueio") else None}
                   for f in s["fontes"]]
    return s | {"segundos": int(time.time()), "codigo": _codigo(), "tela": _tela()}


def rotas_aneel() -> dict[str, object]:
    """Decisões por ano e tarifas vigentes por distribuidora. O que a ANEEL ainda não respondeu fica fora."""
    def lista(filtros, campo: str) -> list:
        try:
            return filtros()[campo]
        except FileNotFoundError:
            return []

    saida = {f"decisoes/{ano}": lambda ano=ano: regulatorio.decisoes_do_ano(ano) for ano in lista(regulatorio.filtros_decisoes, "anos")}
    for agente in lista(regulatorio.filtros_tarifas, "agentes"):
        if (nome := f"tarifas/{series.fatia(agente)}") in saida:
            raise ValueError(f"duas distribuidoras dariam o mesmo arquivo: {nome}")
        saida[nome] = lambda agente=agente: regulatorio.tarifas(agente, base="")
    return saida


def rotas_ena() -> dict[str, object]:
    """A série de cada submercado, bacia e usina. Se a conta falhar, estas ficam fora, e a rota `ena` diz por quê: o site sai sem a página, e não sem nada."""
    try:
        return {f"ena-local/{l['id']}": lambda id=l["id"]: ena.local(id) for l in ena.resumo()["locais"]}
    except Exception:
        return {}


def rotas_cascatas() -> dict[str, object]:
    """Um arquivo por diagrama; se a conta falhar, ficam fora como os da ENA."""
    try:
        return {f"cascata/{d['id']}": lambda id=d["id"]: cascatas.diagrama(id) for d in cascatas.resumo()["diagramas"]}
    except Exception:
        return {}


def rotas() -> dict[str, object]:
    """Caminho em dados/ -> função que devolve o conteúdo."""
    # "ext." é o prefixo de tudo que vem de externos/.
    publicas = [s for s in series.descrever() if not s["id"].startswith("ext.")]
    saida: dict[str, object] = {
        "situacao": _situacao, "resumo": painel.resumo, "reservatorios": painel.reservatorios, "merito": painel.merito,
        "series": lambda: [s for s in publicas if s["id"] not in FORA],
        "radar": radar.resumo, "ena": ena.resumo, "ena-bacias": ena_diaria.resumo, "programa": programa.resumo, "carga-prevista": carga_prevista.resumo, "carga-liquida-prevista": liquida.prevista, "pld-estimado": pld_estimado.resumo, "cvu-previsto": cvu.resumo, "cvu-arquivos": cvu.para_baixar, "sobra": sobra.resumo, "forma": forma.resumo, "pmo": pmo.resumo, "gsf": gsf.resumo,
        "clima": indices.resumo, "previsao": previsao.resumo, "quinzena": quinzena.resumo, "chuva-observada": chuva_observada.resumo, "campos": campos.resumo, "temperatura": temperatura.resumo, "temperatura-meses": temperatura.meses, "referencias": referencias.referencias, **{f"mapa/{k}": f for k, f in mapas.MAPAS.items()},
        "expansao": regulatorio.expansao, "leiloes": regulatorio.leiloes, "limites": regulatorio.limites_pld,
        "decisoes-filtros": regulatorio.filtros_decisoes, "tarifas-filtros": regulatorio.filtros_tarifas,
        "catalogo": _lista_catalogo, **rotas_aneel(), **rotas_ena(),
        "operacao": operacao.resumo, "intercambio": intercambio.resumo, "cascatas": cascatas.resumo, "usinas": cascatas.mapa, **rotas_cascatas(),
    }
    for receita in similaridade.RECEITAS:
        for meses in JANELAS:
            nome = f"similares/{receita}" + ("" if meses == similaridade.MESES else f"-{meses}")
            saida[nome] = lambda receita=receita, meses=meses: similaridade.calcular(meses, receita=receita, externos=False)
    for dim in ("SIN", *series.SUBSISTEMAS):
        saida[f"perfil/{series.fatia(dim)}"] = lambda dim=dim: painel.perfil(dim)
        saida[f"carga-liquida/{series.fatia(dim)}"] = lambda dim=dim: liquida.medida(dim)
    for s in publicas:
        if s["id"] in FORA:
            continue
        qual = f"{DIAS_FINOS}d" if s["frequencia"] in "HT" else "tudo"
        for dim in s["dims"]:
            saida[f"serie/{s['id']}/{series.fatia(dim)}"] = lambda id=s["id"], dim=dim, qual=qual: series.periodo(id, dim, qual)
    for r in painel.reservatorios()["itens"]:
        saida[f"serie/reservatorio.diario/{series.fatia(r['nome'])}"] = lambda dim=r["nome"]: _reservatorio(dim)
    for f in catalogo.PORTAIS:
        saida[f"conjunto/{f}"] = lambda f=f: {
            c["id"]: {k: v for k, v in _conjunto(f, c["id"]).items() if k != "tags"} for c in catalogo.carregar(f)["conjuntos"]
        }
    return saida


def _reservatorio(dim: str) -> dict:
    """Só o que a página de hidrologia mostra."""
    d = series.periodo("reservatorio.diario", dim)
    return {**d, "campos": {k: d["campos"][k] for k in ("volume", "afluente", "defluente")}}


def exportar(pasta: str, aviso=print) -> Path:
    destino = Path(pasta).resolve()
    if destino.exists() and any(destino.iterdir()) and not (destino / MARCA).exists():
        raise SystemExit(f"A pasta {destino} não está vazia e não é uma cópia da central. Escolha outra.")
    if destino == WEB or WEB in destino.parents or destino in WEB.parents:
        raise SystemExit("Escolha uma pasta fora do projeto da central.")
    destino.mkdir(parents=True, exist_ok=True)
    (destino / MARCA).write_text("Gerada por: central.bat exportar\n", "utf-8")
    for parte in ("js", "mapa", "dados"):  # só o que esta rotina gravou antes
        shutil.rmtree(destino / parte, ignore_errors=True)
    for parte in ("js", "mapa"):
        shutil.copytree(WEB / parte, destino / parte)
    shutil.copy2(WEB / "estilo.css", destino / "estilo.css")
    html = (WEB / "index.html").read_text("utf-8").replace('<html lang="pt-BR">', '<html lang="pt-BR" data-modo="estatico">')
    if 'data-modo="estatico"' not in html:
        raise RuntimeError("web/index.html mudou: não achei onde marcar o modo de leitura")
    (destino / "index.html").write_text(html, "utf-8", newline="\n")

    todas, fora, total = rotas(), [], 0
    todas["situacao"] = lambda s=todas.pop("situacao"): s() | {"fora": fora}  # por último, para dizer o que faltou
    for i, (caminho, produzir) in enumerate(todas.items(), 1):
        alvo = destino / "dados" / f"{caminho}.json"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        try:
            corpo = texto_json(produzir())
        except Exception as e:  # fonte que ainda não respondeu ou conta que falhou: a cópia sai sem esta parte, e o vigia avisa
            if caminho in (*ESSENCIAIS, "situacao"):
                raise
            aviso(f"Fora da cópia: {caminho}. {e}")
            if not isinstance(e, (FileNotFoundError, ValueError)):
                traceback.print_exc()
            fora.append(caminho)
            continue
        json.loads(corpo)
        alvo.write_bytes(corpo)
        total += len(corpo)
        if i % 50 == 0:
            aviso(f"{i} de {len(todas)} arquivos")
    (destino / "dados" / "LICENCAS.txt").write_text(LICENCAS, "utf-8", newline="\n")
    for r in fonte.guardadas("ecmwf")[-fonte.GUARDAR:]:  # a versão local lê daqui o que custa 800 MB para calcular
        pronta = destino / "dados" / "pronto" / "temperatura_ecmwf" / f"{r}.npz"
        pronta.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fonte.pasta("ecmwf") / pronta.name, pronta)
    for a in merge.somas_guardadas():  # e daqui a chuva que o ECMWF previu para os últimos dias: outros 200 MB, em arquivos de uns 15 kB
        pronta = destino / "dados" / "pronto" / "chuva_ecmwf" / a.name
        pronta.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a, pronta)
    for m in vento.MODELOS:
        if fonte_vento.arquivo(m).exists():
            (destino / "dados" / "pronto").mkdir(parents=True, exist_ok=True)
            shutil.copy2(fonte_vento.arquivo(m), destino / "dados" / "pronto" / f"vento_{m}.npz")
    for m in fonte_campos.MODELOS:  # os campos da rodada mais nova, já recortados: 5,5 MB no lugar dos 350 do ECMWF
        for r in fonte_campos.guardadas(m)[-1:]:
            pronta = destino / "dados" / "pronto" / f"campos_{m}" / f"{r}.npz"
            pronta.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fonte_campos.pasta(m) / pronta.name, pronta)
    ena_diaria.publicar(destino / "dados" / "pronto" / "ena_versoes.csv")
    aviso(f"Cópia pronta em {destino}: {len(todas) - len(fora)} arquivos de dados, {total / 1e6:.0f} MB.")
    aviso("Publique a pasta em um servidor de páginas. Aberto direto do disco, o navegador bloqueia a leitura dos dados.")
    return destino
