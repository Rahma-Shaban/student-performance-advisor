# Rubric-to-Code Location Map — Student Performance Advisor

A quick reference mapping every grading rubric item to the exact files and line numbers in this repository.

---

## 1. Machine Learning (3 pts)

- **Data preparation and training (1):**
  - Dataset: `data/Student_Performance.csv`
  - Preprocessing (`StandardScaler` + `OneHotEncoder`) & `train_model()` (`train_test_split`, `LinearRegression`, MAE/RMSE/$R^2$): `tools/ml_tool.py` (lines 53–99)
- **Saved model and prediction (1):**
  - Saved artifacts: `artifacts/model.joblib` and `artifacts/model_metadata.json`
  - Model loading & `predict_performance()`: `tools/ml_tool.py` (lines 130–174)
- **Tool integration, inputs and structured output (1):**
  - Package export: `tools/__init__.py` (line 16)
  - LangGraph `@tool` wrapper `predict_student_grade` (5 validated inputs → structured JSON output): `agent.py` (lines 63–114)

---

## 2. ChromaDB (3 pts)

- **Document preparation and embeddings (1):**
  - Source PDFs: `data/Data Science Sections/` (9 course PDFs)
  - PDF loading (`PyPDFLoader`), chunking (`RecursiveCharacterTextSplitter`), and embeddings (`HuggingFaceEmbeddings` with `all-MiniLM-L6-v2`): `tools/vector_tool.py` (lines 25–122)
- **Storage (1):**
  - Persistent ChromaDB directory: `artifacts/chroma_db/` (`chroma.sqlite3` + vector index files)
  - Persisted collection creation & `add_documents()` inside `index_documents()`: `tools/vector_tool.py` (lines 56–131)
- **Semantic retrieval tool (1):**
  - `search_study_material()` (similarity search with distance threshold & metadata): `tools/vector_tool.py` (lines 135–185)
  - LangGraph `@tool` wrapper `search_study_guides`: `agent.py` (lines 117–148)

---

## 3. Neo4j (3 pts)

- **Entities and relationships (1):**
  - Constraints, 5 entity types (`Department`, `Requirement`, `Course`, `Topic`, `Resource`), and 5 relationship types (`HAS_REQUIREMENT`, `INCLUDES`, `HAS_PREREQUISITE`, `COVERS_TOPIC`, `HAS_RESOURCE`): `artifacts/seed_graph.cypher` (lines 1–239)
- **Setup scripts (1):**
  - Cypher seed script: `artifacts/seed_graph.cypher`
  - Python idempotent loader `seed_database()`: `tools/graph_tool.py` (lines 72–94)
- **Graph query tool (1):**
  - Shared driver + `run_query()` + `get_course_prerequisites()`, `get_course_topics_and_resources()`, `get_department_curriculum()`: `tools/graph_tool.py` (lines 25–198)
  - LangGraph `@tool` wrapper `query_curriculum_graph`: `agent.py` (lines 151–172)

---

## 4. LangGraph (3 pts)

- **LLM and tool nodes (1):**
  - Base `model` and tool-bound `model_with_tools`: `agent.py` (lines 51–58, 175–183)
  - `decision_node()`, `tool_node()`, and `generation_node()`: `agent.py` (lines 319–428)
- **State (1):**
  - `AgentState` (`messages`, `tool_rounds`, `stop_reason`): `agent.py` (lines 225–228)
- **Conditional routing (1):**
  - `route_after_decision()` & `StateGraph` edges (`builder.add_conditional_edges(...)`): `agent.py` (lines 334–341, 434–451)

---

## 5. Agent Behavior (3 pts)

- **Dynamic selection (1):**
  - `DECISION_PROMPT` + `decision_node()` choosing 0, 1, parallel, or chained multi-round tools: `agent.py` (lines 188–206, 319–331)
- **Iteration limit, early stop and unresolved findings (1):**
  - `MAX_ROUNDS = 5`: `agent.py` (lines 42–43)
  - Early stopping & explicit `stop_reason` (`"completed"`, `"missing_info"`, `"max_rounds_reached"`): `agent.py` (lines 324–341)
  - Explicit unfinished-tasks handling in `generation_node()` & `GENERATION_PROMPT`: `agent.py` (lines 215–217, 406–420)
- **Missing/invalid inputs and errors (0.5):**
  - Strict ML input validation: `agent.py` (lines 80–105) & `tools/ml_tool.py` (lines 102–127)
  - Safe tool execution (`try/except` in `tool_node`): `agent.py` (lines 346–368)
  - Vector & Graph input/DB error guards: `tools/vector_tool.py` (lines 142–157) & `tools/graph_tool.py` (lines 57–64)
- **Structured results and grounding (0.5):**
  - Strict grounding instructions in `GENERATION_PROMPT`: `agent.py` (lines 208–220)
  - Structured JSON outputs returned from all 3 tools and passed to `generation_node` as `Observations:`: `agent.py` (lines 386–404)

---

## 6. Testing & Documentation (2 pts)

- **Iteration logs (0.5):**
  - Log writer `_save_run_log()` & `_collect_tool_results()`: `agent.py` (lines 283–313, 457–473)
  - Saved logs: `logs/test_logs.txt` + timestamped `logs/agent_run_*.json` files + live trace expander in `app.py` (lines 85–88)
- **Independent and integrated tests (0.5):**
  - Standalone Phase 1 entry points (`if __name__ == "__main__":`): `tools/ml_tool.py` (lines 177–178), `tools/vector_tool.py` (lines 188–189), `tools/graph_tool.py` (lines 201–222)
  - Integrated agent test & Streamlit UI: `agent.py` (lines 509–518), `app.py`, and recorded runs in `logs/test_logs.txt`
- **README, code, artifacts and diagram (1):**
  - README + Mermaid LangGraph workflow diagram: `README.md` (lines 1–154)
  - Config & dependencies: `requirements.txt`, `.env.example`, `.gitignore`
  - Saved artifacts: `artifacts/model.joblib`, `artifacts/model_metadata.json`, `artifacts/chroma_db/`, `artifacts/seed_graph.cypher`

---

## 7. Individual Discussion (3 pts — Oral Exam Talking Points)

- **Technical concepts (1):** Regression pipeline (scaling + one-hot encoding), dense vector embeddings & L2 distance filtering in ChromaDB, property graphs & Cypher `MATCH`/`OPTIONAL MATCH` in Neo4j, and LangGraph cyclic `StateGraph` with conditional edges.
- **Code explanation (1):** Walk through `AgentState` → `decision_node` → `route_after_decision` → `tool_node` → `generation_node` in `agent.py`, and explain why `1` iteration = `1` `tool_node` visit (`tool_rounds += 1`).
- **Design choices & contribution (1):** Why we separated Decision LLM (`model_with_tools`) from Generation LLM (base `model`) for stricter grounding; why `MAX_ROUNDS = 5` + explicit `stop_reason` prevents infinite loops; why Neo4j reuses one shared driver; and why `DECISION_PROMPT` translates Arabic queries to English before searching the English course PDFs.
