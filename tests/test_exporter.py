import pandas as pd
from src.agent import RespostaAgente
from src.exporter import gerar_relatorio_markdown, gerar_relatorio_pdf
from src.profiler import perfilar


def test_gerar_relatorio_markdown_completo():
    df = pd.DataFrame({"Categoria": ["A", "B"], "Valor": [100.0, 200.0]})
    _, perfil = perfilar(df)

    insight = RespostaAgente(texto="A categoria B representa 66,7% do valor total.")
    historico = [
        {"role": "user", "content": "Qual a soma total?"},
        {"role": "assistant", "content": "A soma total é **300.0**."},
    ]

    relatorio = gerar_relatorio_markdown(
        nome_arquivo="teste.csv",
        perfil=perfil,
        insight_inicial=insight,
        historico_chat=historico,
    )

    def test_gerar_relatorio_pdf_valido():
        df = pd.DataFrame({"Categoria": ["A", "B"], "Valor": [100.0, 200.0]})
        _, perfil = perfilar(df)
        insight = RespostaAgente(texto="Resumo executivo **importante**.")

        pdf_bytes = gerar_relatorio_pdf("teste.csv", perfil, insight_inicial=insight)
        assert isinstance(pdf_bytes, bytes)
        assert pdf_bytes.startswith(b"%PDF")

    assert "# 📊 Relatório Analítico — teste.csv" in relatorio
    assert "| `Categoria` |" in relatorio
    assert "A categoria B representa 66,7%" in relatorio
    assert "### ❓ Pergunta: Qual a soma total?" in relatorio
    assert "A soma total é **300.0**." in relatorio