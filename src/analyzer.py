from typing import Literal
import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure


def _validar_coluna(df: pd.DataFrame, coluna: str) -> None:
    if coluna not in df.columns:
        disponiveis = ", ".join(df.columns)
        raise ValueError(f"A coluna '{coluna}' não existe. Colunas disponíveis: {disponiveis}.")


def _serializar_valor(valor):
    """Converte tipos do Pandas/NumPy/Timestamp para tipos nativos serializáveis em JSON."""
    if pd.isna(valor):
        return None
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    if hasattr(valor, "item"):
        return valor.item()
    return valor


def _df_para_registros(df: pd.DataFrame, limite: int = 25) -> list[dict]:
    """Converte as primeiras linhas de um DataFrame em lista de dicts limpa."""
    registros = []
    for _, linha in df.head(limite).iterrows():
        registros.append({str(col): _serializar_valor(val) for col, val in linha.items()})
    return registros


def resumo_estatistico(df: pd.DataFrame, coluna: str) -> dict:
    """Calcula estatísticas descritivas de uma coluna (numérica, data ou categórica)."""
    _validar_coluna(df, coluna)
    serie = df[coluna].dropna()

    resultado = {
        "coluna": coluna,
        "total_validos": int(len(serie)),
        "total_nulos": int(df[coluna].isna().sum()),
        "valores_unicos": int(serie.nunique()),
    }

    if serie.empty:
        return resultado

    if pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie):
        v = serie.astype(float)
        resultado.update({
            "soma": round(float(v.sum()), 4),
            "media": round(float(v.mean()), 4),
            "mediana": round(float(v.median()), 4),
            "minimo": round(float(v.min()), 4),
            "maximo": round(float(v.max()), 4),
            "desvio_padrao": round(float(v.std()), 4) if len(v) > 1 else 0.0,
        })
    elif pd.api.types.is_datetime64_any_dtype(serie):
        resultado.update({
            "data_inicial": serie.min().strftime("%Y-%m-%d"),
            "data_final": serie.max().strftime("%Y-%m-%d"),
            "intervalo_dias": int((serie.max() - serie.min()).days),
        })
    else:
        top = serie.astype(str).value_counts().head(10)
        resultado["top_frequencias"] = [
            {"valor": str(k), "contagem": int(v)} for k, v in top.items()
        ]

    return resultado


def agrupar_e_agregar(
    df: pd.DataFrame,
    coluna_grupo: str,
    coluna_valor: str | None = None,
    operacao: Literal["soma", "media", "contagem", "min", "max"] = "soma",
    top_n: int = 10,
) -> dict:
    """Agrupa o dataset por uma coluna categórica e aplica uma agregação."""
    _validar_coluna(df, coluna_grupo)

    if operacao == "contagem" or coluna_valor is None:
        agrupado = (
            df[coluna_grupo]
            .fillna("Não informado")
            .value_counts()
            .head(top_n)
            .reset_index()
        )
        agrupado.columns = [coluna_grupo, "contagem"]
        return {
            "grupo": coluna_grupo,
            "operacao": "contagem",
            "resultados": _df_para_registros(agrupado, limite=top_n),
        }

    _validar_coluna(df, coluna_valor)
    if not pd.api.types.is_numeric_dtype(df[coluna_valor]):
        raise ValueError(f"A coluna '{coluna_valor}' não é numérica para a operação '{operacao}'.")

    mapa_ops = {
        "soma": "sum",
        "media": "mean",
        "min": "min",
        "max": "max",
    }
    func_pandas = mapa_ops[operacao]

    agrupado = (
        df.dropna(subset=[coluna_valor])
        .assign(**{coluna_grupo: df[coluna_grupo].fillna("Não informado")})
        .groupby(coluna_grupo, as_index=False)[coluna_valor]
        .agg(func_pandas)
        .sort_values(coluna_valor, ascending=False)
        .head(top_n)
    )
    agrupado[coluna_valor] = agrupado[coluna_valor].round(4)

    return {
        "grupo": coluna_grupo,
        "metrica": coluna_valor,
        "operacao": operacao,
        "resultados": _df_para_registros(agrupado, limite=top_n),
    }


def filtrar_e_consultar(
    df: pd.DataFrame,
    coluna: str,
    operador: Literal["==", "!=", ">", ">=", "<", "<=", "contem"],
    valor: str | float | int,
    limite: int = 15,
) -> dict:
    """Filtra registros com base em uma condição e retorna o total encontrado + amostra."""
    _validar_coluna(df, coluna)
    serie = df[coluna]

    if operador == "contem":
        mascara = serie.astype(str).str.contains(str(valor), case=False, na=False, regex=False)
    else:
        if pd.api.types.is_numeric_dtype(serie):
            valor_comp = float(valor)
        elif pd.api.types.is_datetime64_any_dtype(serie):
            valor_comp = pd.to_datetime(valor)
        else:
            valor_comp = str(valor)

        if operador == "==":
            mascara = serie == valor_comp
        elif operador == "!=":
            mascara = serie != valor_comp
        elif operador == ">":
            mascara = serie > valor_comp
        elif operador == ">=":
            mascara = serie >= valor_comp
        elif operador == "<":
            mascara = serie < valor_comp
        elif operador == "<=":
            mascara = serie <= valor_comp
        else:
            raise ValueError(f"Operador '{operador}' inválido.")

    filtrado = df[mascara]
    return {
        "total_encontrado": int(len(filtrado)),
        "amostra_registros": _df_para_registros(filtrado, limite=limite),
    }


def analise_temporal(
    df: pd.DataFrame,
    coluna_data: str,
    coluna_valor: str | None = None,
    granularidade: Literal["dia", "semana", "mes", "ano"] = "mes",
    operacao: Literal["soma", "media", "contagem"] = "soma",
) -> dict:
    """Agrupa dados ao longo do tempo por dia, semana, mês ou ano."""
    _validar_coluna(df, coluna_data)
    if not pd.api.types.is_datetime64_any_dtype(df[coluna_data]):
        raise ValueError(f"A coluna '{coluna_data}' não é do tipo data.")

    freq_map = {"dia": "D", "semana": "W", "mes": "ME", "ano": "YE"}
    freq = freq_map[granularidade]

    temp = df.dropna(subset=[coluna_data]).copy()
    temp["_periodo"] = temp[coluna_data].dt.to_period(freq[0]).astype(str)

    if operacao == "contagem" or coluna_valor is None:
        serie_tempo = temp.groupby("_periodo", as_index=False).size()
        serie_tempo.columns = ["periodo", "contagem"]
    else:
        _validar_coluna(df, coluna_valor)
        func = "sum" if operacao == "soma" else "mean"
        serie_tempo = (
            temp.dropna(subset=[coluna_valor])
            .groupby("_periodo", as_index=False)[coluna_valor]
            .agg(func)
        )
        serie_tempo.columns = ["periodo", coluna_valor]
        serie_tempo[coluna_valor] = serie_tempo[coluna_valor].round(4)

    serie_tempo = serie_tempo.sort_values("periodo")
    return {
        "coluna_data": coluna_data,
        "granularidade": granularidade,
        "operacao": operacao,
        "serie": _df_para_registros(serie_tempo, limite=60),
    }


def gerar_grafico(
    df: pd.DataFrame,
    tipo: Literal["bar", "line", "pie", "scatter", "histogram"],
    x: str,
    y: str | None = None,
    cor: str | None = None,
    titulo: str = "",
) -> Figure:
    """Gera um gráfico interativo Plotly a partir do DataFrame."""
    _validar_coluna(df, x)
    if y is not None:
        _validar_coluna(df, y)
    if cor is not None:
        _validar_coluna(df, cor)

    if tipo == "bar":
        if y is not None and pd.api.types.is_numeric_dtype(df[y]):
            dados = df.groupby(x, as_index=False)[y].sum().sort_values(y, ascending=False).head(20)
            return px.bar(dados, x=x, y=y, color=cor if cor in dados.columns else None, title=titulo, text_auto=True)
        contagem = df[x].fillna("Não informado").value_counts().head(20).reset_index()
        contagem.columns = [x, "Contagem"]
        return px.bar(contagem, x=x, y="Contagem", title=titulo, text_auto=True)

    if tipo == "line":
        if y is None:
            raise ValueError("Gráfico de linha ('line') exige o parâmetro 'y'.")
        dados = df.dropna(subset=[x, y]).groupby(x, as_index=False)[y].sum().sort_values(x)
        return px.line(dados, x=x, y=y, markers=True, title=titulo)

    if tipo == "pie":
        if y is not None and pd.api.types.is_numeric_dtype(df[y]):
            dados = df.groupby(x, as_index=False)[y].sum().sort_values(y, ascending=False).head(12)
            fig = px.pie(dados, names=x, values=y, title=titulo, hole=0.45)
        else:
            contagem = df[x].fillna("Não informado").value_counts().head(12).reset_index()
            contagem.columns = [x, "Contagem"]
            fig = px.pie(contagem, names=x, values="Contagem", title=titulo, hole=0.45)
        fig.update_traces(textposition="inside", texttemplate="%{label}<br>%{percent:.1%}")
        return fig

    if tipo == "scatter":
        if y is None:
            raise ValueError("Gráfico de dispersão ('scatter') exige o parâmetro 'y'.")
        return px.scatter(df, x=x, y=y, color=cor, title=titulo)

    if tipo == "histogram":
        return px.histogram(df, x=x, color=cor, title=titulo)

    raise ValueError(f"Tipo de gráfico '{tipo}' não suportado.")