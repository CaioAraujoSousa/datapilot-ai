# tests/test_data_processor.py
import pandas as pd
import pytest

from src.data_processor import (
    calcular_faturamento,
    calcular_quantidade_total,
    produto_mais_vendido,
    vendedor_destaque,
)


@pytest.fixture
def df_exemplo():
    return pd.read_csv("data/exemplo_vendas.csv")


def test_faturamento_total(df_exemplo):
    assert calcular_faturamento(df_exemplo) == 20350


def test_quantidade_total(df_exemplo):
    assert calcular_quantidade_total(df_exemplo) == 18


def test_produto_mais_vendido(df_exemplo):
    produto, quantidade = produto_mais_vendido(df_exemplo)
    assert produto == "Mouse Sem Fio"
    assert quantidade == 5


def test_vendedor_destaque(df_exemplo):
    vendedor, valor = vendedor_destaque(df_exemplo)
    assert vendedor == "Ana Silva"
    assert valor == 11050