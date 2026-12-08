import io
from datetime import datetime

import pandas as pd
import pytest
from openpyxl import Workbook

from src.loader import carregar_arquivo, carregar_csv, carregar_excel, listar_abas
from src.profiler import perfilar


def _xlsx(preencher) -> io.BytesIO:
    """Cria um .xlsx em memória. `preencher(workbook)` monta as abas."""
    planilha = Workbook()
    preencher(planilha)
    arquivo = io.BytesIO()
    planilha.save(arquivo)
    arquivo.seek(0)
    return arquivo


def _tipos(perfil):
    return {c.nome: c.tipo for c in perfil.colunas}


# ---------- leitura básica ----------

def test_tabela_simples_mantem_os_tipos_do_excel():
    def montar(wb):
        ws = wb.active
        ws.append(["Data", "Cidade", "Pedidos", "Receita", "Pago"])
        ws.append([datetime(2026, 11, 1), "Imperatriz", 10, 1500.5, True])
        ws.append([datetime(2026, 11, 2), "Açailândia", 7, 980.0, False])

    df = carregar_excel(_xlsx(montar))
    assert list(df.columns) == ["Data", "Cidade", "Pedidos", "Receita", "Pago"]
    assert len(df) == 2
    assert df.loc[0, "Data"] == pd.Timestamp("2026-11-01")
    assert df.loc[0, "Receita"] == 1500.5

    _, perfil = perfilar(df)
    assert _tipos(perfil) == {
        "Data": "data", "Cidade": "categorico", "Pedidos": "inteiro",
        "Receita": "monetario", "Pago": "booleano",
    }


def test_titulos_acima_da_tabela_e_margens_vazias():
    def montar(wb):
        ws = wb.active
        ws["B1"] = "Relatório mensal de estoque"
        ws["B2"] = "Gerado em 03/12/2026"
        # linha 3 vazia; coluna A vazia (margem)
        ws.append([])
        ws.append([None, "Item", "Estoque", "Custo"])
        ws.append([None, "Parafuso", 120, 0.35])
        ws.append([None, "Porca", 300, 0.2])
        ws.append([None])
        ws.append([None, "Arruela", 80, 0.1])

    df = carregar_excel(_xlsx(montar))
    assert list(df.columns) == ["Item", "Estoque", "Custo"]
    assert list(df["Item"]) == ["Parafuso", "Porca", "Arruela"]
    assert df.attrs["linha_cabecalho"] == 4


def test_cabecalho_informado_manualmente():
    def montar(wb):
        ws = wb.active
        ws.append(["Texto solto", "outro texto", "mais um"])
        ws.append(["A", "B", "C"])
        ws.append([1, 2, 3])

    arquivo = _xlsx(montar)
    df = carregar_excel(arquivo, linha_cabecalho=2)
    assert list(df.columns) == ["A", "B", "C"]
    assert len(df) == 1


def test_nomes_vazios_e_repetidos_sao_corrigidos():
    def montar(wb):
        ws = wb.active
        ws.append(["Valor", None, "Valor", "Nome"])
        ws.append([1, 2, 3, "x"])

    df = carregar_excel(_xlsx(montar))
    assert list(df.columns) == ["Valor", "Coluna_2", "Valor_2", "Nome"]


def test_numeros_escritos_como_texto_sao_entendidos_pelo_perfil():
    def montar(wb):
        ws = wb.active
        ws.append(["Produto", "Valor"])
        for i in range(1, 6):
            ws.append([f"Item {i}", f"{i}.234,50"])  # texto como "1.234,50"

    df, perfil = perfilar(carregar_excel(_xlsx(montar)))
    assert _tipos(perfil)["Valor"] == "monetario"
    assert df.loc[0, "Valor"] == 1234.5


# ---------- abas ----------

def _duas_abas(wb):
    vazia = wb.active
    vazia.title = "Capa"
    dados = wb.create_sheet("Vendas")
    dados.append(["Produto", "Total"])
    dados.append(["A", 10])
    outra = wb.create_sheet("Metas")
    outra.append(["Mês", "Meta"])
    outra.append(["Jan", 500])


def test_listar_abas():
    assert listar_abas(_xlsx(_duas_abas)) == ["Capa", "Vendas", "Metas"]


def test_primeira_aba_com_dados_e_usada_por_padrao():
    df = carregar_excel(_xlsx(_duas_abas))
    assert list(df.columns) == ["Produto", "Total"]
    assert df.attrs["aba"] == "Vendas"


def test_capa_com_so_um_titulo_e_ignorada():
    def montar(wb):
        capa = wb.active
        capa.title = "Capa"
        capa["B2"] = "Controle de estoque"
        dados = wb.create_sheet("Dados")
        dados.append(["Item", "Qtd"])
        dados.append(["A", 1])

    assert carregar_excel(_xlsx(montar)).attrs["aba"] == "Dados"


def test_capa_de_varias_linhas_numa_coluna_perde_para_a_tabela():
    def montar(wb):
        capa = wb.active
        capa.title = "Capa"
        for texto in ["Título", "Subtítulo", "Autor"]:
            capa.append([texto])
        dados = wb.create_sheet("Dados")
        dados.append(["Item", "Qtd"])
        dados.append(["A", 1])

    assert carregar_excel(_xlsx(montar)).attrs["aba"] == "Dados"


def test_aba_pedida_sem_dados_da_erro_especifico():
    with pytest.raises(ValueError, match="não contém dados"):
        carregar_excel(_xlsx(_duas_abas), aba="Capa")


def test_escolher_aba_e_aba_inexistente():
    arquivo = _xlsx(_duas_abas)
    assert list(carregar_excel(arquivo, aba="Metas").columns) == ["Mês", "Meta"]
    with pytest.raises(ValueError, match="Abas disponíveis"):
        carregar_excel(arquivo, aba="Outra")


# ---------- erros ----------

def test_arquivo_sem_dados():
    with pytest.raises(ValueError, match="não contém dados"):
        carregar_excel(_xlsx(lambda wb: None))


def test_so_cabecalho():
    with pytest.raises(ValueError, match="nenhuma linha de dados"):
        carregar_excel(_xlsx(lambda wb: wb.active.append(["A", "B"])))


def test_arquivo_corrompido():
    with pytest.raises(ValueError, match="Não foi possível abrir"):
        carregar_excel(io.BytesIO(b"isto nao e um xlsx"))


# ---------- porta de entrada única ----------

def test_carregar_arquivo_escolhe_pelo_nome():
    csv = io.BytesIO("A;B\n1;2\n".encode("utf-8"))
    assert list(carregar_arquivo(csv, "dados.CSV").columns) == ["A", "B"]

    xlsx = _xlsx(_duas_abas)
    assert list(carregar_arquivo(xlsx, "dados.xlsx", aba="Vendas").columns) == ["Produto", "Total"]


def test_formatos_nao_suportados():
    with pytest.raises(ValueError, match="xls"):
        carregar_arquivo(io.BytesIO(b""), "antigo.xls")
    with pytest.raises(ValueError, match="Formato não suportado"):
        carregar_arquivo(io.BytesIO(b""), "documento.pdf")


def test_ler_o_mesmo_arquivo_duas_vezes():
    # o Streamlit reexecuta o script a cada clique, relendo o mesmo upload
    arquivo = _xlsx(_duas_abas)
    primeira = carregar_excel(arquivo, aba="Vendas")
    segunda = carregar_excel(arquivo, aba="Vendas")
    assert primeira.equals(segunda)

    csv = io.BytesIO("A;B\n1;2\n".encode("utf-8"))
    assert carregar_csv(csv).equals(carregar_csv(csv))