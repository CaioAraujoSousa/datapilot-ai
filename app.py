import io
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from src.exporter import gerar_relatorio_markdown

from src.agent import consultar_agente, gerar_insights_automaticos
from src.data_processor import (
    agrupar_soma,
    calcular_faturamento,
    calcular_quantidade_total,
    produto_maior_faturamento,
    produto_mais_vendido,
    vendedor_destaque,
)
from src.loader import EXTENSOES_EXCEL, carregar_arquivo, listar_abas
from src.profiler import PerfilDataset, perfilar
from src.validator import colunas_ausentes, limpar_dados

st.set_page_config(
    page_title="DataPilot AI",
    page_icon="📊",
    layout="wide",
)


@st.cache_data(show_spinner="Lendo e analisando estrutura da planilha...")
def processar_upload(conteudo_bytes: bytes, nome_arquivo: str, aba: str | None) -> tuple[pd.DataFrame, PerfilDataset]:
    """Carrega o arquivo (CSV ou Excel) e executa o profiling automático em cache."""
    buffer = io.BytesIO(conteudo_bytes)
    df_bruto = carregar_arquivo(buffer, nome_arquivo, aba=aba)
    return perfilar(df_bruto)


def _tabela_perfil(perfil: PerfilDataset) -> pd.DataFrame:
    """Transforma o PerfilDataset em um DataFrame legível para exibição na UI."""
    linhas = []
    for col in perfil.colunas:
        linhas.append({
            "Coluna": col.nome,
            "Tipo Detectado": col.tipo,
            "Valores Únicos": col.unicos,
            "Nulos": f"{col.nulos} ({col.percentual_nulos}%)",
            "Inválidos": col.invalidos,
            "Exemplos": ", ".join(col.exemplos) if col.exemplos else "—",
        })
    return pd.DataFrame(linhas)


# ---------- Barra Lateral (Configuração da IA) ----------
with st.sidebar:
    st.header("⚙️ Configurações de IA")
    chave_env_configurada = bool(os.getenv("GEMINI_API_KEY"))

    if chave_env_configurada:
        st.success("✅ API Key carregada via `.env`")
        api_key_input = None
    else:
        api_key_input = st.text_input(
            "Gemini API Key",
            value="",
            type="password",
            placeholder="Cole sua chave AIza...",
            help="Informe sua chave do Google AI Studio ou configure GEMINI_API_KEY no arquivo .env.",
        )

    st.caption("Modelo ativo: `gemini-3.5-flash-lite` com Tool Calling.")
    st.divider()
    if st.button("🗑️ Limpar histórico do chat", use_container_width=True):
        st.session_state["mensagens_chat"] = []
        st.session_state["insight_inicial"] = None
        st.rerun()

# ---------- Cabeçalho ----------
st.title("📊 DataPilot AI")
st.subheader("Seu assistente inteligente para análise de dados")
st.write("Envie uma planilha **CSV** ou **Excel (.xlsx)** para conversar com seus dados, gerar insights e criar gráficos.")

arquivo = st.file_uploader(
    "Selecione sua planilha",
    type=["csv", "tsv", "txt", "xlsx", "xlsm"],
)

if arquivo is not None:
    try:
        conteudo_bytes = arquivo.getvalue()
        nome_arquivo = arquivo.name
        aba_selecionada = None

        if nome_arquivo.lower().endswith(EXTENSOES_EXCEL):
            abas = listar_abas(io.BytesIO(conteudo_bytes))
            if len(abas) > 1:
                aba_selecionada = st.selectbox(
                    "📑 Este arquivo Excel possui múltiplas abas. Selecione qual deseja analisar:",
                    options=abas,
                )
            elif len(abas) == 1:
                aba_selecionada = abas[0]

        df, perfil = processar_upload(conteudo_bytes, nome_arquivo, aba_selecionada)

        # Reseta o estado do chat se o usuário trocar de arquivo ou de aba
        chave_dataset = f"{nome_arquivo}:{aba_selecionada}:{len(df)}"
        if st.session_state.get("dataset_atual") != chave_dataset:
            st.session_state["dataset_atual"] = chave_dataset
            st.session_state["mensagens_chat"] = []
            st.session_state["insight_inicial"] = None

        info_aba = f" (aba **{df.attrs['aba']}**, cabeçalho na linha {df.attrs['linha_cabecalho']})" if df.attrs else ""
        st.success(f"Planilha **{nome_arquivo}** carregada com sucesso{info_aba}!")

        # ---------- Navegação Principal em Abas ----------
        aba_ia, aba_visual, aba_dados = st.tabs([
            "🤖 Assistente IA & Insights",
            "📈 Exploração Visual",
            "🔍 Diagnóstico & Dados",
        ])

        # =========================================================
        # ABA 1: ASSISTENTE DE IA (INSIGHTS + CHAT)
        # =========================================================
        with aba_ia:
            col_titulo, col_botao = st.columns([3, 1])
            with col_titulo:
                st.subheader("Converse com sua planilha")
            with col_botao:
                gerar_resumo = st.button("✨ Gerar Insights Automáticos", use_container_width=True, type="primary")

            if gerar_resumo:
                with st.spinner("Analisando padrões e calculando métricas..."):
                    try:
                        res_inicial = gerar_insights_automaticos(
                            df=df,
                            perfil=perfil,
                            nome_arquivo=nome_arquivo,
                            api_key=api_key_input,
                        )
                        st.session_state["insight_inicial"] = res_inicial
                    except ValueError as ve:
                        st.warning(str(ve))
                    except Exception:
                        st.error("Não foi possível concluir a análise com a IA no momento. Verifique sua conexão ou chave de API e tente novamente.")

            if st.session_state.get("insight_inicial"):
                res_ini = st.session_state["insight_inicial"]
                with st.container(border=True):
                    st.markdown("### 📌 Diagnóstico Executivo")
                    st.markdown(res_ini.texto)
                    for idx, fig in enumerate(res_ini.graficos):
                        st.plotly_chart(fig, use_container_width=True, key=f"fig_inicial_{idx}")

            st.divider()

            tem_conteudo_ia = bool(
                st.session_state.get("insight_inicial") or st.session_state.get("mensagens_chat")
            )
            if tem_conteudo_ia:
                conteudo_md = gerar_relatorio_markdown(
                    nome_arquivo=nome_arquivo,
                    perfil=perfil,
                    insight_inicial=st.session_state.get("insight_inicial"),
                    historico_chat=st.session_state.get("mensagens_chat"),
                )
                nome_base = nome_arquivo.rsplit(".", 1)[0]
                st.download_button(
                    label="📥 Baixar Relatório Completo (.md)",
                    data=conteudo_md.encode("utf-8"),
                    file_name=f"relatorio_{nome_base}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            # Histórico do Chat
            for idx_msg, msg in enumerate(st.session_state.get("mensagens_chat", [])):
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
                    for idx_fig, fig in enumerate(msg.get("graficos", [])):
                        st.plotly_chart(fig, use_container_width=True, key=f"chat_fig_{idx_msg}_{idx_fig}")

            pergunta = st.chat_input("Pergunte algo sobre os dados (ex: Qual categoria lidera? Gere um gráfico...)")
            if pergunta:
                st.session_state["mensagens_chat"].append({"role": "user", "content": pergunta, "graficos": []})
                with st.chat_message("user"):
                    st.markdown(pergunta)

                with st.chat_message("assistant"):
                    with st.spinner("Consultando dados e gerando resposta..."):
                        try:
                            resposta = consultar_agente(
                                pergunta=pergunta,
                                df=df,
                                perfil=perfil,
                                nome_arquivo=nome_arquivo,
                                historico=st.session_state["mensagens_chat"][:-1],
                                api_key=api_key_input,
                            )
                            st.markdown(resposta.texto)
                            for idx_fig, fig in enumerate(resposta.graficos):
                                st.plotly_chart(
                                    fig,
                                    use_container_width=True,
                                    key=f"novo_fig_{len(st.session_state['mensagens_chat'])}_{idx_fig}",
                                )
                            st.session_state["mensagens_chat"].append({
                                "role": "assistant",
                                "content": resposta.texto,
                                "graficos": resposta.graficos,
                            })
                        except ValueError as ve:
                            st.warning(str(ve))
                        except Exception:
                            st.error("Não foi possível concluir a análise com a IA no momento. Verifique sua conexão ou chave de API e tente novamente.")

        # =========================================================
        # ABA 2: EXPLORAÇÃO VISUAL DINÂMICA
        # =========================================================
        with aba_visual:
            st.subheader("📈 Exploração Visual Dinâmica")

            cols_categoricas = perfil.nomes("categorico", "booleano")
            cols_numericas = perfil.numericas
            cols_data = perfil.nomes("data")

            if cols_categoricas and cols_numericas:
                ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 1])
                with ctrl1:
                    dimensao = st.selectbox("Agrupar por (Categoria):", options=cols_categoricas)
                with ctrl2:
                    metrica = st.selectbox("Métrica numérica (Soma):", options=cols_numericas)
                with ctrl3:
                    top_n = st.slider("Top N itens:", min_value=3, max_value=25, value=10)

                df_agrupado = agrupar_soma(df, grupo=dimensao, metrica=metrica).head(top_n)

                graf1, graf2 = st.columns(2)
                with graf1:
                    fig_bar = px.bar(
                        df_agrupado,
                        x=dimensao,
                        y=metrica,
                        title=f"{metrica} por {dimensao} (Top {top_n})",
                        text_auto=True,
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)

                with graf2:
                    fig_pie = px.pie(
                        df_agrupado,
                        names=dimensao,
                        values=metrica,
                        title=f"Participação percentual de {metrica}",
                        hole=0.5,
                    )
                    fig_pie.update_traces(textposition="inside", texttemplate="%{label}<br>%{percent:.1%}")
                    st.plotly_chart(fig_pie, use_container_width=True)

            elif cols_categoricas:
                dimensao = st.selectbox("Contar registros por:", options=cols_categoricas)
                contagem = df[dimensao].fillna("Não informado").value_counts().reset_index()
                contagem.columns = [dimensao, "Quantidade"]
                fig_contagem = px.bar(
                    contagem.head(15),
                    x=dimensao,
                    y="Quantidade",
                    title=f"Distribuição por {dimensao}",
                    text_auto=True,
                )
                st.plotly_chart(fig_contagem, use_container_width=True)
            else:
                st.info("Não foram encontradas colunas categóricas suficientes para gerar agrupamentos automáticos.")

            if cols_data and cols_numericas:
                st.divider()
                st.subheader("📅 Evolução ao Longo do Tempo")
                t1, t2 = st.columns(2)
                with t1:
                    col_data = st.selectbox("Coluna de Data:", options=cols_data)
                with t2:
                    metrica_tempo = st.selectbox("Métrica no Tempo:", options=cols_numericas, key="metrica_tempo")

                df_tempo = (
                    df.dropna(subset=[col_data, metrica_tempo])
                    .groupby(col_data, as_index=False)[metrica_tempo]
                    .sum()
                    .sort_values(col_data)
                )
                fig_linha = px.line(
                    df_tempo,
                    x=col_data,
                    y=metrica_tempo,
                    markers=True,
                    title=f"Evolução de {metrica_tempo} por {col_data}",
                )
                st.plotly_chart(fig_linha, use_container_width=True)

        # =========================================================
        # ABA 3: DIAGNÓSTICO E PRÉVIA DOS DADOS
        # =========================================================
        with aba_dados:
            st.subheader("🧭 Diagnóstico Geral da Planilha")
            colunas_com_nulos = sum(1 for c in perfil.colunas if c.nulos > 0)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total de Registros", f"{perfil.linhas:,}".replace(",", "."))
            m2.metric("Total de Colunas", len(perfil.colunas))
            m3.metric("Linhas Duplicadas", perfil.linhas_duplicadas)
            m4.metric("Colunas com Nulos", colunas_com_nulos)

            with st.expander("🔍 Detalhes das colunas e tipos inferidos", expanded=True):
                st.dataframe(_tabela_perfil(perfil), use_container_width=True, hide_index=True)

            if not colunas_ausentes(df):
                df_vendas, relatorio = limpar_dados(df)
                avisos = relatorio.avisos()
                if avisos:
                    with st.expander(f"⚠️ Avisos de auditoria de vendas ({len(avisos)})"):
                        for aviso in avisos:
                            st.write(f"- {aviso}")

                st.divider()
                st.subheader("💰 Indicadores Rápidos de Vendas")
                v1, v2, v3, v4 = st.columns(4)
                v1.metric("Faturamento Total", f"R$ {calcular_faturamento(df_vendas):,.2f}")
                v1.caption(f"Total de {calcular_quantidade_total(df_vendas)} unidades")

                mais_vendido = produto_mais_vendido(df_vendas)
                v2.metric("Produto Mais Vendido", mais_vendido.rotulo, f"{mais_vendido.valor} un.")

                melhor_vendedor = vendedor_destaque(df_vendas)
                v3.metric("Vendedor Destaque", melhor_vendedor.rotulo, f"R$ {melhor_vendedor.valor:,.2f}")

                maior_fat = produto_maior_faturamento(df_vendas)
                v4.metric("Maior Faturamento (Produto)", maior_fat.rotulo, f"R$ {maior_fat.valor:,.2f}")

            st.divider()
            st.subheader("📋 Prévia dos dados tratados")
            st.dataframe(df.head(100), use_container_width=True)

    except Exception as erro:
        st.error(f"Não foi possível analisar a planilha: {erro}")