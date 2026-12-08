from datetime import datetime
from src.agent import RespostaAgente
from src.profiler import PerfilDataset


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
        f"# 📊 Relatório Analítico — {nome_arquivo}",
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
                linhas.extend(["", f"### ❓ Pergunta: {msg['content']}"])
            else:
                linhas.extend(["", msg["content"]])

    linhas.extend([
        "",
        "---",
        "*Relatório gerado automaticamente pelo DataPilot AI.*",
    ])

    return "\n".join(linhas)