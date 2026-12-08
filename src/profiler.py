import re
import unicodedata
from dataclasses import asdict, dataclass, field

import pandas as pd

from src.loader import converter_numerico

TIPOS_NUMERICOS = ("inteiro", "decimal", "monetario", "percentual")

_AMOSTRA_MAX = 2000      # quantos valores usar para decidir o tipo de uma coluna
_LIMIAR = 0.9            # fração mínima de valores que precisa "caber" no tipo
_NULOS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "#n/d", "#n/a", "n/d", "s/d"}
_BOOLEANOS = {
    "sim": True, "verdadeiro": True, "true": True, "yes": True,
    "não": False, "nao": False, "falso": False, "false": False, "no": False,
}

_TOKENS_ID = {"id", "codigo", "cod", "matricula", "cpf", "cnpj", "cep", "telefone",
              "fone", "celular", "protocolo", "sku", "ean", "rg"}
_TOKENS_DINHEIRO = {"valor", "preco", "receita", "faturamento", "custo", "despesa",
                    "salario", "lucro", "pagamento", "reais", "brl"}
_TOKENS_CONTAGEM = {"quantidade", "qtd", "qtde", "numero", "num", "contagem"}
_TOKENS_PERIODO = {"ano", "mes", "semestre", "trimestre", "semana", "dia", "turma",
                   "serie", "periodo"}

_HORA = r"([ T]\d{1,2}:\d{2}(:\d{2})?)?"
_RE_DATA = re.compile(
    rf"^\d{{4}}-\d{{1,2}}-\d{{1,2}}{_HORA}$|^\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}{_HORA}$"
)


@dataclass
class PerfilColuna:
    nome: str
    tipo: str
    nulos: int
    percentual_nulos: float
    unicos: int
    invalidos: int = 0
    exemplos: list[str] = field(default_factory=list)
    estatisticas: dict = field(default_factory=dict)


@dataclass
class PerfilDataset:
    linhas: int
    colunas: list[PerfilColuna]
    linhas_duplicadas: int = 0

    def coluna(self, nome: str) -> PerfilColuna:
        for coluna in self.colunas:
            if coluna.nome == nome:
                return coluna
        raise KeyError(nome)

    def nomes(self, *tipos: str) -> list[str]:
        """Nomes das colunas dos tipos pedidos (todas, se nenhum tipo for dado)."""
        return [c.nome for c in self.colunas if not tipos or c.tipo in tipos]

    @property
    def numericas(self) -> list[str]:
        return self.nomes(*TIPOS_NUMERICOS)

    def como_dict(self) -> dict:
        return asdict(self)


# ---------- utilidades ----------

def _tokens(nome) -> set[str]:
    """Quebra 'ValorTotal' / 'Valor_Total' / 'Preço unit.' em palavras minúsculas sem acento."""
    separado = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(nome))
    sem_acento = unicodedata.normalize("NFKD", separado).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z0-9]+", sem_acento.lower()))


def _como_texto(serie: pd.Series) -> pd.Series:
    """Texto sem espaços nas pontas; vazio e marcadores como 'N/D' viram ausente."""
    def limpar(valor):
        if pd.isna(valor):
            return float("nan")
        texto = str(valor).strip()
        return float("nan") if texto.lower() in _NULOS else texto
    return serie.map(limpar)


def _amostra(serie: pd.Series) -> pd.Series:
    if len(serie) <= _AMOSTRA_MAX:
        return serie
    return serie.sample(_AMOSTRA_MAX, random_state=0)


def _eh_sequencia(valores: pd.Series) -> bool:
    """True para 1, 2, 3, 4... (numeração de linhas, começando em 0 ou 1)."""
    if len(valores) < 10 or not valores.is_unique or valores.min() not in (0, 1):
        return False
    return bool((valores.sort_values().diff().dropna() == 1).all())


def _tipo_numerico(nome, valores: pd.Series, moeda=False, percentual=False) -> str:
    tokens = _tokens(nome)
    sem_nulos = valores.dropna()
    inteiro = bool((sem_nulos % 1 == 0).all())
    if percentual:
        return "percentual"
    if moeda or (tokens & _TOKENS_DINHEIRO and not tokens & _TOKENS_CONTAGEM):
        return "monetario"
    if inteiro:
        if tokens & _TOKENS_ID or _eh_sequencia(sem_nulos):
            return "identificador"
        if tokens & _TOKENS_PERIODO:
            return "categorico"
        return "inteiro"
    return "decimal"


# ---------- classificação ----------

def _converter_datas(serie: pd.Series) -> pd.Series:
    """Converte texto em data: ISO (2026-10-02) como ano-mês-dia e o resto como dia/mês/ano.

    Os dois formatos são tratados em separado porque `dayfirst=True` também
    inverteria o mês e o dia de uma data ISO.
    """
    eh_iso = serie.str.match(r"^\d{4}-").fillna(False).astype(bool)
    iso = pd.to_datetime(serie.where(eh_iso), errors="coerce", format="ISO8601")
    brasileiras = pd.to_datetime(serie.where(~eh_iso), dayfirst=True, errors="coerce", format="mixed")
    return iso.fillna(brasileiras)


def _classificar(nome, original: pd.Series) -> tuple[pd.Series, str]:
    """Devolve (série convertida, tipo) para uma coluna."""
    if pd.api.types.is_bool_dtype(original):
        return original.astype("boolean"), "booleano"
    if pd.api.types.is_datetime64_any_dtype(original):
        return original, "data"
    if pd.api.types.is_numeric_dtype(original):
        valores = original.astype(float)
        return valores, _tipo_numerico(nome, valores)

    serie = _como_texto(original)
    nao_nulos = serie.dropna()
    if nao_nulos.empty:
        return serie, "vazio"
    amostra = _amostra(nao_nulos)
    minusculas = amostra.str.lower()

    # booleano (só palavras, para não confundir 0/1 com número)
    if set(minusculas.unique()) <= set(_BOOLEANOS):
        convertida = serie.str.lower().map(_BOOLEANOS).astype("boolean")
        return convertida, "booleano"

    # data
    if amostra.str.match(_RE_DATA).mean() >= _LIMIAR:
        return _converter_datas(serie), "data"

    # número (com cuidado para não destruir códigos como "00123" ou CPFs)
    percentual = amostra.str.endswith("%").mean() >= _LIMIAR
    moeda = amostra.str.contains(r"R\$|€|\$", regex=True).mean() >= 0.5
    parece_codigo = (
        amostra.str.match(r"^0\d+$").any()
        or amostra.str.fullmatch(r"\d{11,}").mean() >= _LIMIAR
    )
    base = serie.str.replace("%", "", regex=False) if percentual else serie
    if not parece_codigo:
        amostra_base = amostra.str.replace("%", "", regex=False) if percentual else amostra
        if converter_numerico(amostra_base).notna().mean() >= _LIMIAR:
            numeros = converter_numerico(base)
            tipo = _tipo_numerico(nome, numeros, moeda=moeda, percentual=percentual)
            if tipo in ("inteiro", "identificador", "categorico"):
                numeros = numeros.astype("Int64")
            return numeros, tipo

    # texto
    comprimento_medio = nao_nulos.str.len().mean()
    unicos = nao_nulos.nunique()
    if comprimento_medio > 60:
        return serie, "texto"
    if _tokens(nome) & _TOKENS_ID or (len(nao_nulos) >= 10 and unicos / len(nao_nulos) >= _LIMIAR):
        return serie, "identificador"
    return serie, "categorico"


# ---------- estatísticas ----------

def _estatisticas(tipo: str, serie: pd.Series) -> dict:
    valores = serie.dropna()
    if valores.empty:
        return {}
    if tipo in TIPOS_NUMERICOS:
        v = valores.astype(float)
        desvio = v.std() if len(v) > 1 else None
        return {
            "min": float(v.min()), "max": float(v.max()), "soma": float(v.sum()),
            "media": float(v.mean()), "mediana": float(v.median()),
            "desvio": None if desvio is None else float(desvio),
            "q1": float(v.quantile(0.25)), "q3": float(v.quantile(0.75)),
        }
    if tipo == "data":
        return {
            "inicio": valores.min().strftime("%Y-%m-%d"),
            "fim": valores.max().strftime("%Y-%m-%d"),
            "dias": int((valores.max() - valores.min()).days),
        }
    if tipo == "categorico":
        topo = valores.astype(str).value_counts().head(5)
        return {"top": [{"valor": str(k), "quantidade": int(q)} for k, q in topo.items()]}
    if tipo == "booleano":
        return {"verdadeiros": int(valores.sum()), "falsos": int((~valores.astype(bool)).sum())}
    if tipo == "constante":
        return {"valor": str(valores.iloc[0])}
    return {}


# ---------- função principal ----------

def perfilar(df: pd.DataFrame) -> tuple[pd.DataFrame, PerfilDataset]:
    """Descobre o tipo de cada coluna, converte os dados e devolve (df tipado, perfil).

    Funciona com qualquer tabela: não assume nomes de colunas.
    """
    colunas_convertidas = {}
    perfis = []
    total = len(df)

    for nome in df.columns:
        original = df[nome]
        convertida, tipo = _classificar(nome, original)
        colunas_convertidas[nome] = convertida

        unicos = int(convertida.nunique())
        if unicos == 1 and tipo != "vazio":
            tipo = "constante"

        nulos_depois = int(convertida.isna().sum())
        nulos_antes = int(_como_texto(original).isna().sum())
        invalidos = max(nulos_depois - nulos_antes, 0) if tipo in (*TIPOS_NUMERICOS, "data", "booleano") else 0

        exemplos = [str(v) for v in original.dropna().astype(str).unique()[:3]]
        perfis.append(
            PerfilColuna(
                nome=str(nome),
                tipo=tipo,
                nulos=nulos_depois,
                percentual_nulos=round(nulos_depois / total * 100, 1) if total else 0.0,
                unicos=unicos,
                invalidos=invalidos,
                exemplos=exemplos,
                estatisticas=_estatisticas(tipo, convertida),
            )
        )

    tipado = pd.DataFrame(colunas_convertidas, index=df.index)
    return tipado, PerfilDataset(
        linhas=total, colunas=perfis, linhas_duplicadas=int(tipado.duplicated().sum())
    )