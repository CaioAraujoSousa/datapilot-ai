from dataclasses import dataclass, field

import pandas as pd

COLUNAS_OBRIGATORIAS = ["Produto", "Categoria", "Vendedor", "Quantidade", "Valor_Total"]
COLUNAS_TEXTO = ["Produto", "Categoria", "Vendedor"]
NAO_INFORMADO = "Não informado"
TOLERANCIA = 0.01   # diferença aceita em Quantidade x Valor_Unitario (em R$)
LIMITE_LISTA = 10   # quantas linhas citar nos avisos


def colunas_ausentes(df: pd.DataFrame) -> list[str]:
    """Devolve as colunas obrigatórias que não existem no DataFrame."""
    return [coluna for coluna in COLUNAS_OBRIGATORIAS if coluna not in df.columns]


def _numeros_de_linha(indices) -> list[int]:
    """Converte índices do DataFrame em números de linha da planilha.

    O índice 0 é a linha 2 da planilha, pois a linha 1 é o cabeçalho.
    """
    return [int(i) + 2 for i in indices]


def _formatar_linhas(linhas: list[int]) -> str:
    texto = ", ".join(str(linha) for linha in linhas[:LIMITE_LISTA])
    if len(linhas) > LIMITE_LISTA:
        texto += f" e mais {len(linhas) - LIMITE_LISTA}"
    return texto


@dataclass
class RelatorioQualidade:
    """Resume o que foi encontrado e feito durante a limpeza dos dados."""

    linhas_originais: int = 0
    linhas_finais: int = 0
    linhas_vazias: int = 0
    valores_recuperados: int = 0
    linhas_descartadas: list[int] = field(default_factory=list)
    textos_preenchidos: int = 0
    quantidade_ausente: int = 0
    duplicadas_suspeitas: int = 0
    linhas_inconsistentes: list[int] = field(default_factory=list)

    def avisos(self) -> list[str]:
        """Mensagens prontas para mostrar ao usuário."""
        avisos = []
        if self.linhas_vazias:
            avisos.append(f"{self.linhas_vazias} linha(s) vazia(s) ignorada(s).")
        if self.valores_recuperados:
            avisos.append(
                f"Valor_Total calculado (Quantidade × Valor_Unitario) em "
                f"{self.valores_recuperados} linha(s) onde estava ausente."
            )
        if self.linhas_descartadas:
            avisos.append(
                f"{len(self.linhas_descartadas)} linha(s) descartada(s) por falta de "
                f"Valor_Total (linhas da planilha: {_formatar_linhas(self.linhas_descartadas)})."
            )
        if self.textos_preenchidos:
            avisos.append(
                f"{self.textos_preenchidos} linha(s) sem Produto, Categoria ou Vendedor "
                f"foram marcadas como '{NAO_INFORMADO}'."
            )
        if self.quantidade_ausente:
            avisos.append(
                f"{self.quantidade_ausente} linha(s) sem Quantidade: o faturamento "
                f"considera essas linhas, mas as contagens de unidades não."
            )
        if self.duplicadas_suspeitas:
            avisos.append(
                f"{self.duplicadas_suspeitas} linha(s) idêntica(s) a outra. Podem ser "
                f"vendas repetidas de verdade ou duplicatas; nada foi removido."
            )
        if self.linhas_inconsistentes:
            avisos.append(
                f"{len(self.linhas_inconsistentes)} linha(s) onde Quantidade × Valor_Unitario "
                f"difere do Valor_Total (linhas da planilha: "
                f"{_formatar_linhas(self.linhas_inconsistentes)}). Os valores foram mantidos."
            )
        return avisos


def _limpar_texto(serie: pd.Series) -> pd.Series:
    """Remove espaços nas pontas e transforma texto vazio em ausente."""
    limpa = serie.map(lambda valor: valor.strip() if isinstance(valor, str) else valor)
    return limpa.replace("", float("nan"))


def limpar_dados(df: pd.DataFrame) -> tuple[pd.DataFrame, RelatorioQualidade]:
    """Limpa o DataFrame e devolve (dados limpos, relatório de qualidade).

    Deve ser chamada depois de `preparar_numericos`, com o índice original
    (0, 1, 2...) intacto, para que os números de linha dos avisos fiquem certos.
    """
    faltando = colunas_ausentes(df)
    if faltando:
        raise ValueError("Colunas obrigatórias ausentes: " + ", ".join(faltando) + ".")

    relatorio = RelatorioQualidade(linhas_originais=len(df))
    df = df.copy()

    # 1. Textos: tira espaços e trata vazio como ausente
    for coluna in COLUNAS_TEXTO:
        df[coluna] = _limpar_texto(df[coluna])

    # 2. Linhas totalmente vazias
    vazias = df.isna().all(axis=1)
    relatorio.linhas_vazias = int(vazias.sum())
    df = df[~vazias]

    # 3. Recupera Valor_Total quando dá para calcular
    if "Valor_Unitario" in df.columns:
        recuperavel = (
            df["Valor_Total"].isna()
            & df["Quantidade"].notna()
            & df["Valor_Unitario"].notna()
        )
        df.loc[recuperavel, "Valor_Total"] = (
            df.loc[recuperavel, "Quantidade"] * df.loc[recuperavel, "Valor_Unitario"]
        )
        relatorio.valores_recuperados = int(recuperavel.sum())

    # 4. Descarta o que continua sem Valor_Total
    sem_valor = df["Valor_Total"].isna()
    relatorio.linhas_descartadas = _numeros_de_linha(df.index[sem_valor])
    df = df[~sem_valor]

    if df.empty:
        raise ValueError("Nenhuma linha válida: todas estão sem Valor_Total utilizável.")

    # 5. Textos ausentes viram "Não informado"
    texto_faltando = df[COLUNAS_TEXTO].isna().any(axis=1)
    relatorio.textos_preenchidos = int(texto_faltando.sum())
    df[COLUNAS_TEXTO] = df[COLUNAS_TEXTO].fillna(NAO_INFORMADO)

    # 6. Só sinaliza: Quantidade ausente, duplicadas e inconsistências
    relatorio.quantidade_ausente = int(df["Quantidade"].isna().sum())
    relatorio.duplicadas_suspeitas = int(df.duplicated().sum())

    if "Valor_Unitario" in df.columns:
        completo = df[["Quantidade", "Valor_Unitario", "Valor_Total"]].notna().all(axis=1)
        esperado = df["Quantidade"] * df["Valor_Unitario"]
        divergente = completo & ((esperado - df["Valor_Total"]).abs() > TOLERANCIA)
        relatorio.linhas_inconsistentes = _numeros_de_linha(df.index[divergente])

    # 7. Quantidade inteira volta a ser inteira (evita mostrar "18.0 unidades")
    quantidades = df["Quantidade"].dropna()
    if (quantidades % 1 == 0).all():
        df["Quantidade"] = df["Quantidade"].astype("Int64")

    df = df.reset_index(drop=True)
    relatorio.linhas_finais = len(df)
    return df, relatorio