import io

import pandas as pd
import pytest

from src.data_processor import calcular_faturamento
from src.loader import (
    carregar_csv,
    converter_numerico,
    preparar_numericos,
)


# ---------- leitura do arquivo ----------

def test_csv_utf8_com_virgula():
    conteudo = "Produto,Valor_Total\nMouse,600\n".encode("utf-8")
    df = carregar_csv(io.BytesIO(conteudo))
    assert list(df.columns) == ["Produto", "Valor_Total"]
    assert len(df) == 1


def test_csv_latin1_com_ponto_e_virgula():
    conteudo = "Produto;Categoria;Valor_Total\nMonitor;Eletrônicos;1.800,50\n".encode("latin-1")
    df = carregar_csv(io.BytesIO(conteudo))
    assert list(df.columns) == ["Produto", "Categoria", "Valor_Total"]
    assert df.loc[0, "Categoria"] == "Eletrônicos"


def test_csv_utf8_com_bom():
    # o Excel costuma gravar um marcador invisível (BOM) no início do arquivo
    conteudo = "Produto;Valor_Total\nMouse;600\n".encode("utf-8-sig")
    df = carregar_csv(io.BytesIO(conteudo))
    assert list(df.columns) == ["Produto", "Valor_Total"]


def test_csv_so_com_cabecalho_levanta_erro():
    conteudo = "Produto,Valor_Total\n".encode("utf-8")
    with pytest.raises(ValueError):
        carregar_csv(io.BytesIO(conteudo))


def test_csv_vazio_levanta_erro():
    with pytest.raises(ValueError):
        carregar_csv(io.BytesIO(b""))


# ---------- conversão de números ----------

@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("1.234,56", 1234.56),     # formato brasileiro completo
        ("1234,56", 1234.56),      # só vírgula decimal
        ("1234.56", 1234.56),      # ponto decimal
        ("R$ 1.234,56", 1234.56),  # com símbolo da moeda
        ("1.234.567", 1234567.0),  # vários pontos: são milhares
        ("1,234.56", 1234.56),     # formato americano
        ("-50,5", -50.5),          # negativo
        ("1.234", 1.234),          # ambíguo: um único ponto é tratado como decimal
    ],
)
def test_converter_numerico(texto, esperado):
    resultado = converter_numerico(pd.Series([texto]))
    assert resultado.iloc[0] == pytest.approx(esperado)


@pytest.mark.parametrize("texto", ["", "abc"])
def test_converter_numerico_invalido_vira_nan(texto):
    resultado = converter_numerico(pd.Series([texto]))
    assert pd.isna(resultado.iloc[0])


# ---------- integração com o CSV de exemplo ----------

def test_exemplo_de_vendas_carrega_e_calcula():
    with open("data/exemplo_vendas.csv", "rb") as arquivo:
        df = preparar_numericos(carregar_csv(arquivo))
    assert calcular_faturamento(df) == 20350