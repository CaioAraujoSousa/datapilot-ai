# DataPilot AI

### Assistente inteligente para análise de dados com Inteligência Artificial

> **Aplicação ao vivo:** [Acesse o DataPilot AI no Streamlit Cloud](https://datapilot-ai-caio.streamlit.app/)

O **DataPilot AI** é uma aplicação desenvolvida para transformar planilhas e arquivos de dados em insights estratégicos e visualizações interativas de forma acessível.

A plataforma permite enviar arquivos **CSV** ou **Excel (`.xlsx` / `.xlsm`)**, realiza diagnóstico automático da estrutura e qualidade das colunas e disponibiliza um agente de Inteligência Artificial capaz de responder perguntas em linguagem natural, executar cálculos exatos via *Tool Calling* e gerar gráficos dinâmicos.

> **Status:** Versão funcional com ingestão multi-formato, profiling automático e agente conversacional integrado com Gemini API.

---

## Objetivo

Facilitar a análise exploratória e operacional de dados, permitindo que usuários obtenham métricas, cruzamentos, análises temporais e gráficos sem precisar construir manualmente fórmulas complexas, consultas ou tabelas dinâmicas.

O projeto explora na prática a arquitetura de **agentes de IA orientados a ferramentas (*Tool Calling*)**, isolando o processamento matemático determinístico em Python/Pandas enquanto o LLM atua na interpretação das perguntas e síntese dos insights.

---

## Funcionalidades

### Implementado

- [x] Estrutura modularizada do projeto (`loader`, `profiler`, `validator`, `data_processor`, `analyzer`, `agent`).
- [x] Interface web interativa em abas utilizando Streamlit.
- [x] Carregamento automático de arquivos CSV (detecção de encoding e separador) e Excel (`.xlsx` / `.xlsm` com seleção de abas e detecção de cabeçalho).
- [x] Profiling automático de colunas (inferência semântica de tipos: monetário, inteiro, decimal, percentual, data, booleano, categórico e identificador).
- [x] Diagnóstico de qualidade dos dados (contagem de nulos, valores inválidos e registros duplicados).
- [x] Módulo de auditoria especializada para planilhas de vendas.
- [x] Exploração visual dinâmica com gráficos interativos (barras, rosca e séries temporais) via Plotly.
- [x] Integração com a **Gemini API** (`google-genai`).
- [x] Agente inteligente com **Automatic Function Calling** conectado a ferramentas analíticas (estatísticas descritivas, agrupamentos, filtros, análise temporal e geração de gráficos).
- [x] Geração automática de Diagnóstico Executivo e chat conversacional em linguagem natural.
- [x] Suíte de testes automatizados com `pytest`.
- [x] Exportação de relatórios executivos e gráficos (`.md` / `.pdf`).
- [x] Testes unitários com *mocks* para o módulo do agente (`tests/test_agent.py`).

### Planejado (Próximas Evoluções)

- [ ] Suporte a múltiplas planilhas simultâneas e cruzamento entre abas.
- [ ] Histórico persistente de sessões de análise.

---

## Tecnologias

| Tecnologia | Aplicação |
|---|---|
| **Python 3.11+** | Linguagem principal |
| **Streamlit** | Interface interativa e gerenciamento de estado |
| **Pandas & OpenPyXL** | Leitura, limpeza, tipagem e processamento de dados (CSV e Excel) |
| **Plotly** | Geração de gráficos interativos |
| **Google GenAI SDK** | Integração com modelos Gemini e *Automatic Function Calling* |
| **Python-Dotenv** | Gerenciamento seguro de variáveis de ambiente |
| **Pytest** | Testes unitários e validação dos módulos |

---

## Estrutura do Projeto

```text
datapilot-ai/
│
├── data/
│   ├── exemplo_chamados.csv
│   ├── exemplo_vendas.csv
│   └── vendas_sujo.csv
│
├── src/
│   ├── __init__.py
│   ├── agent.py            # Agente IA com Gemini e Automatic Function Calling
│   ├── analyzer.py         # Ferramentas agnósticas de análise e gráficos Plotly
│   ├── data_processor.py   # Agregações e rankings de domínio
│   ├── loader.py           # Ingestão inteligente de CSV e Excel (.xlsx/.xlsm)
│   ├── profiler.py         # Inferência de tipos e diagnóstico estatístico
│   |── validator.py        # Limpeza e auditoria de qualidade de dados
|   └── exporter.py
│
├── tests/
|   ├── test_agent.py
│   ├── test_analyzer.py
|   ├── test_data_processor.py
│   ├── test_excel.py
│   ├── test_exporter.py
│   ├── test_loader.py
│   ├── test_profiler.py
│   └── test_validator.py
│
├── app.py                  # Aplicação principal Streamlit
├── criar_exemplo_excel.py  # Script gerador de planilha Excel multi-abas de teste
├── explorar.py             # Utilitário CLI para inspeção rápida de arquivos
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── README.md
└── .gitignore
```

---

## Como Executar Localmente

### 1. Pré-requisitos

- Python 3.11 ou superior
- Git
- Uma chave de API gratuita do Google AI Studio (`GEMINI_API_KEY`)

### 2. Clonar o repositório

```bash
git clone https://github.com/CaioAraujoSousa/datapilot-ai.git
cd datapilot-ai
```

### 3. Criar e ativar o ambiente virtual

```bash
python -m venv venv
```

**Windows (PowerShell):**

```powershell
.\venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
source venv/bin/activate
```

### 4. Instalar as dependências

```bash
pip install -r requirements-dev.txt
```

### 5. Configurar a chave da Gemini API

Crie um arquivo `.env` na raiz do projeto (ignorado pelo Git) e adicione sua chave:

```ini
GEMINI_API_KEY=sua_chave_aqui
```

*Opcionalmente, a chave também pode ser informada diretamente na barra lateral da interface durante a sessão.*

### 6. Executar a aplicação

```bash
streamlit run app.py
```

Acesse no navegador: `http://localhost:8501`

### 7. Executar os testes

```bash
pytest
```

---

## Autor

**Caio Guilherme Araújo Sousa**

Estudante de Bacharelado em Ciência da Computação — Instituto Federal do Maranhão (IFMA), Campus Imperatriz.

- [GitHub](https://github.com/CaioAraujoSousa)
- [LinkedIn](https://www.linkedin.com/in/caioara%C3%BAjosousa)

*Projeto desenvolvido com foco em Engenharia de Dados, Análise Exploratória e Arquitetura de Agentes de Inteligência Artificial.*