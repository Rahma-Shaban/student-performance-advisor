"""
Student Performance Advisor — Two-Stage LangGraph Agent

Architecture:
    START -> decision_node -> [tool_calls & tool_rounds < 5?]
                                 |-- Yes -> tool_node -> decision_node
                                 |-- No  -> generation_node -> END

- Decision LLM (`model_with_tools`): decides which tools to call or when to stop.
- Tool Node (`tool_node`): executes ML, ChromaDB RAG, and Neo4j Graph tools safely.
- Generation LLM (`model`): writes the final grounded answer from collected observations.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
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
# 1. Configuration & LLM Setup
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parents[0]
LOGS_DIR = ROOT_DIR / "logs"

MAX_ROUNDS = 5
MAX_ITERATIONS = MAX_ROUNDS  

load_dotenv(ROOT_DIR / ".env")

API_KEY = (os.getenv("LLM_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

if not API_KEY or API_KEY == "your_api_key_here":
    raise ValueError("Missing LLM_API_KEY in .env. Please add your Google Gemini API key.")

model = ChatGoogleGenerativeAI(
    model=LLM_MODEL,
    google_api_key=API_KEY,
    temperature=0,
)

# ---------------------------------------------------------------------------
# 2. Existing Tools (ML, ChromaDB RAG, Neo4j Graph)
# ---------------------------------------------------------------------------
@tool
def predict_student_grade(
    hours_studied: float,
    previous_scores: float,
    extracurricular_activities: str,
    sleep_hours: float,
    sample_papers_practiced: float,
) -> str:
    """Predict a student's Performance Index (0-100) using the Scikit-Learn regression model.

    Requires all 5 features:
    - hours_studied (0-24)
    - previous_scores (0-100)
    - extracurricular_activities ("Yes" or "No")
    - sleep_hours (0-24)
    - sample_papers_practiced (0-20)
    """
    errors = []

    numeric_checks = [
        ("hours_studied", hours_studied, 0, 24),
        ("previous_scores", previous_scores, 0, 100),
        ("sleep_hours", sleep_hours, 0, 24),
        ("sample_papers_practiced", sample_papers_practiced, 0, 20),
    ]
    for name, value, low, high in numeric_checks:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"'{name}' must be a number between {low} and {high}.")
        elif value != value or not (low <= value <= high): 
            errors.append(f"'{name}'={value} is out of valid range [{low}, {high}].")

    if not isinstance(extracurricular_activities, str) or extracurricular_activities not in ("Yes", "No"):
        errors.append("'extracurricular_activities' must be exactly 'Yes' or 'No'.")

    if errors:
        return json.dumps(
            {
                "status": "error",
                "message": "Invalid ML prediction inputs.",
                "errors": errors,
            },
            ensure_ascii=False,
        )

    features = {
        "Hours Studied": float(hours_studied),
        "Previous Scores": float(previous_scores),
        "Extracurricular Activities": extracurricular_activities,
        "Sleep Hours": float(sleep_hours),
        "Sample Question Papers Practiced": float(sample_papers_practiced),
    }
    return json.dumps(predict_performance(features), ensure_ascii=False)


@tool
def search_study_guides(
    query: str,
    top_k: int = 4,
    language: Optional[str] = None,
) -> str:
    """Search the ChromaDB vector store of Data Science course PDFs for relevant study passages."""
    if not query or not query.strip():
        return json.dumps({"status": "error", "message": "Search query cannot be empty."})

    k = max(1, min(int(top_k), 8))
    results = search_study_material(query=query.strip(), top_k=k)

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


@tool
def query_curriculum_graph(
    query_type: Literal["prerequisites", "topics_and_resources", "department_curriculum"],
    code: str,
) -> str:
    """Query the Neo4j university curriculum graph.

    Args:
        query_type: "prerequisites", "topics_and_resources", or "department_curriculum".
        code: Course code or course name (e.g., "AI 330", "Convex Optimization Theory")
              or department code ("CS", "IS", "IT", "AI").
    """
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


tools = [
    predict_student_grade,
    search_study_guides,
    query_curriculum_graph,
]

tools_by_name = {t.name: t for t in tools}

model_with_tools = model.bind_tools(tools)

# ---------------------------------------------------------------------------
# 3. Separate Prompts for Decision LLM and Generation LLM
# ---------------------------------------------------------------------------
DECISION_PROMPT = """You are the Decision Controller for the Student Performance Advisor.
Your ONLY job is to inspect the student's question and any previous tool outputs, then decide which tool(s) to call next—or stop calling tools.

Available tools:
1. `predict_student_grade`: Requires ALL 5 inputs (`hours_studied`, `previous_scores`, `extracurricular_activities` as "Yes"/"No", `sleep_hours`, `sample_papers_practiced`).
   - NEVER guess or invent missing values. If any of the 5 inputs are missing, do NOT call this tool; stop and list the missing inputs.
   - For "what-if" comparisons, call this tool for both scenarios.
2. `search_study_guides`: Searches English Data Science course PDFs in ChromaDB (Linear Regression, Perceptron, Matrix Multiplication, Chunking, Vectors/Embeddings, LLM Context Windows & RAG, Weeks 1-3). If the student asks in Arabic, translate the search query to English before calling this tool.
3. `query_curriculum_graph`: Queries Neo4j for:
   - `prerequisites`: Accepts a course code OR course name (e.g., code="AI 330" or code="Convex Optimization Theory") and returns course details, department(s), and prerequisites.
   - `topics_and_resources`: Accepts a course code OR course name (e.g., code="AI 330" or code="Convex Optimization Theory").
   - `department_curriculum`: Accepts a department code (code="CS", "IS", "IT", or "AI").

Decision Rules:
- You may call multiple tools in one round if they are independent, or chain across rounds when one tool's result reveals what to look up next.
- If a tool returns an error or "not_found" and you cannot fix the input, stop calling tools.
- Stop calling tools as soon as you have enough information to answer the request.
- NEVER write the final answer to the student. When no more tools are needed, reply with only a brief internal status note (e.g., "READY" or "MISSING_INFO: previous_scores, sleep_hours, ...").
"""

GENERATION_PROMPT = """You are the Final Answer Generator for the Student Performance Advisor.
Write a clear, helpful, well-structured response to the student using ONLY the student's question and the collected tool observations.

Strict Grounding Rules:
- NEVER invent grades, numbers, course codes, prerequisites, credit counts, resources, URLs, or study passages.
- If tool observations are "(none)" because required inputs are missing (such as any of the 5 features for grade prediction: Hours Studied, Previous Scores, Extracurricular Activities "Yes"/"No", Sleep Hours, Sample Question Papers Practiced), politely ask the student to provide those exact missing details.
- If a tool returned an error, "not_found", or empty results, clearly explain that to the student without guessing.
- If a NOTE says the step limit was reached, clearly organize your response into:
  1. What Was Found (strictly from the observations)
  2. What Remains Unfinished (what could not be completed within the step limit)
- If the student simply greets you or asks what you can do, briefly explain how you can help (grade prediction, Data Science study guide search, and curriculum/prerequisite lookup).
- Always respond in the same language as the student's request (Arabic or English).
"""

# ---------------------------------------------------------------------------
# 4. Agent State
# ---------------------------------------------------------------------------
class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    tool_rounds: int
    stop_reason: str  # "", "completed", "missing_info", or "max_rounds_reached"


# ---------------------------------------------------------------------------
# 5. Helper Functions
# ---------------------------------------------------------------------------
def _normalize_chat_history(chat_history):
    """Convert chat_history items into clean HumanMessage/AIMessage objects.

    Filters out ToolMessages or internal tool-call messages from earlier turns
    so prior observations never mix with the current turn.
    """
    normalized = []
    for item in (chat_history or []):
        if isinstance(item, HumanMessage):
            normalized.append(item)
        elif isinstance(item, AIMessage):
            # Keep only final text replies from previous turns (skip intermediate tool calls)
            if not getattr(item, "tool_calls", None) and _extract_text(item.content):
                normalized.append(AIMessage(content=_extract_text(item.content)))
        elif isinstance(item, dict):
            role = str(item.get("role", "")).strip().lower()
            content = str(item.get("content", "")).strip()
            if not content:
                continue
            if role in ("user", "human"):
                normalized.append(HumanMessage(content=content))
            elif role in ("assistant", "ai"):
                normalized.append(AIMessage(content=content))
    return normalized


def _extract_text(content):
    """Extract plain text whether Gemini returns a string or a list of content blocks."""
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


def _safe_parse_json(raw):
    """Parse JSON strings cleanly for logs, or keep the raw text on failure."""
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return raw


def _collect_tool_results(turn_messages):
    """Extract structured round-by-round tool logs from this turn's messages."""
    tool_msgs_by_id = {
        m.tool_call_id: m for m in turn_messages if isinstance(m, ToolMessage)
    }

    tool_results = []
    round_num = 0
    for msg in turn_messages:
        calls = getattr(msg, "tool_calls", None)
        if not calls:
            continue

        # Only count rounds whose tool calls were actually executed in tool_node
        executed = [tc for tc in calls if tc.get("id") in tool_msgs_by_id]
        if not executed:
            continue

        round_num += 1
        for tc in executed:
            tmsg = tool_msgs_by_id[tc["id"]]
            tool_results.append(
                {
                    "iteration": round_num,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "action": tc["name"],
                    "tool_input": tc["args"],
                    "tool_output": _safe_parse_json(tmsg.content),
                }
            )
    return tool_results


# ---------------------------------------------------------------------------
# 6. LangGraph Nodes & Routing
# ---------------------------------------------------------------------------
def decision_node(state):
    """Decision LLM: selects the next tool(s) to call or sets an explicit stop_reason."""
    msgs = [SystemMessage(DECISION_PROMPT)] + state["messages"]
    response = model_with_tools.invoke(msgs)

    has_calls = bool(getattr(response, "tool_calls", None))
    if has_calls:
        stop_reason = "max_rounds_reached" if state["tool_rounds"] >= MAX_ROUNDS else ""
    else:
        note = _extract_text(response.content).upper()
        stop_reason = "missing_info" if "MISSING_INFO" in note else "completed"

    return {"messages": [response], "stop_reason": stop_reason}


def route_after_decision(state):
    """Route to tool_node if tools were requested and we are below MAX_ROUNDS."""
    last = state["messages"][-1]

    if getattr(last, "tool_calls", None) and state["tool_rounds"] < MAX_ROUNDS:
        return "tool_node"

    return "generation_node"



def tool_node(state):
    """Execute requested tools and return their results."""

    results = []

    for tc in state["messages"][-1].tool_calls:
        tool_name = tc["name"]
        tool_args = tc["args"]

        try:
            result = tools_by_name[tool_name].invoke(tool_args)
        except Exception as e:
            result = f"Tool error: {e}"

        print(f"Tool: {tool_name} | Args: {tool_args}")

        results.append(
            ToolMessage(
                content=str(result),
                name=tool_name,
                tool_call_id=tc["id"]
            )
        )

    return {
        "messages": results,
        "tool_rounds": state["tool_rounds"] + 1
    }



def generation_node(state):
    """Generation LLM (base model): produces the final grounded answer."""
    msgs = state["messages"]

    # Get the latest student question (and keep earlier turns if in multi-turn chat)
    human_indices = [i for i, m in enumerate(msgs) if isinstance(m, HumanMessage)]
    last_human_idx = human_indices[-1]
    question = _extract_text(msgs[last_human_idx].content)

    # Collect ToolMessages produced during this turn
    turn_msgs = msgs[last_human_idx:]
    evidence = [
        f"{m.name}: {m.content}"
        for m in turn_msgs
        if isinstance(m, ToolMessage)
    ]

    prompt_parts = []
    if last_human_idx > 0:
        history_lines = [
            f"{'Student' if isinstance(m, HumanMessage) else 'Advisor'}: {_extract_text(m.content)}"
            for m in msgs[:last_human_idx]
            if not isinstance(m, ToolMessage) and _extract_text(m.content)
        ]
        if history_lines:
            prompt_parts.append("Previous Conversation:\n" + "\n".join(history_lines))

    prompt_parts.append(f"Question: {question}")
    prompt_parts.append("Observations:\n" + "\n".join(evidence or ["(none)"]))

    last_decision = msgs[-1]
    stop_reason = state.get("stop_reason", "")

    if stop_reason == "max_rounds_reached":
        prompt_parts.append(
            f"NOTE: Step limit ({MAX_ROUNDS} tool rounds) reached while additional tool calls "
            "were still requested. Clearly state what was found and what tasks remain unfinished."
        )
    elif stop_reason == "missing_info":
        decision_note = _extract_text(last_decision.content)
        prompt_parts.append(
            f"NOTE: Required information is missing ({decision_note}). "
            "Ask the student for these missing details without inventing values."
        )

    prompt = "\n\n".join(prompt_parts)

    reply = model.invoke([
        SystemMessage(GENERATION_PROMPT),
        HumanMessage(prompt),
    ])

    return {"messages": [reply]}


# ---------------------------------------------------------------------------
# 7. Build & Compile the LangGraph Workflow
# ---------------------------------------------------------------------------
builder = StateGraph(AgentState)

builder.add_node("decision_node", decision_node)
builder.add_node("tool_node", tool_node)
builder.add_node("generation_node", generation_node)

builder.add_edge(START, "decision_node")

builder.add_conditional_edges(
    "decision_node",
    route_after_decision,
    ["tool_node", "generation_node"],
)

builder.add_edge("tool_node", "decision_node")
builder.add_edge("generation_node", END)

agent = builder.compile()


# ---------------------------------------------------------------------------
# 8. Logging & Public Runner
# ---------------------------------------------------------------------------
def _save_run_log(user_query, total_rounds, stop_reason, tool_results, final_answer):
    """Save a timestamped JSON trace of the run inside logs/."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOGS_DIR / f"agent_run_{stamp}.json"

    payload = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "user_query": user_query,
        "total_tool_rounds": total_rounds,
        "max_rounds": MAX_ROUNDS,
        "stop_reason": stop_reason,
        "iterations": tool_results,
        "final_answer": final_answer,
    }
    log_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return log_path


def run_advisor(user_query, chat_history=None, save_log=True):
    """Run one advising turn through the two-stage LangGraph agent."""
    history = _normalize_chat_history(chat_history)
    initial_messages = history + [HumanMessage(content=user_query)]

    final_state = agent.invoke({
        "messages": initial_messages,
        "tool_rounds": 0,
        "stop_reason": "",
    })

    messages = final_state["messages"]
    iteration_count = final_state["tool_rounds"]
    stop_reason = final_state.get("stop_reason", "")
    final_answer = _extract_text(messages[-1].content)
    tool_results = _collect_tool_results(messages[len(history):])

    log_path = (
        _save_run_log(user_query, iteration_count, stop_reason, tool_results, final_answer)

        if save_log
        else None
    )

    return {
        "final_answer": final_answer,
        "iteration_count": iteration_count,
        "tool_results": tool_results,
        "messages": messages,
        "log_path": str(log_path) if log_path else None,
    }


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    sample_query = "What are the prerequisites for AI 330 and what resources should I use to study it?"
    print(f"Query: {sample_query}\n")
    result = run_advisor(sample_query)
    print("\n=== Final Grounded Answer ===")
    print(result["final_answer"])
    print(f"\nTool rounds used: {result['iteration_count']}/{MAX_ROUNDS} | Log: {result['log_path']}")
