import io
import json

import pandas as pd

from src.loader import carregar_csv
from src.profiler import perfilar


def _perfil_de_csv(texto: str, encoding="utf-8"):
    df = carregar_csv(io.BytesIO(texto.encode(encoding)))
    return perfilar(df)


def _tipos(perfil):
    return {c.nome: c.tipo for c in perfil.colunas}


# ---------- três conjuntos de dados de áreas diferentes ----------

def test_vendas_exemplo():
    with open("data/exemplo_vendas.csv", "rb") as arquivo:
        _, perfil = perfilar(carregar_csv(arquivo))
    assert _tipos(perfil) == {
        "Data": "data",
        "Produto": "categorico",
        "Categoria": "categorico",
        "Vendedor": "categorico",
        "Quantidade": "inteiro",
        "Valor_Unitario": "monetario",
        "Valor_Total": "monetario",
    }


def _csv_rh():
    nomes = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gina", "Hugo", "Iara", "João", "Karen", "Luís"]
    linhas = ["Matricula;Nome;Departamento;Salario;Admissao;Ativo;Idade;Avaliacao;Bonus"]
    for i, nome in enumerate(nomes):
        departamento = ["Vendas", "TI", "RH"][i % 3]
        milhar, resto = divmod(3000 + i * 250, 1000)
        salario = f"R$ {milhar}.{resto:03d},00"           # formato brasileiro
        admissao = f"{10 + i}/03/2021"
        ativo = "Sim" if i % 4 else "Não"
        avaliacao = f"{7 + (i % 3) * 0.5:.1f}".replace(".", ",")
        linhas.append(
            ";".join([f"{i + 1:04d}", nome, departamento, salario, admissao, ativo,
                      str(25 + i % 7), avaliacao, f"{5 + i}%"])
        )
    return "\n".join(linhas)


def test_rh_com_formato_brasileiro():
    _, perfil = _perfil_de_csv(_csv_rh())
    assert _tipos(perfil) == {
        "Matricula": "identificador",   # zeros à esquerda: não pode virar número
        "Nome": "identificador",        # um valor diferente por linha
        "Departamento": "categorico",
        "Salario": "monetario",         # tem "R$"
        "Admissao": "data",
        "Ativo": "booleano",
        "Idade": "inteiro",
        "Avaliacao": "decimal",
        "Bonus": "percentual",
    }


def test_rh_converte_os_valores():
    df, _ = _perfil_de_csv(_csv_rh())
    assert df.loc[0, "Salario"] == 3000
    assert df.loc[1, "Salario"] == 3250
    assert df.loc[0, "Admissao"] == pd.Timestamp("2021-03-10")  # dia/mês/ano
    assert df.loc[0, "Matricula"] == "0001"                     # zeros preservados
    assert df.loc[0, "Bonus"] == 5


def _csv_notas():
    linhas = ["Aluno,Turma,Nota1,Nota2,Faltas,Situação"]
    for i in range(12):
        nota2 = "N/D" if i == 3 else f"{6 + (i % 4) * 0.8:.1f}"
        linhas.append(f"Aluno {i + 1},{'AB'[i % 2]},{5 + (i % 5) * 0.9:.1f},{nota2},{i % 6},{'Aprovado' if i % 3 else 'Recuperação'}")
    return "\n".join(linhas)


def test_notas_escolares():
    df, perfil = _perfil_de_csv(_csv_notas())
    tipos = _tipos(perfil)
    assert tipos["Aluno"] == "identificador"
    assert tipos["Turma"] == "categorico"
    assert tipos["Nota1"] == "decimal"
    assert tipos["Nota2"] == "decimal"
    assert tipos["Faltas"] == "inteiro"
    assert tipos["Situação"] == "categorico"
    assert perfil.coluna("Nota2").nulos == 1   # "N/D" foi tratado como ausente


# ---------- regras específicas ----------

def test_valores_invalidos_sao_contados():
    linhas = ["Valor"] + [str(i * 10) for i in range(1, 20)] + ["abc"]
    df, perfil = _perfil_de_csv("\n".join(linhas))
    coluna = perfil.coluna("Valor")
    assert coluna.tipo == "monetario"
    assert coluna.invalidos == 1
    assert pd.isna(df.loc[19, "Valor"])


def test_coluna_constante_e_vazia():
    texto = "Pais,Obs,Valor\n" + "\n".join(f"Brasil,,{i}" for i in range(1, 6))
    _, perfil = _perfil_de_csv(texto)
    assert perfil.coluna("Pais").tipo == "constante"
    assert perfil.coluna("Pais").estatisticas == {"valor": "Brasil"}
    assert perfil.coluna("Obs").tipo == "vazio"


def test_data_iso_e_data_brasileira():
    df_iso, _ = _perfil_de_csv("Data\n2026-10-02\n2026-10-03")
    assert df_iso.loc[0, "Data"] == pd.Timestamp("2026-10-02")
    df_br, _ = _perfil_de_csv("Data\n05/10/2026\n06/10/2026")
    assert df_br.loc[0, "Data"] == pd.Timestamp("2026-10-05")


def test_datas_iso_e_brasileiras_na_mesma_coluna():
    df, perfil = _perfil_de_csv("Data\n2026-10-02\n05/10/2026\n2026-10-31 14:30")
    assert perfil.coluna("Data").tipo == "data"
    assert list(df["Data"].dt.strftime("%Y-%m-%d")) == ["2026-10-02", "2026-10-05", "2026-10-31"]


def test_sequencia_numerica_e_identificador():
    texto = "N\n" + "\n".join(str(i) for i in range(1, 16))
    _, perfil = _perfil_de_csv(texto)
    assert perfil.coluna("N").tipo == "identificador"


def test_texto_longo():
    comentario = "Cliente relatou demora no atendimento e dificuldade para resolver o problema pelo telefone."
    texto = "Comentario\n" + "\n".join(f"{comentario} {i}" for i in range(5))
    _, perfil = _perfil_de_csv(texto)
    assert perfil.coluna("Comentario").tipo == "texto"


def test_dados_de_excel_ja_tipados():
    df = pd.DataFrame({
        "Mês": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]),
        "Receita": [1000.5, 2000.0, 1500.25],
        "Pedidos": [10, 20, 15],
        "Ativo": [True, False, True],
    })
    _, perfil = perfilar(df)
    assert _tipos(perfil) == {
        "Mês": "data", "Receita": "monetario", "Pedidos": "inteiro", "Ativo": "booleano",
    }


# ---------- estatísticas e perfil geral ----------

def test_estatisticas_numericas():
    _, perfil = _perfil_de_csv("Idade\n20\n30\n40\n50")
    est = perfil.coluna("Idade").estatisticas
    assert est["min"] == 20 and est["max"] == 50
    assert est["soma"] == 140
    assert est["media"] == 35
    assert est["mediana"] == 35


def test_estatisticas_de_data_e_categoria():
    _, perfil = _perfil_de_csv("Data,Cidade\n2026-01-01,Imperatriz\n2026-01-31,Imperatriz\n2026-01-15,Açailândia")
    assert perfil.coluna("Data").estatisticas == {"inicio": "2026-01-01", "fim": "2026-01-31", "dias": 30}
    assert perfil.coluna("Cidade").estatisticas["top"][0] == {"valor": "Imperatriz", "quantidade": 2}


def test_perfil_do_dataset():
    _, perfil = _perfil_de_csv("A,B\n1,x\n1,x\n2,y")
    assert perfil.linhas == 3
    assert perfil.linhas_duplicadas == 1
    assert perfil.numericas == ["A"]
    assert perfil.nomes("categorico") == ["B"]


def test_perfil_pode_virar_json():
    _, perfil = _perfil_de_csv(_csv_rh())
    texto = json.dumps(perfil.como_dict(), ensure_ascii=False)
    assert "Salario" in texto


def test_perfil_nao_assume_nomes_de_colunas():
    df = pd.DataFrame({"x1": ["a", "b", "a"], "x2": [1.5, 2.5, 3.5]})
    _, perfil = perfilar(df)
    assert _tipos(perfil) == {"x1": "categorico", "x2": "decimal"}