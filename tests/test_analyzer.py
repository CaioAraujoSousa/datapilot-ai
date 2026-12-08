import pandas as pd
import pytest
from plotly.graph_objects import Figure

from src.analyzer import (
    agrupar_e_agregar,
    analise_temporal,
    filtrar_e_consultar,
    gerar_grafico,
    resumo_estatistico,
)


@pytest.fixture
def df_exemplo():
    return pd.DataFrame({
        "Data": pd.to_datetime(["2026-01-10", "2026-01-20", "2026-02-05", "2026-02-15"]),
        "Categoria": ["Hardware", "Software", "Hardware", "Serviços"],
        "Valor": [100.0, 250.0, 150.0, 300.0],
    })


def test_resumo_estatistico_numerico(df_exemplo):
    res = resumo_estatistico(df_exemplo, "Valor")
    assert res["soma"] == 800.0
    assert res["media"] == 200.0
    assert res["minimo"] == 100.0
    assert res["maximo"] == 300.0


def test_agrupar_e_agregar_soma(df_exemplo):
    res = agrupar_e_agregar(df_exemplo, "Categoria", "Valor", operacao="soma")
    assert res["resultados"][0] == {"Categoria": "Serviços", "Valor": 300.0}
    assert res["resultados"][1] == {"Categoria": "Hardware", "Valor": 250.0}


def test_filtrar_e_consultar(df_exemplo):
    res = filtrar_e_consultar(df_exemplo, "Valor", ">=", 200)
    assert res["total_encontrado"] == 2


def test_analise_temporal_mes(df_exemplo):
    res = analise_temporal(df_exemplo, "Data", "Valor", granularidade="mes", operacao="soma")
    assert len(res["serie"]) == 2
    assert res["serie"][0]["Valor"] == 350.0
    assert res["serie"][1]["Valor"] == 450.0


def test_gerar_grafico_retorna_figura(df_exemplo):
    fig = gerar_grafico(df_exemplo, tipo="bar", x="Categoria", y="Valor", titulo="Teste")
    assert isinstance(fig, Figure)