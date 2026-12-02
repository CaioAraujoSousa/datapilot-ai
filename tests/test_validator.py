import pandas as pd
import pytest

from src.loader import carregar_csv, preparar_numericos
from src.validator import colunas_ausentes, limpar_dados

COLUNAS = ["Produto", "Categoria", "Vendedor", "Quantidade", "Valor_Unitario", "Valor_Total"]
NAN = float("nan")


def _df(linhas, colunas=COLUNAS):
    return pd.DataFrame(linhas, columns=colunas)


# ---------- colunas ----------

def test_colunas_ausentes_lista_o_que_falta():
    df = pd.DataFrame({"Produto": ["a"], "Vendedor": ["b"], "Quantidade": [1], "Valor_Total": [10]})
    assert colunas_ausentes(df) == ["Categoria"]


def test_colunas_completas_nao_tem_ausentes():
    assert colunas_ausentes(_df([["a", "b", "c", 1, 10.0, 10.0]])) == []


def test_limpar_dados_sem_coluna_obrigatoria_levanta_erro():
    df = pd.DataFrame({"Produto": ["a"], "Valor_Total": [10.0]})
    with pytest.raises(ValueError, match="Categoria"):
        limpar_dados(df)


# ---------- limpeza ----------

def test_recupera_valor_total_a_partir_de_quantidade_e_unitario():
    df = _df([["Mouse", "Acessórios", "Ana", 5.0, 120.0, NAN]])
    limpo, relatorio = limpar_dados(df)
    assert limpo.loc[0, "Valor_Total"] == 600
    assert relatorio.valores_recuperados == 1


def test_descarta_linha_sem_valor_recuperavel():
    df = _df([
        ["Mouse", "Acessórios", "Ana", 5.0, 120.0, 600.0],
        ["Teclado", "Acessórios", "Ana", NAN, NAN, NAN],
    ])
    limpo, relatorio = limpar_dados(df)
    assert len(limpo) == 1
    assert relatorio.linhas_descartadas == [3]  # índice 1 = linha 3 da planilha


def test_remove_linha_totalmente_vazia():
    df = _df([
        ["Mouse", "Acessórios", "Ana", 5.0, 120.0, 600.0],
        [None, None, None, NAN, NAN, NAN],
    ])
    limpo, relatorio = limpar_dados(df)
    assert len(limpo) == 1
    assert relatorio.linhas_vazias == 1
    assert relatorio.linhas_descartadas == []


def test_tira_espacos_e_preenche_texto_ausente():
    df = _df([
        ["  Mouse  ", "Acessórios", "Ana", 5.0, 120.0, 600.0],
        ["Teclado", "   ", "Ana", 1.0, 350.0, 350.0],
    ])
    limpo, relatorio = limpar_dados(df)
    assert limpo.loc[0, "Produto"] == "Mouse"
    assert limpo.loc[1, "Categoria"] == "Não informado"
    assert relatorio.textos_preenchidos == 1


def test_inconsistencia_e_sinalizada_mas_nao_corrigida():
    df = _df([["Monitor", "Eletrônicos", "Bruno", 1.0, 1800.0, 1900.0]])
    limpo, relatorio = limpar_dados(df)
    assert limpo.loc[0, "Valor_Total"] == 1900
    assert relatorio.linhas_inconsistentes == [2]


def test_duplicadas_sao_sinalizadas_mas_nao_removidas():
    linha = ["Mouse", "Acessórios", "Ana", 5.0, 120.0, 600.0]
    limpo, relatorio = limpar_dados(_df([linha, linha]))
    assert len(limpo) == 2
    assert relatorio.duplicadas_suspeitas == 1


def test_funciona_sem_coluna_valor_unitario():
    colunas = ["Produto", "Categoria", "Vendedor", "Quantidade", "Valor_Total"]
    df = _df([
        ["Mouse", "Acessórios", "Ana", 5.0, 600.0],
        ["Teclado", "Acessórios", "Ana", 1.0, NAN],
    ], colunas)
    limpo, relatorio = limpar_dados(df)
    assert len(limpo) == 1
    assert relatorio.valores_recuperados == 0
    assert relatorio.linhas_descartadas == [3]


def test_quantidade_inteira_volta_a_ser_inteira():
    limpo, _ = limpar_dados(_df([["Mouse", "Acessórios", "Ana", 5.0, 120.0, 600.0]]))
    assert str(limpo["Quantidade"].dtype) == "Int64"


def test_quantidade_fracionada_continua_decimal():
    limpo, _ = limpar_dados(_df([["Tecido", "Matéria-prima", "Ana", 2.5, 10.0, 25.0]]))
    assert limpo.loc[0, "Quantidade"] == 2.5


def test_tudo_invalido_levanta_erro():
    df = _df([["Mouse", "Acessórios", "Ana", NAN, NAN, NAN]])
    with pytest.raises(ValueError):
        limpar_dados(df)


# ---------- relatório ----------

def test_dados_limpos_nao_geram_avisos():
    with open("data/exemplo_vendas.csv", "rb") as arquivo:
        df = preparar_numericos(carregar_csv(arquivo))
    limpo, relatorio = limpar_dados(df)
    assert len(limpo) == 7
    assert relatorio.avisos() == []


def test_avisos_mencionam_as_linhas_descartadas():
    df = _df([["Mouse", "Acessórios", "Ana", NAN, NAN, NAN],
              ["Teclado", "Acessórios", "Ana", 1.0, 350.0, 350.0]])
    _, relatorio = limpar_dados(df)
    avisos = relatorio.avisos()
    assert len(avisos) == 1
    assert "2" in avisos[0]