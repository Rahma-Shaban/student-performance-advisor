# Student Performance Advisor — Agentic AI

An **Agentic AI Academic Advisor** built with **LangGraph**, **Scikit-Learn ML Regression**, **ChromaDB Vector RAG**, and a **Neo4j Knowledge Graph**.

The advisor evaluates student study habits, predicts expected exam performance (0–100 scale) and *"what-if"* study improvements, searches course Data Science PDFs, and queries a Neo4j university curriculum graph for prerequisites, topics, learning resources, and department credit requirements.

---

## System Architecture

The agent uses a **two-stage LangGraph `StateGraph`** with a separate **Decision LLM** (`model_with_tools`) and **Generation LLM** (`model`), bounded to a maximum of **5 tool-execution rounds** (`MAX_ROUNDS = 5`):

```mermaid
flowchart TD
    Start(["User Question"]) --> State["AgentState<br/>(messages, tool_rounds = 0, stop_reason = '')"]
    State --> Decision["decision_node<br/>(Decision LLM with Tools)<br/>Select next tool(s) or set stop_reason"]
    Decision --> Route{"route_after_decision<br/>tool_calls AND tool_rounds < 5?"}

    Route -- "Yes" --> Tool["tool_node<br/>Execute tools safely,<br/>increment tool_rounds"]
    Tool --> ML["predict_student_grade<br/>(Scikit-Learn)"]
    Tool --> RAG["search_study_guides<br/>(ChromaDB RAG)"]
    Tool --> Graph["query_curriculum_graph<br/>(Neo4j Cypher)"]
    ML --> Decision
    RAG --> Decision
    Graph --> Decision

    Route -- "No (completed / missing_info / max_rounds_reached)" --> Gen["generation_node<br/>(Base Generation LLM)<br/>Produce grounded answer from observations"]
    Gen --> End(["Final Grounded Answer"])
```

### Nodes & Loop Mechanics
- **`decision_node`**: Uses `model_with_tools` with `DECISION_PROMPT` to choose the next tool(s) or stop and set `stop_reason` (`"completed"`, `"missing_info"`, or `"max_rounds_reached"`). Never generates the final answer.
- **`route_after_decision`**: Routes to `tool_node` only when tool calls were requested and `tool_rounds < 5`; otherwise routes to `generation_node`.
- **`tool_node`**: Safely runs each requested tool, catches errors as readable `ToolMessage`s without crashing, prints a console trace, and increments `tool_rounds` once per round.
- **`generation_node`**: Uses the base `model` (no tools bound) with `GENERATION_PROMPT` to write the final grounded response strictly from collected observations.

---

## The Three Independent Tools (Phase 1)

| Tool | File | Technology | Responsibility | Saved Artifact |
| :--- | :--- | :--- | :--- | :--- |
| **ML Regression** | `tools/ml_tool.py` | `scikit-learn`, `pandas`, `joblib` | Predicts `Performance Index` (0–100) from `Hours Studied`, `Previous Scores`, `Extracurricular Activities`, `Sleep Hours`, and `Sample Question Papers Practiced`. | `artifacts/model.joblib` |
| **Vector DB (RAG)** | `tools/vector_tool.py` | `chromadb`, `sentence-transformers`, `pypdf` | Indexes 9 Data Science course PDFs in `data/Data Science Sections/` and returns relevant passages with filename and page number. | `artifacts/chroma_db/` |
| **Knowledge Graph** | `tools/graph_tool.py` | `neo4j` (Cypher) | Seeds and queries `Department` (`CS`, `IS`, `IT`, `AI`), `Requirement`, `Course`, `Topic`, and `Resource` nodes (144 graduation credits, prerequisites, resources). | `artifacts/seed_graph.cypher` |

---

## Project Structure

```text
student-performance-advisor/
├── README.md                          # Documentation, setup guide & Mermaid diagram
├── requirements.txt                   # Python package dependencies
├── .env.example                       # Environment variables template
├── .gitignore                         # Git ignore rules
├── data/
│   ├── Student_Performance.csv        # Regression dataset (10,000 rows)
│   └── Data Science Sections/         # 9 course PDFs indexed into ChromaDB
├── artifacts/
│   ├── model.joblib                   # Trained Scikit-Learn LinearRegression pipeline
│   ├── model_metadata.json            # Model evaluation metrics (MAE, RMSE, R²)
│   ├── chroma_db/                     # Persistent ChromaDB vector storage
│   └── seed_graph.cypher              # Neo4j schema & curriculum seed script
├── tools/
│   ├── __init__.py                    # Exports all three Phase 1 tools
│   ├── ml_tool.py                     # ML regression training & prediction tool
│   ├── vector_tool.py                 # ChromaDB PDF indexer & semantic search tool
│   └── graph_tool.py                  # Neo4j connection helper, seeder & Cypher queries
├── agent.py                           # Two-stage LangGraph agent & 3 @tool wrappers
├── app.py                             # Minimal Streamlit chat UI with tool trace viewer
└── logs/
    ├── test_logs.txt                  # Sample end-to-end verification logs
    └── agent_run_*.json               # Timestamped JSON traces from agent runs
```

---

## Setup & Installation

### 1. Prerequisites
- **Python 3.10+**
- **Google Gemini API Key** ([Google AI Studio](https://aistudio.google.com/))
- **Neo4j instance** (recommended: [Neo4j AuraDB Free](https://neo4j.com/cloud/platform/aura-graph-database/), or local Docker/Desktop)

### 2. Create Virtual Environment & Install Dependencies

```bash
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Windows (CMD):
venv\Scripts\activate.bat
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

```env
LLM_API_KEY=your_gemini_api_key_here
LLM_MODEL=gemini-2.5-flash

NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password
NEO4J_DATABASE=neo4j

ML_MODEL_PATH=artifacts/model.joblib
CHROMA_DB_DIR=artifacts/chroma_db
```

---

## How to Run

### Step 1 — Build & Test Tools Independently (Phase 1)

```bash
python tools/ml_tool.py      # Trains LinearRegression & saves artifacts/model.joblib
python tools/vector_tool.py  # Indexes all 9 PDFs into artifacts/chroma_db/
python tools/graph_tool.py   # Seeds Neo4j & runs sample Cypher queries
```

### Step 2 — Run the Streamlit Advisor App (Phase 2)

```bash
streamlit run app.py
```

Or run a quick standalone terminal check of the agent:

```bash
python agent.py
```

### Example Prompts to Try
- **Single Tool (Graph):** *"What are the prerequisites for AI 330?"*
- **Multi-Tool (ML + What-If):** *"I study 6 hours, scored 75 previously, do extracurriculars (Yes), sleep 7 hours, and practiced 4 sample papers. What is my predicted grade, and what if I study 9 hours and practice 8 sample papers?"*
- **Multi-Tool (Graph + RAG):** *"What are the prerequisites for AI 330 and what do our study guides say about linear regression?"*
- **Chained Multi-Round (Graph):** *"First find the prerequisite courses for AI 330, and then look up the topics and learning resources for each of those prerequisite courses."*
- **Missing Info Handling:** *"What is my expected performance index?"*

---

## License

Educational project — Introduction to Data Science (Project 5: Student Performance Advisor).
