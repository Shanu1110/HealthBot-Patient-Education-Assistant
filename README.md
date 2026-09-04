# HealthBot: AI-Powered Patient Education System

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-green.svg)](https://github.com/langchain-ai/langgraph)
[![LangChain](https://img.shields.io/badge/LangChain-0.3+-blue.svg)](https://github.com/langchain-ai/langchain)
[![uv](https://img.shields.io/badge/package%20manager-uv-purple.svg)](https://github.com/astral-sh/uv)

**HealthBot** is an interactive, patient-centric educational assistant built with **LangGraph**, **LangChain**, and **Tavily Search**. It delivers personalized, evidence-based medical education by retrieving verified clinical facts, structuring user-friendly medical summaries, creating knowledge-check assessments, and providing empathetic, citation-backed grading.

---

## 🌟 Key Features

1. **Evidence-Based Medical Retrieval**: Queries verified health databases (`cdc.gov`, `mayoclinic.org`, `nih.gov`, `clevelandclinic.org`, `hopkinsmedicine.org`, `who.int`, `nhs.uk`) via the Tavily Search API.
2. **Structured Patient Summaries**:
   - **Major Understanding**: Layperson explanation of conditions, causes, and symptoms.
   - **Treatment Options**: Primary medical treatments, medications, and therapeutic goals.
   - **Post-Care & Recovery**: Daily recovery instructions, warning flags, and when to consult a doctor.
3. **Open-Ended Comprehension Check**: Generates targeted knowledge-check questions derived *strictly* from the generated summary.
4. **Empathetic Grading & Direct Citations**: Evaluates user answers (`A`, `B`, `C`, `D`, `F`) with encouraging explanations and verbatim summary citations.
5. **Continuous Learning**: Suggests 3 adjacent medical topics with one-click continuation.
6. **Dual Execution Mode**:
   - **Interactive Terminal App (`main.py`)**: Fast, lightweight CLI experience directly in your terminal.
   - **Jupyter Notebook (`HealthBot_Medical_System_Evaluator_Ready.ipynb`)**: Rich visual UI with formatted Markdown cards and execution history.

---

## 🏗️ LangGraph Workflow Architecture

The application is orchestrated by a 13-node cyclical state graph:

```
[START]
   │
   ▼
[1. ask_topic] ──────────► [2. validate_topic]
                                │
                 Is Healthcare? │
                ┌───────────────┴───────────────┐
                ▼ [No]                          ▼ [Yes]
         (Re-prompt user)               [3. search_tavily]
                                                │
                                                ▼
                                        [4. summarize_info]
                                                │
                                                ▼
                                        [5. present_summary]
                                                │
                                Ready for Quiz? │
                ┌───────────────────────────────┴───────────────────────────────┐
                ▼ [No]                                                          ▼ [Yes]
      [summarize_results]                                            [6. generate_quiz_question]
                │                                                               │
                ▼                                                               ▼
              [END]                                                     [7. present_quiz]
                                                                                │
                                                                                ▼
                                                                        [8. get_user_answer]
                                                                                │
                                                                                ▼
                                                                        [9. grade_answer]
                                                                                │
                                                                                ▼
                                                                        [10. present_grade]
                                                                                │
                                                                                ▼
                                                                   [11. suggest_related_topics]
                                                                                │
                                                                                ▼
                                                                        [12. ask_continue]
                                                                                │
                                                            Continue session?   │
                                ┌───────────────────────────────────────────────┴───────────────────────────────┐
                                ▼ [Yes: new topic or recommendation]                            ▼ [No / exit]
                        [13. reset_state]                                                      [end_session]
                                │                                                                      │
                                └──────────────► (Loops to ask_topic)                                  ▼
                                                                                                     [END]
```

---

## 📁 Project Structure

```
healthbot/
├── .env                                       # Your private API credentials (do not commit)
├── .env.example                               # Template for API keys
├── .gitignore                                 # Git rules (protects .env and .venv)
├── HealthBot_Medical_System_Evaluator_Ready.ipynb # Interactive Jupyter Notebook
├── main.py                                    # Interactive Terminal CLI Runner
├── pyproject.toml                             # uv project definition
├── requirements.txt                           # Standard pip dependencies file
└── README.md                                  # Complete project documentation
```

---

## 🚀 Quick Start Setup (Using `uv`)

This project uses [`uv`](https://github.com/astral-sh/uv), an extremely fast Python package and environment manager.

### 1. Prerequisites
- Python 3.10 or higher
- `uv` installed. If you do not have `uv` installed, install it via:
  ```powershell
  # Windows (PowerShell)
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
  *(Or via pip: `pip install uv`)*

### 2. Create Virtual Environment
In the project directory (`healthbot`), run:
```powershell
uv venv
```
This automatically creates a dedicated `.venv` virtual environment.

### 3. Install Dependencies
Install all required libraries into the virtual environment:
```powershell
uv pip install -r requirements.txt
```

---

## 🔑 API Keys Configuration (`.env`)

HealthBot supports:
1. **OpenAI / Vocareum (Udacity) API Key** (or standard platform.openai.com key)
2. **Tavily Search API Key** ([app.tavily.com](https://app.tavily.com/))

Configure your `.env` file at the root of `healthbot/`:

```bash
# 1. OpenAI / Vocareum (Udacity) Configuration
OPENAI_API_KEY=voc-your_actual_vocareum_api_key_here
OPENAI_BASE_URL=https://openai.vocareum.com/v1
OPENAI_MODEL=gpt-4o-mini

# 2. Medical Search Provider (Required)
TAVILY_API_KEY=tvly-your_actual_tavily_api_key_here
```

> **Note:** If you do not create a `.env` file upfront, HealthBot will securely prompt you for your keys via standard password input when launched.

---

## 💻 How to Run from Terminal

You can run HealthBot directly from your terminal using two different methods:

### Method A: Interactive Terminal CLI (`main.py`)
Run the terminal application directly using `uv run`:

```powershell
uv run python main.py
```

**What happens:**
1. Loads `.env` automatically.
2. Prompts you for a medical condition or health topic (e.g., `Asthma`, `Type 2 Diabetes`, `Hypertension`).
3. Queries trusted medical databases (CDC, Mayo Clinic, NIH).
4. Displays the structured 3-part summary.
5. Asks if you want to take a comprehension quiz.
6. Evaluates your free-text response and gives an empathetic grade with direct summary citations.
7. Recommends adjacent health topics to explore next.

---

### Method B: Run the Jupyter Notebook (`.ipynb`)

#### 1. Launch Jupyter from Terminal:
```powershell
uv run jupyter notebook HealthBot_Medical_System_Evaluator_Ready.ipynb
```
*(Or `uv run jupyter lab`)*

#### 2. Using VS Code / Cursor / IDE:
1. Open `HealthBot_Medical_System_Evaluator_Ready.ipynb`.
2. In the top-right corner, click **Select Kernel**.
3. Choose **Python (HealthBot uv)** or point to `.venv\Scripts\python.exe`.
4. Click **Run All** or execute cells sequentially.

---

## 🛠️ Verification & Diagnostic Commands

To verify that your environment, dependencies, and imports are wired up correctly:

1. **Verify Python & uv Environment:**
   ```powershell
   uv run python --version
   ```

2. **Verify All Core Package Imports:**
   ```powershell
   uv run python -c "import langgraph, langchain, langchain_openai, tavily, dotenv; print('All libraries verified successfully!')"
   ```

3. **Verify Main Script Compilation:**
   ```powershell
   uv run python -m py_compile main.py
   ```

---

## ❓ Frequently Asked Questions & Troubleshooting

- **Error: `No LLM API key found`**: Ensure `OPENAI_API_KEY` is present in `.env` without surrounding quotes, or provide it at the interactive prompt.
- **Search returns `NO_RESULTS_FOUND`**: Tavily search is constrained to authoritative medical domains (`cdc.gov`, `mayoclinic.org`, `nih.gov`, etc.). Ensure the query is a recognized medical condition.
- **Activating the Virtual Environment Manually**:
  ```powershell
  .venv\Scripts\activate
  ```
