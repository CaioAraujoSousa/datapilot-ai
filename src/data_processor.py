from dataclasses import dataclass

import numpy as np
import pandas as pd


def _nativo(valor):
    """Converte tipos do numpy/pandas (np.int64, np.float64) em int/float do Python."""
    return valor.item() if hasattr(valor, "item") else valor


@dataclass(frozen=True)
class Destaque:
    """Resultado de um ranking: quem ficou em primeiro e com quanto.

    `nomes` tem mais de um item quando há empate.
    """

    nomes: tuple[str, ...]
    valor: float | int

    @property
    def empate(self) -> bool:
        return len(self.nomes) > 1

    @property
    def rotulo(self) -> str:
        """Texto pronto para exibir, por exemplo 'Mouse' ou 'Mouse, Teclado'."""
        return ", ".join(self.nomes) if self.nomes else "—"


def calcular_faturamento(df: pd.DataFrame) -> float:
    """Calcula o faturamento total das vendas."""
    return float(df["Valor_Total"].sum())


def calcular_quantidade_total(df: pd.DataFrame) -> int | float:
    """Calcula a quantidade total de unidades vendidas."""
    return _nativo(df["Quantidade"].sum())


def top_por(df: pd.DataFrame, grupo: str, metrica: str) -> Destaque:
    """Descobre qual item de `grupo` tem a maior soma de `metrica`.

    Em caso de empate, devolve todos os empatados em ordem alfabética.
    Com dados vazios, devolve um Destaque sem nomes e com valor 0.
    """
    if df.empty:
        return Destaque(nomes=(), valor=0)

    soma = df.groupby(grupo)[metrica].sum()
    if soma.empty:
        return Destaque(nomes=(), valor=0)

    comparavel = soma.astype(float)
    empatados = comparavel[np.isclose(comparavel, comparavel.max())]
    nomes = tuple(sorted(str(nome) for nome in empatados.index))
    return Destaque(nomes=nomes, valor=_nativo(soma.loc[empatados.index[0]]))


def produto_mais_vendido(df: pd.DataFrame) -> Destaque:
    """Produto(s) com maior quantidade vendida."""
    return top_por(df, "Produto", "Quantidade")


def produto_maior_faturamento(df: pd.DataFrame) -> Destaque:
    """Produto(s) com maior faturamento."""
    return top_por(df, "Produto", "Valor_Total")


def vendedor_destaque(df: pd.DataFrame) -> Destaque:
    """Vendedor(es) com maior faturamento."""
    return top_por(df, "Vendedor", "Valor_Total")


def agrupar_soma(df: pd.DataFrame, grupo: str, metrica: str = "Valor_Total") -> pd.DataFrame:
    """Soma `metrica` por `grupo`, do maior para o menor, como DataFrame."""
    soma = df.groupby(grupo, as_index=False)[metrica].sum()
    return soma.sort_values(metrica, ascending=False, kind="stable").reset_index(drop=True)


def faturamento_por_produto(df: pd.DataFrame) -> pd.DataFrame:
    return agrupar_soma(df, "Produto")


def faturamento_por_vendedor(df: pd.DataFrame) -> pd.DataFrame:
    return agrupar_soma(df, "Vendedor")


def faturamento_por_categoria(df: pd.DataFrame) -> pd.Series:
    """Faturamento de cada categoria, da maior para a menor."""
    faturamento = df.groupby("Categoria")["Valor_Total"].sum()
    return faturamento.sort_values(ascending=False)


def percentual_por_categoria(df: pd.DataFrame) -> pd.Series:
    """Percentual de cada categoria no faturamento (0 para todas se o total for 0)."""
    faturamento = faturamento_por_categoria(df)
    total = faturamento.sum()
    if total == 0:
        percentuais = faturamento * 0.0
    else:
        percentuais = faturamento / total * 100
    return percentuais.rename("Percentual")