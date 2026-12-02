import io

import pandas as pd

COLUNAS_NUMERICAS = ["Quantidade", "Valor_Unitario", "Valor_Total"]


def _decodificar(conteudo: bytes) -> str:
    """Tenta UTF-8 (com ou sem BOM) e cai para latin-1 se falhar."""
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        return conteudo.decode("latin-1")


def _detectar_separador(texto: str) -> str:
    """Escolhe entre ';', ',' e tabulação pela primeira linha do arquivo."""
    primeira_linha = next((l for l in texto.splitlines() if l.strip()), "")
    candidatos = {sep: primeira_linha.count(sep) for sep in (";", ",", "\t")}
    melhor = max(candidatos, key=candidatos.get)
    if candidatos[melhor] == 0:
        raise ValueError("Não foi possível identificar o separador do arquivo CSV.")
    return melhor


def carregar_csv(arquivo) -> pd.DataFrame:
    """Lê um CSV com encoding e separador detectados automaticamente.

    Todas as colunas voltam como texto; a conversão dos números é feita
    separadamente por `preparar_numericos`.
    """
    conteudo = arquivo.read()
    if isinstance(conteudo, str):
        texto = conteudo
    else:
        texto = _decodificar(conteudo)

    separador = _detectar_separador(texto)
    df = pd.read_csv(io.StringIO(texto), sep=separador, dtype=str)
    df.columns = df.columns.str.strip()

    if df.empty:
        raise ValueError("O arquivo não contém linhas de dados.")
    return df


def _parse_numero(valor) -> float:
    """Converte um texto como '1.234,56' em número. Devolve NaN se não der."""
    if pd.isna(valor):
        return float("nan")

    texto = str(valor).strip()
    texto = texto.replace("R$", "").replace(" ", "").replace("\xa0", "")
    if texto == "":
        return float("nan")

    if "," in texto and "." in texto:
        # o último símbolo é o separador decimal
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        if texto.count(",") > 1:
            texto = texto.replace(",", "")   # vírgulas como milhar
        else:
            texto = texto.replace(",", ".")  # vírgula decimal
    elif texto.count(".") > 1:
        texto = texto.replace(".", "")       # pontos como milhar

    try:
        return float(texto)
    except ValueError:
        return float("nan")


def converter_numerico(serie: pd.Series) -> pd.Series:
    """Converte uma coluna de texto em números, aceitando formato brasileiro."""
    return serie.map(_parse_numero).astype(float)


def preparar_numericos(df: pd.DataFrame) -> pd.DataFrame:
    """Converte as colunas numéricas conhecidas que existirem no DataFrame."""
    df = df.copy()
    for coluna in COLUNAS_NUMERICAS:
        if coluna in df.columns:
            df[coluna] = converter_numerico(df[coluna])
    return df