"""Servidor da central: páginas estáticas e dados em JSON.

As rotas em /dados/ têm só caminho, sem parâmetros. Assim a cópia estática
(`central.bat exportar`) grava cada rota como arquivo e a mesma página funciona.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import socket
import threading
import time
import webbrowser
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import requests
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__, atualizacao, campos, carga_prevista, cascatas, catalogo, chuva_observada, config, consulta, cvu, ena, ena_diaria, forma, gsf, indices, intercambio, liquida, mapas, operacao, painel, pld_estimado, pmo, previsao, programa, quinzena, radar, referencias, regulatorio, series, similaridade, sobra, temperatura
from .deposito import manifesto, versao
from .rede import FalhaRede, liberar

WEB = config.RAIZ / "web"
mimetypes.add_type("image/webp", ".webp")  # o Windows não conhece


def _serializar(v):
    if isinstance(v, (datetime, date)):
        if isinstance(v, datetime) and (v.hour or v.minute):
            return v.isoformat(sep=" ", timespec="minutes")
        return v.isoformat()[:10]
    return str(v)


def texto_json(dado) -> bytes:
    def limpo(v):  # NaN não existe em JSON
        if isinstance(v, float) and v != v:
            return None
        if isinstance(v, dict):
            return {k: limpo(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [limpo(x) for x in v]
        return v

    try:
        corpo = json.dumps(dado, ensure_ascii=False, separators=(",", ":"), default=_serializar, allow_nan=False)
    except ValueError:
        corpo = json.dumps(limpo(dado), ensure_ascii=False, separators=(",", ":"), default=_serializar)
    return corpo.encode("utf-8")


# ---------------------------------------------------------------- dados por caminho

def _serie(id, dim, qual="tudo"):
    d = series.periodo(id, series.resolver(id, dim), qual)
    if not d["datas"]:
        raise KeyError(f"{id} não tem dados para “{dim}” neste período")
    return d


def _lista_catalogo():
    saida = []
    for f in catalogo.PORTAIS:
        for c in catalogo.carregar(f)["conjuntos"]:
            formatos = sorted({r["formato"] for r in c["recursos"] if r["formato"]})
            saida.append({
                "fonte": f, "id": c["id"], "titulo": c["titulo"], "descricao": c["descricao"][:600], "tags": c["tags"],
                "modificado": max([c["modificado"], *(r["modificado"] for r in c["recursos"])]),
                "arquivos": len(c["recursos"]), "formatos": formatos,
            })
    return saida


def _conjunto(fonte, id):
    c = catalogo.conjunto(fonte, id) if fonte in catalogo.PORTAIS else None
    if not c:
        raise KeyError("conjunto não encontrado no catálogo")
    locais = {m.get("url"): m.get("baixado") for m in manifesto().values()}
    recursos = [{**r, "abre": r["formato"] in consulta.ABRE, "local": locais.get(r["url"])} for r in c["recursos"]]
    return {**c, "fonte": fonte, "recursos": recursos, "dicionario": catalogo.dicionario(fonte, id),
            "pagina": f"{catalogo.PORTAIS[fonte]}/dataset/{id}"}


def _similares(receita=similaridade.PADRAO):
    try:
        return similaridade.calcular(receita=receita)
    except ValueError as e:  # receita que não existe ou fator ainda sem dado
        raise KeyError(str(e)) from None


ROTAS = {
    "situacao": lambda: atualizacao.situacao(),
    "resumo": painel.resumo,
    "reservatorios": painel.reservatorios,
    "merito": painel.merito,
    "perfil": lambda dim: painel.perfil(series.resolver("balanco.horario", dim)),
    "radar": radar.resumo,
    "ena": ena.resumo,
    "ena-local": ena.local,
    "ena-bacias": ena_diaria.resumo,
    "programa": programa.resumo,
    "operacao": operacao.resumo,
    "intercambio": intercambio.resumo,
    "cascatas": cascatas.resumo,
    "cascata": cascatas.diagrama,
    "usinas": cascatas.mapa,
    "carga-prevista": carga_prevista.resumo,
    "carga-liquida": lambda dim: liquida.medida(series.resolver("balanco.horario", dim)),
    "carga-liquida-prevista": liquida.prevista,
    "pld-estimado": pld_estimado.resumo,
    "cvu-previsto": cvu.resumo,
    "cvu-arquivos": cvu.para_baixar,
    "sobra": sobra.resumo,
    "forma": forma.resumo,
    "pmo": pmo.resumo,
    "gsf": gsf.resumo,
    "series": series.descrever,
    "serie": _serie,
    "similares": _similares,
    "clima": indices.resumo,
    "previsao": previsao.resumo,
    "quinzena": quinzena.resumo,
    "chuva-observada": chuva_observada.resumo,
    "campos": campos.resumo,
    "temperatura": temperatura.resumo,
    "temperatura-meses": temperatura.meses,
    "referencias": referencias.referencias,
    "mapa": lambda qual: mapas.MAPAS[qual](),
    "expansao": regulatorio.expansao,
    "leiloes": regulatorio.leiloes,
    "limites": regulatorio.limites_pld,
    "decisoes-filtros": regulatorio.filtros_decisoes,
    "tarifas-filtros": regulatorio.filtros_tarifas,
    "catalogo": _lista_catalogo,
    "conjunto": _conjunto,
}
_SEM_CACHE = {"situacao"}


@lru_cache(maxsize=160)
def _pronto(rota: str, partes: tuple[str, ...], _v: str) -> bytes:
    return texto_json(ROTAS[rota](*partes))


def corpo_de(caminho: str) -> bytes:
    """Conteúdo de /dados/<caminho>.json. Também usado pela cópia estática."""
    rota, *partes = caminho.split("/")
    if rota not in ROTAS:
        raise KeyError("rota desconhecida")
    if rota in _SEM_CACHE:
        return texto_json(ROTAS[rota](*partes))
    return _pronto(rota, tuple(partes), versao())


# ---------------------------------------------------------------- aplicação

app = FastAPI(title="Mileto, a Central do Setor Elétrico", version=__version__, docs_url="/api", redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=5)
if not config.CFG["servidor"]["rede_local"]:
    # Só esta máquina: recusa outros nomes de host, para uma página externa não ler dados locais.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.exception_handler(consulta.NaoAbre)
@app.exception_handler(FalhaRede)
def _recusa(_, e):
    return JSONResponse({"erro": str(e)}, 422 if isinstance(e, consulta.NaoAbre) else 502)


@app.exception_handler(FileNotFoundError)
def _sem_dados(_, e):
    return JSONResponse({"erro": str(e)}, 404)


@app.get("/dados/{caminho:path}.json")
def dados(caminho: str, request: Request):
    try:
        corpo = corpo_de(caminho)
    except (KeyError, TypeError, IndexError) as e:
        return JSONResponse({"erro": str(e).strip("'\"")}, 404)
    marca = '"' + hashlib.sha1(corpo).hexdigest()[:20] + '"'
    cab = {"ETag": marca, "Cache-Control": "no-cache"}
    if marca in request.headers.get("if-none-match", ""):
        return Response(status_code=304, headers=cab)
    return Response(corpo, media_type="application/json", headers=cab)


# ---- consultas com parâmetros: só existem com o servidor ligado

@app.get("/consulta/decisoes")
def decisoes(texto: str = "", ano: int | None = None, classe: str = "", ato: str = "", pagina: int = 0):
    return Response(texto_json(regulatorio.buscar_decisoes(texto, ano, classe, ato, max(0, pagina))), media_type="application/json")


@app.get("/consulta/tarifas")
def tarifas(agente: str, subgrupo: str = "", base: str = "Tarifa de Aplicação"):
    return Response(texto_json(regulatorio.tarifas(agente, subgrupo, base)), media_type="application/json")


@app.get("/consulta/similares")
def similares(meses: int = similaridade.MESES, receita: str = similaridade.PADRAO, pesos: str = "{}"):
    try:
        p = {str(k): min(5.0, max(0.0, float(v))) for k, v in json.loads(pesos).items()}
        return Response(texto_json(similaridade.calcular(meses, p, receita)), media_type="application/json")
    except (ValueError, AttributeError) as e:
        raise HTTPException(422, str(e)) from None


def _filtros(texto: str) -> list:
    try:
        f = json.loads(texto or "[]")
    except ValueError:
        f = None
    if not isinstance(f, list):
        raise consulta.NaoAbre("Filtro em formato inválido.")
    return f


@app.get("/consulta/arquivo/{fonte}/{conjunto}/{recurso}")
def arquivo(fonte: str, conjunto: str, recurso: str, filtros: str = "", busca: str = "", ordem: str = "",
            desc: bool = False, pagina: int = 0, por_pagina: int = 50):
    a = consulta.abrir(fonte, conjunto, recurso)
    return Response(texto_json(consulta.ver(a, _filtros(filtros), busca, ordem, desc, max(0, pagina), por_pagina)),
                    media_type="application/json")


def _envio(a: Path, nome: str, tarefas: BackgroundTasks) -> FileResponse:
    tarefas.add_task(a.unlink, missing_ok=True)
    tipo = "text/csv; charset=utf-8" if a.suffix == ".csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return FileResponse(a, media_type=tipo, filename=f"{nome}{a.suffix}", background=tarefas)


@app.get("/consulta/arquivo/{fonte}/{conjunto}/{recurso}/exportar.{formato}")
def exportar(fonte: str, conjunto: str, recurso: str, formato: str, tarefas: BackgroundTasks, filtros: str = "", busca: str = ""):
    a = consulta.abrir(fonte, conjunto, recurso)
    return _envio(consulta.exportar(a, formato, _filtros(filtros), busca), f"{fonte}_{conjunto}", tarefas)


class Tabela(BaseModel):
    nome: str
    colunas: list[tuple[str, str] | tuple[str, str, int | None]]  # nome, tipo e, nos gráficos, casas decimais
    linhas: list[list]
    nota: str = ""


@app.post("/planilha")
def planilha(t: Tabela, tarefas: BackgroundTasks):
    """Transforma em Excel a tabela que está na tela."""
    if len(t.linhas) > consulta.MAX_XLSX:
        raise consulta.NaoAbre("Tabela grande demais para o Excel: use CSV.")
    nome = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in t.nome)[:80] or "central"
    return _envio(consulta.planilha(t.colunas, t.linhas, t.nota), nome, tarefas)


def _comecar(request: Request, fontes: tuple[str, ...] | None = None) -> dict:
    # O cabeçalho próprio impede que outra página aberta no navegador dispare a atualização.
    if request.headers.get("x-central") != "1":
        raise HTTPException(403, "pedido fora da central")
    if atualizacao.progresso["rodando"]:
        return {"ok": False, "mensagem": "Já há uma atualização em andamento."}
    for f in fontes or ():
        liberar(f)
    atualizacao.progresso.update(rodando=True, mensagem="Começando", desde=datetime.now().isoformat(timespec="seconds"))
    threading.Thread(target=_rodar_quieto, args=(fontes,), daemon=True).start()
    return {"ok": True}


@app.post("/atualizar")
def atualizar(request: Request):
    return _comecar(request)


@app.post("/tentar/{fonte}")
def tentar(fonte: str, request: Request):
    """Encerra a pausa de uma fonte bloqueada e tenta de novo, uma vez."""
    if fonte not in atualizacao.NOMES:
        raise HTTPException(404, "fonte desconhecida")
    return _comecar(request, (fonte,))


@app.get("/")
def raiz():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


class _Web(StaticFiles):
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


app.mount("/", _Web(directory=WEB), name="web")


# ---------------------------------------------------------------- execução

def _rodar_quieto(fontes: tuple[str, ...] | None = None) -> None:
    try:
        atualizacao.rodar(lambda m: None, fontes)
    except atualizacao.JaRodando:
        atualizacao.progresso.update(rodando=False, mensagem="", desde=None)
    except Exception as e:  # o servidor continua no ar com os dados que já tem
        atualizacao.progresso.update(rodando=False, mensagem="", desde=None)
        print("Atualização falhou:", e, flush=True)


def _agenda(horas: float) -> None:
    while True:
        if atualizacao.precisa(horas):
            _rodar_quieto()
        time.sleep(300)


def endereco_na_rede() -> str:
    return socket.gethostname()


def _quem_usa(porta: int) -> str | None:
    """None: porta livre. "central": já há uma aberta. "outro": outro programa."""
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", porta)):
            return None
    sessao = requests.Session()
    sessao.trust_env = False  # endereço local não passa pelo proxy da empresa
    try:
        s = sessao.get(f"http://localhost:{porta}/dados/situacao.json", timeout=20).json()
        return "central" if "fontes" in s and not s.get("copia") else "outro"  # a cópia de leitura não atualiza nada
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return "outro"


def servir(porta: int | None = None, atualizar: bool = True, abrir: bool = False) -> None:
    import uvicorn

    porta = porta or int(config.CFG["servidor"]["porta"])
    rede = bool(config.CFG["servidor"]["rede_local"])
    horas = float(config.CFG["atualizacao"]["intervalo_horas"])
    quem = _quem_usa(porta)
    if quem == "outro":
        raise SystemExit(f"A porta {porta} está em uso por outro programa. Mude “porta” em config.toml.")
    if quem == "central":
        print(f"A central já está aberta em http://localhost:{porta}")
        if abrir:
            webbrowser.open(f"http://localhost:{porta}")
        return
    config.preparar_pastas()
    if atualizar and horas > 0:
        threading.Thread(target=_agenda, args=(horas,), daemon=True).start()
    print(f"Central em http://localhost:{porta}" + (f" e http://{endereco_na_rede()}:{porta} para a rede" if rede else ""))
    print("Para encerrar: Ctrl+C.", flush=True)
    if abrir:
        threading.Timer(1.5, webbrowser.open, (f"http://localhost:{porta}",)).start()
    uvicorn.run(app, host="0.0.0.0" if rede else "127.0.0.1", port=porta, log_level="warning")
