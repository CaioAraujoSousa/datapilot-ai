import io
import os
import pandas as pd
import plotly.express as px
import streamlit as st

from src.agent import consultar_agente, gerar_insights_automaticos
from src.data_processor import (
    agrupar_soma,
    calcular_faturamento,
    calcular_quantidade_total,
    produto_maior_faturamento,
    produto_mais_vendido,
    vendedor_destaque,
)
from src.exporter import gerar_relatorio_markdown, gerar_relatorio_pdf
from src.loader import EXTENSOES_EXCEL, carregar_arquivo, listar_abas
from src.profiler import PerfilDataset, perfilar
from src.validator import colunas_ausentes, limpar_dados

st.set_page_config(
    page_title="DataPilot AI — Análise de Dados",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Estilização Minimalista (CSS) ----------
st.markdown(
    """
    <style>
        /* Evita que o header nativo do Streamlit corte o topo do conteúdo */
        header[data-testid="stHeader"] {
            background: transparent;
        }
        .block-container {
            padding-top: 3.6rem;
            padding-bottom: 2.5rem;
            max-width: 1180px;
        }
        /* Refinamento da Sidebar */
        section[data-testid="stSidebar"] {
            background-color: #11161D;
            border-right: 1px solid #21262D;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 2rem;
        }
        .sidebar-brand {
            font-size: 1.15rem;
            font-weight: 700;
            color: #F0F6FC;
            letter-spacing: -0.01em;
            margin-bottom: 0.15rem;
        }
        .sidebar-desc {
            font-size: 0.82rem;
            color: #8B949E;
            margin-bottom: 1.2rem;
        }
        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 0.8rem;
            font-weight: 500;
            color: #3FB950;
            margin-bottom: 0.35rem;
        }
        .status-dot {
            width: 7px;
            height: 7px;
            background-color: #3FB950;
            border-radius: 50%;
            display: inline-block;
        }
        .meta-line {
            font-size: 0.78rem;
            color: #8B949E;
            line-height: 1.45;
        }
        /* Cartões de métricas */
        div[data-testid="stMetric"] {
            background-color: #161B22;
            border: 1px solid #30363D;
            border-radius: 8px;
            padding: 14px 18px;
        }
        div[data-testid="stMetric"] label {
            color: #8B949E;
            font-size: 0.85rem;
            font-weight: 500;
        }
        /* Badge e subtítulo principal */
        .header-badge {
            display: inline-block;
            background-color: rgba(47, 129, 247, 0.12);
            color: #58A6FF;
            border: 1px solid rgba(47, 129, 247, 0.3);
            border-radius: 999px;
            padding: 3px 11px;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            margin-bottom: 0.5rem;
        }
        .header-subtitle {
            color: #8B949E;
            font-size: 1.02rem;
            margin-top: -0.35rem;
            margin-bottom: 1.5rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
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
            "Tipo Inferido": col.tipo,
            "Valores Únicos": col.unicos,
            "Nulos": f"{col.nulos} ({col.percentual_nulos}%)",
            "Inválidos": col.invalidos,
            "Exemplos": ", ".join(col.exemplos) if col.exemplos else "—",
        })
    return pd.DataFrame(linhas)


def _aplicar_estilo_grafico(fig):
    """Padroniza os gráficos Plotly com a paleta limpa da interface."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="sans-serif", size=12, color="#E6EDF3"),
        title_font=dict(size=15, color="#E6EDF3"),
        margin=dict(l=20, r=20, t=45, b=20),
    )
    return fig

# ---------- Barra Lateral (Configuração) ----------
with st.sidebar:
    st.markdown('<div class="sidebar-brand">DataPilot AI</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-desc">Workspace de Análise e IA</div>', unsafe_allow_html=True)

    chave_env_configurada = bool(os.getenv("GEMINI_API_KEY"))

    with st.container(border=True):
        st.markdown("**Configuração da API**")
        if chave_env_configurada:
            st.markdown(
                '<div class="status-pill"><span class="status-dot"></span>Chave ativa via ambiente</div>',
                unsafe_allow_html=True,
            )
            api_key_input = None
        else:
            api_key_input = st.text_input(
                "Gemini API Key",
                value="",
                type="password",
                placeholder="Cole sua chave AIza...",
                label_visibility="collapsed",
                help="Informe sua chave gratuita do Google AI Studio.",
            )
            st.markdown(
                '<div class="meta-line">Insira sua chave do Google AI Studio para habilitar o assistente.</div>',
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div class="meta-line" style="margin-top: 8px; border-top: 1px solid #21262D; padding-top: 8px;">'
            'Modelo: <strong>gemini-3.5-flash-lite</strong><br>'
            'Modo: Tool Calling determinístico'
            '</div>',
            unsafe_allow_html=True,
        )

    with st.container(border=True):
        st.markdown("**Formatos suportados**")
        st.markdown(
            '<div class="meta-line">'
            '• Planilhas CSV, TSV e TXT<br>'
            '• Pastas Excel (.xlsx e .xlsm)<br>'
            '• Exportação em Markdown e PDF'
            '</div>',
            unsafe_allow_html=True,
        )

    st.write("")
    if st.button("Limpar sessão de chat", use_container_width=True):
        st.session_state["mensagens_chat"] = []
        st.session_state["insight_inicial"] = None
        st.rerun()

st.markdown('<span class="header-badge">ANALYTICS & AI WORKSPACE</span>', unsafe_allow_html=True)
st.title("DataPilot AI")
st.markdown(
    '<p class="header-subtitle">Diagnóstico automatizado, exploração visual e análise conversacional de planilhas CSV e Excel.</p>',
    unsafe_allow_html=True,
)

arquivo = st.file_uploader(
    "Selecione uma planilha para iniciar",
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
                    "Planilha detectada (selecione a aba para análise):",
                    options=abas,
                )
            elif len(abas) == 1:
                aba_selecionada = abas[0]

        df, perfil = processar_upload(conteudo_bytes, nome_arquivo, aba_selecionada)

        chave_dataset = f"{nome_arquivo}:{aba_selecionada}:{len(df)}"
        if st.session_state.get("dataset_atual") != chave_dataset:
            st.session_state["dataset_atual"] = chave_dataset
            st.session_state["mensagens_chat"] = []
            st.session_state["insight_inicial"] = None

        info_aba = f" · Aba: {df.attrs['aba']} (cabeçalho na linha {df.attrs['linha_cabecalho']})" if df.attrs else ""
        st.caption(f"Base ativa: **{nome_arquivo}**{info_aba} · {perfil.linhas} registros · {len(perfil.colunas)} colunas")

        # ---------- Navegação Principal em Abas ----------
        aba_ia, aba_visual, aba_dados = st.tabs([
            "Assistente Analítico",
            "Exploração Visual",
            "Estrutura e Qualidade",
        ])

        # =========================================================
        # ABA 1: ASSISTENTE DE IA (INSIGHTS + CHAT)
        # =========================================================
        with aba_ia:
            col_titulo, col_botao = st.columns([3.2, 1])
            with col_titulo:
                st.subheader("Consulta em Linguagem Natural")
                st.caption("Faça perguntas sobre métricas, tendências ou peça gráficos específicos.")
            with col_botao:
                st.write("")
                gerar_resumo = st.button("Gerar diagnóstico automático", use_container_width=True, type="primary")

            if gerar_resumo:
                with st.spinner("Processando métricas e gerando diagnóstico..."):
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
                    st.markdown("#### Diagnóstico Executivo")
                    st.markdown(res_ini.texto)
                    for idx, fig in enumerate(res_ini.graficos):
                        st.plotly_chart(
                            _aplicar_estilo_grafico(fig),
                            use_container_width=True,
                            key=f"fig_inicial_{idx}",
                        )

            tem_conteudo_ia = bool(
                st.session_state.get("insight_inicial") or st.session_state.get("mensagens_chat")
            )
            if tem_conteudo_ia:
                nome_base = nome_arquivo.rsplit(".", 1)[0]
                conteudo_md = gerar_relatorio_markdown(
                    nome_arquivo=nome_arquivo,
                    perfil=perfil,
                    insight_inicial=st.session_state.get("insight_inicial"),
                    historico_chat=st.session_state.get("mensagens_chat"),
                )
                conteudo_pdf = gerar_relatorio_pdf(
                    nome_arquivo=nome_arquivo,
                    perfil=perfil,
                    insight_inicial=st.session_state.get("insight_inicial"),
                    historico_chat=st.session_state.get("mensagens_chat"),
                )
                dl1, dl2 = st.columns(2)
                with dl1:
                    st.download_button(
                        label="Exportar Relatório (.md)",
                        data=conteudo_md.encode("utf-8"),
                        file_name=f"relatorio_{nome_base}.md",
                        mime="text/markdown",
                        use_container_width=True,
                    )
                with dl2:
                    st.download_button(
                        label="Exportar Relatório (.pdf)",
                        data=conteudo_pdf,
                        file_name=f"relatorio_{nome_base}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )

            st.divider()

            for idx_msg, msg in enumerate(st.session_state.get("mensagens_chat", [])):
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
                    for idx_fig, fig in enumerate(msg.get("graficos", [])):
                        st.plotly_chart(
                            _aplicar_estilo_grafico(fig),
                            use_container_width=True,
                            key=f"chat_fig_{idx_msg}_{idx_fig}",
                        )

            pergunta = st.chat_input("Ex: Qual categoria lidera o volume total? Gere um gráfico comparativo.")
            if pergunta:
                st.session_state["mensagens_chat"].append({"role": "user", "content": pergunta, "graficos": []})
                with st.chat_message("user"):
                    st.markdown(pergunta)

                with st.chat_message("assistant"):
                    with st.spinner("Consultando dados..."):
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
                                    _aplicar_estilo_grafico(fig),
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
            st.subheader("Análise Comparativa por Dimensão")

            cols_categoricas = perfil.nomes("categorico", "booleano")
            cols_numericas = perfil.numericas
            cols_data = perfil.nomes("data")

            if cols_categoricas and cols_numericas:
                ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 1])
                with ctrl1:
                    dimensao = st.selectbox("Agrupar por:", options=cols_categoricas)
                with ctrl2:
                    metrica = st.selectbox("Métrica numérica:", options=cols_numericas)
                with ctrl3:
                    top_n = st.slider("Limite (Top N):", min_value=3, max_value=25, value=10)

                df_agrupado = agrupar_soma(df, grupo=dimensao, metrica=metrica).head(top_n)

                graf1, graf2 = st.columns(2)
                with graf1:
                    fig_bar = px.bar(
                        df_agrupado,
                        x=dimensao,
                        y=metrica,
                        title=f"{metrica} por {dimensao} (Top {top_n})",
                        text_auto=True,
                        color_discrete_sequence=["#2F81F7"],
                    )
                    st.plotly_chart(_aplicar_estilo_grafico(fig_bar), use_container_width=True)

                with graf2:
                    fig_pie = px.pie(
                        df_agrupado,
                        names=dimensao,
                        values=metrica,
                        title=f"Participação percentual — {metrica}",
                        hole=0.55,
                    )
                    fig_pie.update_traces(textposition="inside", texttemplate="%{label}<br>%{percent:.1%}")
                    st.plotly_chart(_aplicar_estilo_grafico(fig_pie), use_container_width=True)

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
                    color_discrete_sequence=["#2F81F7"],
                )
                st.plotly_chart(_aplicar_estilo_grafico(fig_contagem), use_container_width=True)
            else:
                st.info("Não foram encontradas colunas categóricas suficientes para gerar agrupamentos.")

            if cols_data and cols_numericas:
                st.divider()
                st.subheader("Série Temporal")
                t1, t2 = st.columns(2)
                with t1:
                    col_data = st.selectbox("Eixo temporal:", options=cols_data)
                with t2:
                    metrica_tempo = st.selectbox("Métrica no período:", options=cols_numericas, key="metrica_tempo")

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
                    color_discrete_sequence=["#2F81F7"],
                )
                st.plotly_chart(_aplicar_estilo_grafico(fig_linha), use_container_width=True)

        # =========================================================
        # ABA 3: DIAGNÓSTICO E PRÉVIA DOS DADOS
        # =========================================================
        with aba_dados:
            st.subheader("Indicadores Estruturais")
            colunas_com_nulos = sum(1 for c in perfil.colunas if c.nulos > 0)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Registros", f"{perfil.linhas:,}".replace(",", "."))
            m2.metric("Colunas", len(perfil.colunas))
            m3.metric("Linhas Duplicadas", perfil.linhas_duplicadas)
            m4.metric("Colunas com Nulos", colunas_com_nulos)

            with st.expander("Schema e inferência de tipos", expanded=True):
                st.dataframe(_tabela_perfil(perfil), use_container_width=True, hide_index=True)

            if not colunas_ausentes(df):
                df_vendas, relatorio = limpar_dados(df)
                avisos = relatorio.avisos()
                if avisos:
                    with st.expander(f"Alertas de integridade ({len(avisos)})"):
                        for aviso in avisos:
                            st.write(f"- {aviso}")

                st.divider()
                st.subheader("Indicadores Comerciais")
                v1, v2, v3, v4 = st.columns(4)
                v1.metric("Faturamento Total", f"R$ {calcular_faturamento(df_vendas):,.2f}")
                v1.caption(f"{calcular_quantidade_total(df_vendas)} unidades")

                mais_vendido = produto_mais_vendido(df_vendas)
                v2.metric("Mais Vendido (Volume)", mais_vendido.rotulo, f"{mais_vendido.valor} un.")

                melhor_vendedor = vendedor_destaque(df_vendas)
                v3.metric("Maior Receita (Vendedor)", melhor_vendedor.rotulo, f"R$ {melhor_vendedor.valor:,.2f}")

                maior_fat = produto_maior_faturamento(df_vendas)
                v4.metric("Maior Receita (Produto)", maior_fat.rotulo, f"R$ {maior_fat.valor:,.2f}")

            st.divider()
            st.subheader("Amostra dos Dados")
            st.dataframe(df.head(100), use_container_width=True)

    except Exception as erro:
        st.error(f"Não foi possível processar a planilha: {erro}")