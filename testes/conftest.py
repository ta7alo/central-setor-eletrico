"""Os testes usam uma pasta temporária e nunca acessam a internet nem a pasta dados/ do projeto."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BASE = Path(tempfile.mkdtemp(prefix="central_teste_"))
os.environ["CENTRAL_DADOS"] = str(BASE / "dados")
os.environ["CENTRAL_EXTERNOS"] = str(BASE / "externos")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

from central import config  # noqa: E402


def pytest_sessionfinish():
    shutil.rmtree(BASE, ignore_errors=True)


@pytest.fixture(autouse=True)
def isolado(monkeypatch):
    """Pastas vazias, caches limpos e rede proibida a cada teste."""
    from central import ajuste, atualizacao, campos, carga_prevista, cascatas, chuva_mensal, chuva_observada, consulta, cvu, ena, ena_diaria, forma, grades, gsf, historico, indices, intercambio, liquida, medias, operacao, pld_estimado, pmo, previsao, programa, quinzena, radar, series, servidor, similaridade, sobra, temperatura, vento
    from central.fontes import carga

    assert BASE in config.DADOS.parents
    shutil.rmtree(BASE, ignore_errors=True)
    config.preparar_pastas()
    config.EXTERNOS.mkdir(parents=True)
    for modulo in (ajuste, campos, carga_prevista, cascatas, intercambio, operacao, series, similaridade, consulta, servidor, chuva_mensal, chuva_observada, cvu, ena, ena_diaria, forma, grades, gsf, indices, liquida, medias, pld_estimado, pmo, previsao, programa, quinzena, radar, sobra, temperatura, vento):
        for f in vars(modulo).values():
            if hasattr(f, "cache_clear"):
                f.cache_clear()
    monkeypatch.setattr(historico, "ARQUIVO", BASE / "ena_antiga.parquet")  # a estimativa de 1970 a 1999 não entra sozinha nos testes
    monkeypatch.setattr(medias, "ARQUIVO", BASE / "chuva_modelos.npz")      # nem a média dos modelos de chuva: cada teste grava a sua
    monkeypatch.setattr(chuva_mensal, "ARQUIVO", BASE / "chuva_mensal.npz")  # nem o histórico da chuva mensal
    monkeypatch.setattr(previsao, "ARQUIVO", BASE / "previsoes")              # nem as rodadas guardadas no repositório
    monkeypatch.setattr(ajuste, "ARQUIVO", BASE / "temperatura_modelos.npz")  # nem a conta das cidades e a temperatura medida
    monkeypatch.setattr(temperatura, "HISTORIA", BASE / "temperatura_medida.parquet")
    monkeypatch.setattr(temperatura, "MENSAL", BASE / "temperatura")
    monkeypatch.setattr(carga, "HISTORIA", BASE / "carga_programada.parquet")  # nem a carga programada desde 2021
    monkeypatch.setattr(vento, "ARQUIVO", BASE / "carga_liquida.npz")         # nem a conta do vento e os erros da carga líquida e do PLD
    monkeypatch.setattr(pld_estimado, "ARQUIVO", BASE / "pld_estimado")       # nem o PLD que a central já estimou
    monkeypatch.setattr(ena_diaria, "ARQUIVO", BASE / "ena_versoes")          # nem as versões guardadas da ENA por bacia
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    atualizacao.progresso.update(rodando=False, mensagem="", desde=None)

    def proibido(*a, **k):
        raise AssertionError("o teste tentou acessar a rede")

    monkeypatch.setattr(requests.Session, "request", proibido)


@pytest.fixture
def bruto():
    """bruto(chave, sql, nome): grava um arquivo bruto a partir de um SELECT."""
    from central.deposito import gravar

    def criar(chave: str, sql: str, nome: str = "2026"):
        return gravar(sql, config.BRUTO / chave / f"{nome}.parquet")

    return criar


@pytest.fixture
def hidrologia(bruto):
    """ENA e EAR diárias de 2018 a 2026. 2021 repete 2026; os outros anos se afastam."""
    from central import series

    dias = "(select cast(d as date) d from generate_series(date '2018-01-01', date '2026-06-20', interval 1 day) t(d))"
    subs = "(values ('SE', 1.0), ('S', 0.5), ('NE', 0.4), ('N', 0.3)) s(q, k)"
    # Desvio do ano em relação à MLT: 0 em 2021 e 2026, crescente nos demais.
    f = "(1 + 0.1 * case year(d) when 2026 then 0 when 2021 then 0 else abs(year(d) - 2026.5) end)"
    bruto("ena_sub", f"""select d ena_data, q id_subsistema, 1000 * k * {f} ena_bruta_regiao_mwmed, 100 * {f} ena_bruta_regiao_percentualmlt,
                                900 * k * {f} ena_armazenavel_regiao_mwmed, 90 * {f} ena_armazenavel_regiao_percentualmlt from {dias}, {subs}""")
    bruto("ear_sub", f"""select d ear_data, q id_subsistema, 50 / {f} + month(d) ear_verif_subsistema_percentual,
                                (50 / {f} + month(d)) * 10 * k ear_verif_subsistema_mwmes, 1000 * k ear_max_subsistema from {dias}, {subs}""")
    erros = series.construir()
    assert "ena.subsistema" not in erros and "ear.subsistema" not in erros
