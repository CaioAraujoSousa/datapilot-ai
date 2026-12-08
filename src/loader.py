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
    # sem nenhum separador: arquivo de uma única coluna
    return melhor if candidatos[melhor] > 0 else ","


def carregar_csv(arquivo) -> pd.DataFrame:
    """Lê um CSV com encoding e separador detectados automaticamente.

    Todas as colunas voltam como texto; a conversão dos números é feita
    separadamente por `preparar_numericos`.
    """
    if hasattr(arquivo, "seek"):
        arquivo.seek(0)
    conteudo = arquivo.read()
    if isinstance(conteudo, str):
        texto = conteudo
    else:
        texto = _decodificar(conteudo)

    if not texto.strip():
        raise ValueError("O arquivo está vazio.")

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

# ---------- Excel ----------

EXTENSOES_CSV = (".csv", ".txt", ".tsv")
EXTENSOES_EXCEL = (".xlsx", ".xlsm")
_PROCURA_CABECALHO = 30   # quantas linhas olhar em busca do cabeçalho


def _ler_bytes(arquivo) -> bytes:
    if hasattr(arquivo, "seek"):
        arquivo.seek(0)
    conteudo = arquivo.read()
    return conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo


def _abrir_excel(arquivo) -> pd.ExcelFile:
    try:
        return pd.ExcelFile(io.BytesIO(_ler_bytes(arquivo)), engine="openpyxl")
    except Exception as erro:
        raise ValueError(
            "Não foi possível abrir o arquivo Excel. Ele pode estar corrompido, "
            f"protegido por senha ou não ser um .xlsx ({type(erro).__name__})."
        ) from erro


def listar_abas(arquivo) -> list[str]:
    """Nomes das abas de um arquivo Excel."""
    return list(_abrir_excel(arquivo).sheet_names)


def _parece_numero(valor) -> bool:
    return pd.notna(_parse_numero(valor))


def _detectar_cabecalho(bruto: pd.DataFrame) -> int:
    """Posição (0, 1, 2...) da linha que parece ser o cabeçalho.

    Cabeçalho = primeira linha bem preenchida (comparada à largura da tabela),
    formada por textos diferentes entre si e que não são números.
    Títulos e subtítulos acima da tabela têm poucas células preenchidas.
    """
    preenchidas = bruto.notna().sum(axis=1)
    minimo = max(1, 0.6 * preenchidas.max())
    for posicao in range(min(len(bruto) - 1, _PROCURA_CABECALHO)):
        valores = bruto.iloc[posicao].dropna()
        if len(valores) < minimo:
            continue
        textos = [v for v in valores if isinstance(v, str) and not _parece_numero(v)]
        if len(textos) >= 0.8 * len(valores) and valores.astype(str).nunique() == len(valores):
            return posicao
    return 0


def _nomes_unicos(linha: pd.Series) -> list[str]:
    """Nomes de coluna sem espaços, sem vazios e sem repetições."""
    nomes, usados = [], set()
    for numero, valor in enumerate(linha, start=1):
        base = "" if pd.isna(valor) else str(valor).strip()
        nome = base or f"Coluna_{numero}"
        candidato, sufixo = nome, 1
        while candidato in usados:
            sufixo += 1
            candidato = f"{nome}_{sufixo}"
        usados.add(candidato)
        nomes.append(candidato)
    return nomes


class _AbaSemDados(ValueError):
    """A aba existe, mas não tem uma tabela utilizável."""


def _ler_aba(excel: pd.ExcelFile, nome_aba: str, linha_cabecalho: int | None) -> pd.DataFrame:
    bruto = pd.read_excel(excel, sheet_name=nome_aba, header=None, dtype=object)
    bruto = bruto.dropna(how="all").dropna(axis=1, how="all")
    if bruto.empty:
        raise _AbaSemDados(f"A aba '{nome_aba}' não contém dados.")

    rotulos = list(bruto.index)   # o rótulo + 1 é o número da linha no Excel
    if linha_cabecalho is None:
        posicao = _detectar_cabecalho(bruto)
    elif linha_cabecalho - 1 in rotulos:
        posicao = rotulos.index(linha_cabecalho - 1)
    else:
        raise ValueError(f"A linha {linha_cabecalho} está vazia ou não existe na aba '{nome_aba}'.")

    dados = bruto.iloc[posicao + 1:].copy()
    if dados.empty:
        raise _AbaSemDados(f"A aba '{nome_aba}' tem cabeçalho, mas nenhuma linha de dados.")
    dados.columns = _nomes_unicos(bruto.iloc[posicao])
    dados = dados.reset_index(drop=True).infer_objects()
    dados.attrs.update(aba=nome_aba, linha_cabecalho=rotulos[posicao] + 1)
    return dados


def carregar_excel(arquivo, aba: str | None = None, linha_cabecalho: int | None = None) -> pd.DataFrame:
    """Lê uma aba de um arquivo Excel (.xlsx) e devolve a tabela de dados.

    - Sem `aba`, usa a primeira aba que tiver uma tabela (capas e abas vazias
      são puladas).
    - Ignora linhas e colunas totalmente vazias.
    - Acha o cabeçalho sozinho, mesmo com títulos acima da tabela; se errar,
      informe `linha_cabecalho` (número da linha no Excel, começando em 1).
    - Os tipos do Excel (números, datas, sim/não) são mantidos.
    """
    excel = _abrir_excel(arquivo)
    abas = excel.sheet_names
    if aba is not None and aba not in abas:
        raise ValueError(f"A aba '{aba}' não existe. Abas disponíveis: {', '.join(abas)}.")

    if aba is not None:
        return _ler_aba(excel, aba, linha_cabecalho)

    reserva = None   # aba de uma coluna só: serve se não houver nada melhor
    erro = None
    for nome_aba in abas:
        try:
            dados = _ler_aba(excel, nome_aba, linha_cabecalho)
        except _AbaSemDados as e:
            erro = e
            continue
        if dados.shape[1] >= 2:
            return dados
        reserva = dados if reserva is None else reserva

    if reserva is not None:
        return reserva
    if len(abas) == 1 and erro is not None:
        raise erro
    raise ValueError("O arquivo Excel não contém dados.")


def carregar_arquivo(arquivo, nome: str, aba: str | None = None, linha_cabecalho: int | None = None) -> pd.DataFrame:
    """Porta de entrada única: escolhe CSV ou Excel pela extensão do arquivo."""
    nome_minusculo = nome.lower()
    if nome_minusculo.endswith(EXTENSOES_CSV):
        return carregar_csv(arquivo)
    if nome_minusculo.endswith(EXTENSOES_EXCEL):
        return carregar_excel(arquivo, aba=aba, linha_cabecalho=linha_cabecalho)
    if nome_minusculo.endswith(".xls"):
        raise ValueError("O formato .xls (Excel antigo) não é suportado. Salve o arquivo como .xlsx e tente de novo.")
    raise ValueError("Formato não suportado. Envie um arquivo .csv ou .xlsx.")