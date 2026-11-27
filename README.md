#  Student Performance Advisor

An **Agentic AI Academic Advisor** built with **LangGraph**, **Scikit-Learn ML Regression**, **ChromaDB Vector Store**, and **Neo4j Knowledge Graph**.

The advisor evaluates student study patterns, predicts expected exam performance and risk levels, identifies curriculum prerequisites, and delivers grounded, personalized study and revision recommendations.

---

##  System Architecture

The agent implements a cyclic 3-node **LangGraph `StateGraph`** architecture with bounded execution:

```text
                      +-------------------+
                      |   User Inquiry    |
                      +---------+---------+
                                |
                                v
                      +-------------------+
                      |   decision_node   | <---------------+
                      +---------+---------+                 |
                                |                           |
                   [Tool Required & Iter < 5?]              |
                     /                     \                |
               YES  /                       \ NO / Iter >= 5|
                   v                         v              |
          +---------------+         +-----------------+     |
          |  tools_node   |         |  generate_node  |     |
          +-------+-------+         +--------+--------+     |
                  |                          |              |
                  +--------------------------+              v
                     Loops back to decision                END
```

### Nodes & Loop Mechanics

- **`decision` Node**: The Decision LLM inspects the student request and conversation state to select the appropriate tool (`ml_tool`, `vector_tool`, or `graph_tool`) or finish when sufficient information is assembled.
- **Conditional Edge**: Routes to `tools` if a tool invocation was requested and `iteration_count < 5`. If max iterations (`5`) are reached or no further tools are needed, it routes to `generate`.
- **`tools` Node**: Safely executes the chosen tool, increments `iteration_count`, writes a timestamped record to `logs/`, and loops back to `decision`.
- **`generate` Node**: The Generation LLM produces the final grounded advice. If 5 iterations were reached, it explicitly states what was found and what inquiries remain unresolved.

---

##  Project Structure

```text
student-performance-advisor/
├── README.md               # Project documentation & team guide
├── requirements.txt        # Python package dependencies
├── .env.example            # Environment variables template
├── .gitignore              # Git ignore rules
├── data/                   # Raw & processed student datasets
│   └── .gitkeep
├── artifacts/              # Model artifacts, vector storage & Cypher seed
│   ├── chroma_db/          # Persistent ChromaDB vector storage
│   │   └── .gitkeep
│   ├── seed_graph.cypher   # Cypher seed script for Neo4j
│   └── model.joblib        # Trained scikit-learn regression model (generated)
├── tools/                  # Modular agent tools
│   ├── __init__.py         # Tool registry and exports
│   ├── ml_tool.py          # Regression prediction tool & training script
│   ├── vector_tool.py      # ChromaDB study guide search & indexer
│   └── graph_tool.py       # Neo4j Cypher curriculum query & seed loader
├── agent.py                # LangGraph 3-node agent workflow & state
├── app.py                  # Interactive CLI chat loop
└── logs/                   # Timestamped execution logs
    └── .gitkeep
```

---

##  Getting Started

### 1. Prerequisites
- **Python 3.10+**
- **Neo4j instance** (recommended: Neo4j AuraDB Free cloud instance, or local Docker/Desktop)

### 2. Setup Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Windows (CMD):
.\venv\Scripts\activate.bat
# Linux/macOS:
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
# LLM Settings
LLM_API_KEY=your_gemini_api_key_here
LLM_MODEL=gemini-2.5-flash

# Neo4j Settings
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# Artifact Paths
ML_MODEL_PATH=artifacts/model.joblib
CHROMA_DB_DIR=artifacts/chroma_db
```

> **Status:** This repository currently contains the initial project skeleton. Implementation of each tool and the LangGraph agent is in progress across team branches.

---

##  Running and Seeding Tools Standalone

Once implemented, each tool file in `tools/` can be executed independently to train models, seed databases, and verify outputs.

### 1. Train the ML Regression Model
Trains the regression model on student metrics and saves `artifacts/model.joblib`:

```bash
python tools/ml_tool.py
```

### 2. Seed ChromaDB Vector Database
Indexes curated academic study guides and revision techniques into `artifacts/chroma_db`:

```bash
python tools/vector_tool.py
```

### 3. Seed Neo4j Knowledge Graph
Connects to Neo4j and runs `artifacts/seed_graph.cypher` to create `Course`, `Topic`, and `Resource` nodes with prerequisite relationships:

```bash
python tools/graph_tool.py
```

---

##  Running the Application

### Interactive CLI Chat Loop
Launch the interactive command-line advisor:

```bash
python app.py
```

**Example queries to try:**
- *"I study 8 hours a week with 85% attendance and got 70 on my midterm. What is my predicted grade and risk status?"*
- *"What are the prerequisites for DS301 Machine Learning and what topics does it cover?"*
- *"Can you give me study strategies and revision tips for tree traversal algorithms?"*
- *"Help me plan my study schedule for upcoming exams in data structures."*

### Direct Agent Testing
You can also run a quick verification of `agent.py`:

```bash
python agent.py
```

---

##  Team Workstreams & Extension Guide (6 Students)

This modular structure allows the team to work in parallel without merge conflicts:

| Role / Team Member | Primary Files | Key Responsibilities |
| :--- | :--- | :--- |
| **1. ML Regression Lead** | `tools/ml_tool.py`, `data/` | Ingest student datasets, engineer features, tune hyperparameters, and train/save the regression model. |
| **2. Vector DB / RAG Lead** | `tools/vector_tool.py`, `artifacts/chroma_db/` | Collect study guides and learning strategies, chunk documents, generate embeddings, and build semantic search. |
| **3. Knowledge Graph Lead** | `tools/graph_tool.py`, `artifacts/seed_graph.cypher` | Model courses, topics, prerequisites, and resources in Neo4j and build Cypher query functions. |
| **4. LangGraph Agent Lead** | `agent.py` | Build the 3-node `StateGraph`, decision/generation prompts, 5-iteration loop, and error handling. |
| **5. Frontend / UI Lead** | `app.py`, `requirements.txt` | Build the CLI or Streamlit chat interface for interacting with the advisor. |
| **6. Evaluation & Logging Lead** | `logs/`, `agent.py` | Implement structured iteration logging in `logs/`, run test scenarios, and verify grounded responses. |

---

## 📜 License

Educational project — Introduction to Data Science (Project 5: Student Performance Advisor).
