import pandas as pd
import pytest

from src.data_processor import (
    agrupar_soma,
    calcular_faturamento,
    calcular_quantidade_total,
    faturamento_por_categoria,
    percentual_por_categoria,
    produto_maior_faturamento,
    produto_mais_vendido,
    top_por,
    vendedor_destaque,
)
from src.loader import carregar_csv, preparar_numericos
from src.validator import limpar_dados

COLUNAS = ["Produto", "Categoria", "Vendedor", "Quantidade", "Valor_Total"]


@pytest.fixture
def df_exemplo():
    return pd.read_csv("data/exemplo_vendas.csv")


@pytest.fixture
def df_vazio():
    return pd.DataFrame(columns=COLUNAS)


# ---------- totais ----------

def test_faturamento_total(df_exemplo):
    assert calcular_faturamento(df_exemplo) == 20350


def test_quantidade_total(df_exemplo):
    assert calcular_quantidade_total(df_exemplo) == 18
    assert isinstance(calcular_quantidade_total(df_exemplo), int)


# ---------- rankings ----------

def test_produto_mais_vendido(df_exemplo):
    destaque = produto_mais_vendido(df_exemplo)
    assert destaque.nomes == ("Mouse Sem Fio",)
    assert destaque.valor == 5
    assert isinstance(destaque.valor, int)
    assert not destaque.empate


def test_produto_maior_faturamento(df_exemplo):
    destaque = produto_maior_faturamento(df_exemplo)
    assert destaque.rotulo == "Notebook Pro"
    assert destaque.valor == 13500


def test_vendedor_destaque(df_exemplo):
    destaque = vendedor_destaque(df_exemplo)
    assert destaque.rotulo == "Ana Silva"
    assert destaque.valor == 11050


def test_empate_lista_todos_em_ordem_alfabetica():
    df = pd.DataFrame(
        [
            ["Teclado", "Acessórios", "Ana", 5, 100.0],
            ["Mouse", "Acessórios", "Ana", 5, 50.0],
            ["Monitor", "Eletrônicos", "Ana", 1, 900.0],
        ],
        columns=COLUNAS,
    )
    destaque = produto_mais_vendido(df)
    assert destaque.nomes == ("Mouse", "Teclado")
    assert destaque.empate
    assert destaque.rotulo == "Mouse, Teclado"
    assert destaque.valor == 5


def test_empate_com_valores_decimais_quase_iguais():
    df = pd.DataFrame(
        [
            ["A", "X", "Ana", 1, 0.1 + 0.2],
            ["B", "X", "Ana", 1, 0.3],
        ],
        columns=COLUNAS,
    )
    assert top_por(df, "Produto", "Valor_Total").nomes == ("A", "B")


def test_ranking_com_dados_vazios_nao_quebra(df_vazio):
    destaque = produto_mais_vendido(df_vazio)
    assert destaque.nomes == ()
    assert destaque.valor == 0
    assert destaque.rotulo == "—"
    assert not destaque.empate


def test_ranking_funciona_com_dados_limpos_pelo_validador():
    with open("data/exemplo_vendas.csv", "rb") as arquivo:
        df, _ = limpar_dados(preparar_numericos(carregar_csv(arquivo)))
    destaque = produto_mais_vendido(df)
    assert destaque.rotulo == "Mouse Sem Fio"
    assert destaque.valor == 5
    assert isinstance(destaque.valor, int)
    assert calcular_quantidade_total(df) == 18


# ---------- agrupamentos ----------

def test_agrupar_soma_ordena_do_maior_para_o_menor(df_exemplo):
    resultado = agrupar_soma(df_exemplo, "Produto")
    assert list(resultado.columns) == ["Produto", "Valor_Total"]
    assert resultado.loc[0, "Produto"] == "Notebook Pro"
    assert resultado["Valor_Total"].is_monotonic_decreasing


def test_faturamento_por_categoria_ordenado(df_exemplo):
    resultado = faturamento_por_categoria(df_exemplo)
    assert resultado.index[0] == "Eletrônicos"
    assert resultado["Eletrônicos"] == 15300


def test_percentuais_somam_100(df_exemplo):
    percentuais = percentual_por_categoria(df_exemplo)
    assert percentuais.name == "Percentual"
    assert percentuais.sum() == pytest.approx(100)
    assert percentuais["Eletrônicos"] == pytest.approx(15300 / 20350 * 100)


def test_percentual_com_faturamento_zero_nao_divide_por_zero():
    df = pd.DataFrame([["A", "X", "Ana", 1, 0.0]], columns=COLUNAS)
    percentuais = percentual_por_categoria(df)
    assert percentuais["X"] == 0


def test_percentual_com_dados_vazios_nao_quebra(df_vazio):
    assert percentual_por_categoria(df_vazio).empty
    assert calcular_faturamento(df_vazio) == 0