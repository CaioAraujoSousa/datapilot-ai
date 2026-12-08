from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from plotly.graph_objects import Figure

from src.agent import (
    RespostaAgente,
    _criar_ferramentas,
    _montar_system_instruction,
    consultar_agente,
    gerar_insights_automaticos,
)
from src.profiler import perfilar


@pytest.fixture
def dataset_perfilado():
    df_bruto = pd.DataFrame({
        "Data": ["2026-01-10", "2026-01-20", "2026-02-05"],
        "Categoria": ["Eletrônicos", "Móveis", "Eletrônicos"],
        "Valor": [1200.0, 800.0, 500.0],
    })
    return perfilar(df_bruto)


def test_erro_quando_sem_api_key(monkeypatch, dataset_perfilado):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    df, perfil = dataset_perfilado

    with pytest.raises(ValueError, match="Chave da Gemini API não encontrada"):
        consultar_agente("Qual o total?", df, perfil, "vendas.csv", api_key=None)


def test_montar_system_instruction_contem_metadados_e_regras(dataset_perfilado):
    _, perfil = dataset_perfilado
    prompt = _montar_system_instruction(perfil, "relatorio_q1.xlsx")

    assert "relatorio_q1.xlsx" in prompt
    assert "Eletrônicos" in prompt
    assert "SEGURANÇA" in prompt
    assert "criar_grafico" in prompt


def test_ferramentas_executam_e_tratam_erros(dataset_perfilado):
    df, _ = dataset_perfilado
    graficos: list[Figure] = []
    ferramentas = {fn.__name__: fn for fn in _criar_ferramentas(df, graficos)}

    # 1. Resumo estatístico válido
    res_stat = ferramentas["tool_resumo_estatistico"]("Valor")
    assert res_stat["soma"] == 2500.0

    # 2. Agrupamento válido
    res_grp = ferramentas["tool_agrupar_e_agregar"]("Categoria", "Valor", "soma")
    assert res_grp["resultados"][0]["Categoria"] == "Eletrônicos"
    assert res_grp["resultados"][0]["Valor"] == 1700.0

    # 3. Filtro válido
    res_flt = ferramentas["tool_filtrar_e_consultar"]("Categoria", "==", "Móveis")
    assert res_flt["total_encontrado"] == 1

    # 4. Análise temporal válida
    res_tmp = ferramentas["tool_analise_temporal"]("Data", "Valor", "mes", "soma")
    assert len(res_tmp["serie"]) == 2

    # 5. Geração de gráfico anexa Figure na lista
    res_graf = ferramentas["criar_grafico"]("bar", "Categoria", "Valor", titulo="Vendas")
    assert res_graf["status"] == "sucesso"
    assert len(graficos) == 1
    assert isinstance(graficos[0], Figure)

    # 6. Coluna inexistente devolve dict de erro em vez de lançar exceção não tratada
    res_erro = ferramentas["tool_resumo_estatistico"]("Coluna_Fantasma")
    assert "erro" in res_erro


@patch("src.agent.genai.Client")
def test_consultar_agente_com_mock(mock_client_cls, dataset_perfilado):
    df, perfil = dataset_perfilado

    mock_response = MagicMock()
    mock_response.text = "A categoria **Eletrônicos** lidera com **R$ 1.700,00**."
    mock_client_cls.return_value.models.generate_content.return_value = mock_response

    historico = [
        {"role": "user", "content": "Oi"},
        {"role": "assistant", "content": "Olá! Como posso ajudar?"},
    ]

    resposta = consultar_agente(
        pergunta="Qual categoria lidera?",
        df=df,
        perfil=perfil,
        nome_arquivo="vendas.csv",
        historico=historico,
        api_key="chave_falsa_para_teste",
    )

    assert isinstance(resposta, RespostaAgente)
    assert "Eletrônicos" in resposta.texto
    assert resposta.graficos == []
    mock_client_cls.assert_called_once_with(api_key="chave_falsa_para_teste")


@patch("src.agent.genai.Client")
def test_gerar_insights_automaticos_com_mock(mock_client_cls, dataset_perfilado):
    df, perfil = dataset_perfilado

    mock_response = MagicMock()
    mock_response.text = "Diagnóstico executivo concluído."
    mock_client_cls.return_value.models.generate_content.return_value = mock_response

    resposta = gerar_insights_automaticos(
        df=df,
        perfil=perfil,
        nome_arquivo="vendas.csv",
        api_key="chave_falsa_para_teste",
    )

    assert resposta.texto == "Diagnóstico executivo concluído."