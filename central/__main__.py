"""Linha de comando: python -m central <comando>."""
from __future__ import annotations

import argparse
import sys


FONTES = ["ons", "aneel", "noaa", "gefs", "ecmwf", "cpc", "merge", "metar", "chirps", "monitor", "combustiveis", "ccee", "acervo"]  # as de atualizacao.py, sem carregar os leitores só para mostrar a ajuda


def main() -> int:
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="central.bat", description="Mileto, a Central do Setor Elétrico")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("servir", help="abre a central no navegador")
    s.add_argument("--porta", type=int)
    s.add_argument("--abrir", action="store_true", help="abre o navegador")
    s.add_argument("--sem-atualizar", action="store_true", help="não busca dados novos")
    a = sub.add_parser("atualizar", help="baixa o que mudou nas fontes")
    a.add_argument("--fonte", action="append", choices=FONTES)
    sub.add_parser("montar", help="remonta as séries e a pasta externos/, sem acessar a internet")
    sub.add_parser("reconstruir", help="refaz a ENA estimada de 1970 a 1999 com a vazão natural do ONS (raramente preciso)")
    m = sub.add_parser("medias", help="refaz as referências de chuva (histórico do CHIRPS, média do GEFS e do ECMWF) quando uma das fontes trocar de versão (uma hora, uns 3 GB)")
    m.add_argument("pasta", help="pasta de trabalho: guarda o que já baixou e pode ser apagada no fim")
    j = sub.add_parser("ajuste", help="refaz a conta que leva a temperatura do GEFS e do ECMWF para cada cidade, quando um deles trocar de versão ou mudar referencias/cidades.csv (uma hora, uns 5 GB)")
    j.add_argument("pasta", help="pasta de trabalho: guarda o que já baixou e pode ser apagada no fim")
    v = sub.add_parser("prova", help="refaz a conta do vento e o teste da carga líquida e do PLD estimado em dias passados, quando o GEFS ou o ECMWF trocar de versão ou houver muito parque eólico novo (uma hora, uns 3 GB)")
    v.add_argument("pasta", help="pasta de trabalho: guarda o que já baixou e pode ser apagada no fim")
    r = sub.add_parser("relevo", help="refaz a base do mapa 3D das usinas (web/mapa/): o relevo, a imagem de satélite e as bacias (quatro minutos; só se a área ou as cores mudarem)")
    r.add_argument("pasta", help="pasta com o relevo, os rios, os lagos, os quadros do satélite e as bacias; central/relevo.py diz o nome de cada arquivo e de onde ele vem")
    sub.add_parser("situacao", help="mostra até quando vai cada série")
    sub.add_parser("arquivar", help="copia para referencias/ o que nenhuma fonte guarda: as rodadas novas da previsão sazonal, a temperatura medida de cada mês, o PLD que a central estimou antes de o preço sair e as versões da ENA por bacia (o robô do site usa)")
    e = sub.add_parser("exportar", help="grava uma cópia estática da central em uma pasta")
    e.add_argument("pasta")
    l = sub.add_parser("liberar", help="encerra a pausa de uma fonte depois que o portal liberar o acesso")
    l.add_argument("fonte", choices=FONTES)
    o = p.parse_args()

    if o.comando == "servir":
        from .servidor import servir

        servir(o.porta, not o.sem_atualizar, o.abrir)
    elif o.comando == "atualizar":
        from .atualizacao import JaRodando, rodar

        try:
            saida = rodar(print, tuple(o.fonte) if o.fonte else None)
        except JaRodando as e:
            print(f"Não rodei: {e}.")
            return 1
        for fonte, r in saida.items():
            print(f"{fonte.upper()}: {len(r.novos)} arquivo(s) novo(s), {r.iguais} sem mudança, {len(r.falhas)} falha(s)")
            if r.bloqueio:
                print(f"  {r.bloqueio}")
            for nome, erro in r.falhas[:10]:
                print(f"  {nome}: {erro}")
        # 3 separa "alguma fonte falhou" de erro no programa, que sai com 1. Bloqueio fica registrado e não conta.
        return 3 if any(r.falhas for r in saida.values()) else 0
    elif o.comando == "montar":
        from . import config
        from .atualizacao import montar

        config.preparar_pastas()
        erros = montar(print)
        for k, v in erros.items():
            print(f"{k}: {v}")
    elif o.comando == "reconstruir":
        from .atualizacao import montar
        from .historico import ARQUIVO, reconstruir

        for l in reconstruir(print):
            print(f"{l['dim']:3} erro médio de {l['erro']:.1f} pontos da MLT por mês desde 2000 (correlação {l['correlacao']:.3f}); desde "
                  f"{l['ajuste']}, com as usinas de hoje, {l['erro_ajuste']:.1f}. Usinas com vazão: ao menos {100 * l['cobertura_minima']:.0f}% da MLT")
        print(f"Gravado em {ARQUIVO}")
        montar(print)
    elif o.comando == "relevo":
        from pathlib import Path

        from . import relevo

        for parte in (relevo.montar, relevo.satelite, relevo.bacias):
            print(parte(Path(o.pasta)))
    elif o.comando == "medias":
        from .atualizacao import montar
        from .medias import ARQUIVO, refazer, refazer_historico

        print(f"Histórico de chuva até {refazer_historico(o.pasta, print)}")
        for modelo, n in refazer(o.pasta, print).items():
            print(f"{modelo.upper()}: média de {n} rodadas")
        print(f"Gravado em {ARQUIVO}")
        montar(print)
    elif o.comando == "ajuste":
        from .ajuste import ARQUIVO, refazer
        from .atualizacao import montar
        from .temperatura import por_estacao

        for modelo, n in refazer(o.pasta, por_estacao().reset_index(), print).items():
            print(f"{modelo.upper()}: {n} rodadas")
        print(f"Gravado em {ARQUIVO}")
        montar(print)
    elif o.comando == "prova":
        from .prova import refazer
        from .vento import ARQUIVO

        r = refazer(o.pasta, print)
        for k, casos, liquida, pld in zip(r["antecedencias"], r["casos"], r["erro_liquida"], r["erro_pld"][:, 0]):
            print(f"{k:2} dia(s) à frente, {casos} casos: a carga líquida do dia erra {liquida[1] / 1000:.1f} GWmed, e o PLD horário de SE/CO, R$ {pld[0]:.0f}/MWh (repetir o último dia: {liquida[5] / 1000:.1f} e {pld[2]:.0f})")
        print(f"Gravado em {ARQUIVO}")
    elif o.comando == "situacao":
        from .atualizacao import situacao

        s = situacao()
        for f in s["fontes"]:
            print(f"{f['nome']:24} conferida em {f.get('conferido') or 'nunca'}" + (f" | em pausa até {f['pausa']['ate']}" if f["pausa"] else ""))
        for i in s["series"]:
            print(f"{i['id']:22} até {i['fim']}{'  ATRASADA' if i['atrasada'] else ''}")
        for k, v in s["erros"].items():
            print(f"{k}: {v}")
    elif o.comando == "arquivar":
        from . import ena_diaria, pld_estimado, previsao, temperatura

        novas = [*previsao.arquivar(), *temperatura.arquivar(), *pld_estimado.arquivar(), *ena_diaria.arquivar()]
        print(f"Rodadas novas: {', '.join(novas)}" if novas else "Nenhuma rodada nova")
    elif o.comando == "exportar":
        from .estatico import exportar

        exportar(o.pasta)
    elif o.comando == "liberar":
        from .rede import liberar

        liberar(o.fonte)
        print(f"Pausa de {o.fonte.upper()} encerrada. Rode “atualizar” para tentar de novo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
