import re
from datetime import datetime
from fpdf import FPDF

from src.agent import RespostaAgente
from src.profiler import PerfilDataset


def _limpar_markdown_para_pdf(texto: str) -> str:
    """Remove marcações simples de Markdown (**negrito**, `código`, emojis) para fonte padrão PDF."""
    sem_negrito = re.sub(r"\*\*(.*?)\*\*", r"\1", texto)
    sem_italico = re.sub(r"\*(.*?)\*", r"\1", sem_negrito)
    sem_codigo = sem_italico.replace("`", "")
    # Converte para latin-1 substituindo caracteres fora da tabela (como emojis) para evitar erro na fonte Helvetica
    return sem_codigo.encode("latin-1", "replace").decode("latin-1")


def gerar_relatorio_markdown(
    nome_arquivo: str,
    perfil: PerfilDataset,
    insight_inicial: RespostaAgente | None = None,
    historico_chat: list[dict] | None = None,
) -> str:
    """Compila o diagnóstico do dataset, insights da IA e histórico de perguntas em Markdown."""
    agora = datetime.now().strftime("%d/%m/%Y às %H:%M")
    colunas_nulos = sum(1 for c in perfil.colunas if c.nulos > 0)

    linhas = [
        f" # Relatório Analítico — {nome_arquivo}",
        f"*Gerado pelo **DataPilot AI** em {agora}*",
        "",
        "---",
        "",
        "## 1. Resumo Estrutural da Base",
        f"- **Total de registros:** {perfil.linhas:,}".replace(",", "."),
        f"- **Total de colunas:** {len(perfil.colunas)}",
        f"- **Linhas duplicadas:** {perfil.linhas_duplicadas}",
        f"- **Colunas com valores ausentes:** {colunas_nulos}",
        "",
        "### Estrutura das Colunas",
        "| Coluna | Tipo Inferido | Únicos | Nulos (%) | Inválidos |",
        "|---|---|---:|---:|---:|",
    ]

    for col in perfil.colunas:
        linhas.append(
            f"| `{col.nome}` | {col.tipo} | {col.unicos} | {col.nulos} ({col.percentual_nulos}%) | {col.invalidos} |"
        )

    if insight_inicial and insight_inicial.texto:
        linhas.extend([
            "",
            "---",
            "",
            "## 2. Diagnóstico Executivo (IA)",
            insight_inicial.texto,
        ])

    if historico_chat:
        linhas.extend([
            "",
            "---",
            "",
            "## 3. Histórico de Consultas e Análises",
        ])
        for msg in historico_chat:
            if msg["role"] == "user":
                linhas.extend(["", f"### Pergunta: {msg['content']}"])
            else:
                linhas.extend(["", msg["content"]])

    linhas.extend([
        "",
        "---",
        "*Relatório gerado automaticamente pelo DataPilot AI.*",
    ])

    return "\n".join(linhas)


def gerar_relatorio_pdf(
    nome_arquivo: str,
    perfil: PerfilDataset,
    insight_inicial: RespostaAgente | None = None,
    historico_chat: list[dict] | None = None,
) -> bytes:
    """Gera o relatório executivo em PDF (bytes) pronto para download."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    agora = datetime.now().strftime("%d/%m/%Y as %H:%M")
    colunas_nulos = sum(1 for c in perfil.colunas if c.nulos > 0)

    # Cabeçalho
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, _limpar_markdown_para_pdf(f"Relatorio Analitico - {nome_arquivo}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, f"Gerado pelo DataPilot AI em {agora}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    # Seção 1: Resumo Estrutural
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "1. Resumo Estrutural da Base", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    resumo_itens = [
        f"- Total de registros: {perfil.linhas:,}".replace(",", "."),
        f"- Total de colunas: {len(perfil.colunas)}",
        f"- Linhas duplicadas: {perfil.linhas_duplicadas}",
        f"- Colunas com valores ausentes: {colunas_nulos}",
    ]
    for item in resumo_itens:
        pdf.cell(0, 6, item, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Tabela simples de colunas
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(235, 238, 242)
    pdf.cell(65, 7, "Coluna", border=1, fill=True)
    pdf.cell(35, 7, "Tipo", border=1, fill=True)
    pdf.cell(30, 7, "Unicos", border=1, fill=True, align="R")
    pdf.cell(35, 7, "Nulos (%)", border=1, fill=True, align="R")
    pdf.cell(25, 7, "Invalidos", border=1, fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 9)
    for col in perfil.colunas:
        nome_col = _limpar_markdown_para_pdf(col.nome)[:32]
        pdf.cell(65, 6, nome_col, border=1)
        pdf.cell(35, 6, col.tipo, border=1)
        pdf.cell(30, 6, str(col.unicos), border=1, align="R")
        pdf.cell(35, 6, f"{col.nulos} ({col.percentual_nulos}%)", border=1, align="R")
        pdf.cell(25, 6, str(col.invalidos), border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    # Seção 2: Diagnóstico Executivo
    if insight_inicial and insight_inicial.texto:
        pdf.ln(6)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "2. Diagnostico Executivo (IA)", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 6, _limpar_markdown_para_pdf(insight_inicial.texto))

    # Seção 3: Histórico do Chat
    if historico_chat:
        pdf.ln(6)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "3. Historico de Consultas e Analises", new_x="LMARGIN", new_y="NEXT")
        for msg in historico_chat:
            pdf.ln(2)
            if msg["role"] == "user":
                pdf.set_font("Helvetica", "B", 10)
                pdf.multi_cell(0, 6, _limpar_markdown_para_pdf(f"Pergunta: {msg['content']}"))
            else:
                pdf.set_font("Helvetica", "", 10)
                pdf.multi_cell(0, 6, _limpar_markdown_para_pdf(msg["content"]))

    return bytes(pdf.output())