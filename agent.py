"""
Student Performance Advisor — LangGraph Agent (Phase 2)

Orchestrates an LLM-powered academic advisor using a LangGraph StateGraph with:
  - 3 callable tools:
      1. predict_student_grade   (Scikit-Learn ML regression)
      2. search_study_guides     (ChromaDB vector RAG search)
      3. query_curriculum_graph  (Neo4j knowledge graph)
  - Bounded reasoning loop (maximum 5 tool-calling iterations, stopping early when ready)
  - Graceful error handling (tool errors are returned as JSON, never crashing the agent)
  - Structured iteration logging to console and `logs/`

Run a quick standalone check:
    python agent.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from tools.graph_tool import (
    get_course_prerequisites,
    get_course_topics_and_resources,
    get_department_curriculum,
)
from tools.ml_tool import predict_performance
from tools.vector_tool import search_study_material

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parents[0]
LOGS_DIR = ROOT_DIR / "logs"
MAX_ITERATIONS = 5

load_dotenv(ROOT_DIR / ".env")

SYSTEM_PROMPT = """You are the Student Performance Advisor, a helpful academic AI assistant.

You have access to 3 tools:
1. `predict_student_grade`: Predicts a student's Performance Index (0-100) using our Scikit-Learn regression model.
   - Requires ALL 5 inputs: hours_studied (0-24), previous_scores (0-100), extracurricular_activities ("Yes" or "No"), sleep_hours (0-24), and sample_papers_practiced (0-20).
   - IMPORTANT: If the student asks for a grade prediction but does not provide all 5 inputs, DO NOT guess or invent missing values. Politely ask the student for the missing details.
   - For "what-if" scenarios (e.g., studying more hours), call the tool for both the current and improved scenarios and compare the exact numbers.
2. `search_study_guides`: Searches our ChromaDB library of Data Science course PDFs (Linear Regression, Perceptron, Matrix Multiplication, Chunking, Vectors/Embeddings, LLM Context Windows & RAG, Weeks 1-3).
   - Use this when a student asks for explanations, study notes, or revision material on a topic.
3. `query_curriculum_graph`: Queries our Neo4j university curriculum graph.
   - query_type="prerequisites": Get prerequisite courses for a course code (e.g., "AI 330", "CS 316").
   - query_type="topics_and_resources": Get topics and recommended learning resources for a course code (e.g., "AI 330", "CS 214").
   - query_type="department_curriculum": Get credit requirements and courses for a department ("CS", "IS", "IT", or "AI").

Strict Rules:
- GROUNDING: Base every predicted grade, course code, prerequisite, credit count, resource URL, and study explanation strictly on tool outputs. Never invent numbers, courses, or sources.
- EFFICIENCY: Stop calling tools as soon as you have enough information to give a complete answer. Do not make unnecessary tool calls.
- HONESTY: If a tool returns an error, "not_found", or no passages, tell the user clearly instead of making up an answer.
- LANGUAGE: Respond clearly in the same language the student uses (English or Arabic).
"""


# ---------------------------------------------------------------------------
# 1. Convert the 3 Phase-1 Functions into LangGraph Tools
# ---------------------------------------------------------------------------
@tool
def predict_student_grade(
    hours_studied: float,
    previous_scores: float,
    extracurricular_activities: str,
    sleep_hours: float,
    sample_papers_practiced: float,
) -> str:
    """Predict a student's expected Performance Index (0 to 100) using the ML regression model.

    All 5 student features are required:
    - hours_studied: Daily/weekly study hours (0-24).
    - previous_scores: Prior exam score out of 100 (0-100).
    - extracurricular_activities: Must be "Yes" or "No".
    - sleep_hours: Average sleep hours per day (0-24).
    - sample_papers_practiced: Number of practice question papers solved (0-20).
    """
    try:
        features = {
            "Hours Studied": float(hours_studied),
            "Previous Scores": float(previous_scores),
            "Extracurricular Activities": str(extracurricular_activities).strip().title(),
            "Sleep Hours": float(sleep_hours),
            "Sample Question Papers Practiced": float(sample_papers_practiced),
        }
        result = predict_performance(features)
        return json.dumps(result, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"status": "error", "message": f"ML tool error: {exc}"}, ensure_ascii=False)


@tool
def search_study_guides(
    query: str,
    top_k: int = 4,
    language: Optional[str] = None,
) -> str:
    """Search the ChromaDB vector store of academic Data Science PDFs for study passages.

    Args:
        query: The topic or question to search for (English or Arabic).
        top_k: Maximum number of relevant passages to return (default 4).
        language: Optional filter ("en", "ar", or "mixed"). Leave empty to search all.
    """
    try:
        if not query or not query.strip():
            return json.dumps({"status": "error", "message": "Search query cannot be empty."})

        k = max(1, min(int(top_k), 8))
        results = search_study_material(query=query.strip(), top_k=k, language=language)

        if not results:
            return json.dumps(
                {
                    "status": "empty",
                    "query": query,
                    "count": 0,
                    "results": [],
                    "message": "No matching passages were found in the indexed study guides.",
                },
                ensure_ascii=False,
            )

        return json.dumps(
            {"status": "success", "query": query, "count": len(results), "results": results},
            ensure_ascii=False,
        )
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"status": "error", "message": f"Vector search error: {exc}"}, ensure_ascii=False)


@tool
def query_curriculum_graph(
    query_type: Literal["prerequisites", "topics_and_resources", "department_curriculum"],
    code: str,
) -> str:
    """Query the Neo4j academic curriculum knowledge graph.

    Args:
        query_type: One of:
            - "prerequisites": Find prerequisite courses for a course code (e.g., "AI 330").
            - "topics_and_resources": Find topics and learning resources for a course code (e.g., "CS 214").
            - "department_curriculum": Find credit requirements and courses for a department ("CS", "IS", "IT", "AI").
        code: Course code (e.g., "AI 330") or department code (e.g., "AI").
    """
    try:
        if query_type == "prerequisites":
            result = get_course_prerequisites(code)
        elif query_type == "topics_and_resources":
            result = get_course_topics_and_resources(code)
        elif query_type == "department_curriculum":
            result = get_department_curriculum(code)
        else:
            result = {
                "status": "error",
                "message": (
                    f"Invalid query_type '{query_type}'. Use 'prerequisites', "
                    "'topics_and_resources', or 'department_curriculum'."
                ),
            }
        return json.dumps(result, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"status": "error", "message": f"Graph tool error: {exc}"}, ensure_ascii=False)


TOOLS = [predict_student_grade, search_study_guides, query_curriculum_graph]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}


# ---------------------------------------------------------------------------
# 2. LangGraph State Definition
# ---------------------------------------------------------------------------
class AgentState(TypedDict):
    """State passed between nodes in the LangGraph workflow."""

    messages: Annotated[list[BaseMessage], add_messages]  # Conversation + tool messages
    tool_results: list[dict]                              # Iteration-by-iteration tool log
    iteration_count: int                                  # Number of tool-calling loops used (0..5)


# ---------------------------------------------------------------------------
# 3. LLM Setup & Helpers
# ---------------------------------------------------------------------------
_llm = None
_llm_with_tools = None


def _get_llms():
    """Lazily initialize Gemini chat models (base LLM and tool-bound LLM)."""
    global _llm, _llm_with_tools
    if _llm is not None and _llm_with_tools is not None:
        return _llm, _llm_with_tools

    api_key = (os.getenv("LLM_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    model_name = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    if not api_key or api_key == "your_api_key_here":
        raise ValueError("Missing LLM_API_KEY in .env. Please add your Google Gemini API key.")

    _llm = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0,
    )
    _llm_with_tools = _llm.bind_tools(TOOLS)
    return _llm, _llm_with_tools


def _extract_text(content) -> str:
    """Extract plain text safely whether Gemini returns a string or a list of content blocks."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


def _safe_parse_json(raw: str):
    """Parse JSON string for cleaner log files; fall back to raw string if not JSON."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


# ---------------------------------------------------------------------------
# 4. Graph Nodes & Conditional Edge
# ---------------------------------------------------------------------------
def llm_node(state: AgentState) -> dict:
    """Decision & Generation Node: inspects messages and tool outputs.

    - If iteration_count < MAX_ITERATIONS: can call a tool, ask for missing info, or finish.
    - If iteration_count >= MAX_ITERATIONS: tools are disabled so the LLM must produce
      a final grounded summary of what was found and what remains unresolved.
    """
    llm, llm_with_tools = _get_llms()
    iteration_count = state.get("iteration_count", 0)

    prompt_messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]

    if iteration_count >= MAX_ITERATIONS:
        # Force a clean final response when the 5-iteration safety limit is reached
        prompt_messages.append(
            HumanMessage(
                content=(
                    f"[System Limit Reached] You have reached the maximum of {MAX_ITERATIONS} "
                    "tool iterations. Do NOT request any more tools. Write your final grounded "
                    "response now with two clear sections:\n"
                    "1. **What Was Found** (strictly from the tool outputs above)\n"
                    "2. **What Remains Unresolved** (anything that could not be checked)"
                )
            )
        )
        response = llm.invoke(prompt_messages)
    else:
        response = llm_with_tools.invoke(prompt_messages)

    return {"messages": [response]}


def tool_node(state: AgentState) -> dict:
    """Tool Execution Node: safely runs requested tool(s), logs the iteration, and increments count."""
    last_message = state["messages"][-1]
    tool_calls = getattr(last_message, "tool_calls", []) or []

    # Increment loop counter once per tool-execution iteration
    current_iteration = state.get("iteration_count", 0) + 1
    tool_results = list(state.get("tool_results", []))
    new_messages: list[ToolMessage] = []

    for call in tool_calls:
        tool_name = call.get("name", "unknown_tool")
        tool_args = call.get("args", {})
        tool_call_id = call.get("id", f"call_{current_iteration}")

        tool_fn = TOOLS_BY_NAME.get(tool_name)
        if tool_fn is None:
            output_str = json.dumps(
                {"status": "error", "message": f"Tool '{tool_name}' does not exist."}
            )
        else:
            try:
                output_str = str(tool_fn.invoke(tool_args))
            except Exception as exc:  # noqa: BLE001
                output_str = json.dumps(
                    {"status": "error", "message": f"Failed to run '{tool_name}': {exc}"}
                )

        # Record structured iteration log entry
        log_entry = {
            "iteration": current_iteration,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "action": tool_name,
            "tool_input": tool_args,
            "tool_output": _safe_parse_json(output_str),
        }
        tool_results.append(log_entry)

        # Print a concise trace to the console for live debugging / demos
        preview = output_str if len(output_str) <= 220 else output_str[:220] + "..."
        print(f"[Iteration {current_iteration}/{MAX_ITERATIONS}] Action: {tool_name}")
        print(f"  Input : {json.dumps(tool_args, ensure_ascii=False)}")
        print(f"  Output: {preview}")

        new_messages.append(
            ToolMessage(content=output_str, name=tool_name, tool_call_id=tool_call_id)
        )

    return {
        "messages": new_messages,
        "tool_results": tool_results,
        "iteration_count": current_iteration,
    }


def should_continue(state: AgentState) -> Literal["tool_node", "__end__"]:
    """Conditional Edge: decide whether to execute tools or finish the workflow."""
    last_message = state["messages"][-1]
    has_tool_calls = bool(getattr(last_message, "tool_calls", None))

    # Continue only if the LLM requested a tool AND we are below the 5-iteration limit
    if has_tool_calls and state.get("iteration_count", 0) < MAX_ITERATIONS:
        return "tool_node"
    return END


# ---------------------------------------------------------------------------
# 5. Build & Compile the LangGraph StateGraph
# ---------------------------------------------------------------------------
def build_advisor_graph():
    """Construct and compile the 2-node cyclic LangGraph advisor workflow."""
    workflow = StateGraph(AgentState)

    workflow.add_node("llm_node", llm_node)
    workflow.add_node("tool_node", tool_node)

    workflow.add_edge(START, "llm_node")
    workflow.add_conditional_edges(
        "llm_node",
        should_continue,
        {"tool_node": "tool_node", END: END},
    )
    workflow.add_edge("tool_node", "llm_node")

    return workflow.compile()


advisor_graph = build_advisor_graph()


# ---------------------------------------------------------------------------
# 6. Logging & Public Runner
# ---------------------------------------------------------------------------
def _save_run_log(user_query: str, iteration_count: int, tool_results: list[dict], final_answer: str) -> Path:
    """Save a timestamped JSON trace of the agent run inside `logs/`."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOGS_DIR / f"agent_run_{stamp}.json"

    payload = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "user_query": user_query,
        "iteration_count": iteration_count,
        "max_iterations": MAX_ITERATIONS,
        "iterations": tool_results,
        "final_answer": final_answer,
    }
    log_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return log_path


def run_advisor(
    user_query: str,
    chat_history: list[BaseMessage] | None = None,
    save_log: bool = True,
) -> dict:
    """Run one advising turn through the LangGraph agent and return structured results.

    Returns:
        dict with keys: final_answer, iteration_count, tool_results, messages, log_path
    """
    initial_messages = list(chat_history or []) + [HumanMessage(content=user_query)]

    initial_state: AgentState = {
        "messages": initial_messages,
        "tool_results": [],
        "iteration_count": 0,
    }

    final_state = advisor_graph.invoke(initial_state)
    final_answer = _extract_text(final_state["messages"][-1].content)
    iteration_count = final_state.get("iteration_count", 0)
    tool_results = final_state.get("tool_results", [])

    log_path = (
        _save_run_log(user_query, iteration_count, tool_results, final_answer)
        if save_log
        else None
    )

    return {
        "final_answer": final_answer,
        "iteration_count": iteration_count,
        "tool_results": tool_results,
        "messages": final_state["messages"],
        "log_path": str(log_path) if log_path else None,
    }


# ---------------------------------------------------------------------------
# Standalone Quick Test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    sample_query = "What are the prerequisites and learning resources for AI 330?"
    print(f"Query: {sample_query}\n")
    result = run_advisor(sample_query)
    print("\n=== Final Grounded Answer ===")
    print(result["final_answer"])
    print(f"\nIterations used: {result['iteration_count']} | Log saved to: {result['log_path']}")
