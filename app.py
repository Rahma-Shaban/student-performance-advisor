"""
Student Performance Advisor — Minimal Streamlit Chat Interface

Launch the app:
    streamlit run app.py
"""

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from agent import MAX_ITERATIONS, run_advisor

# ---------------------------------------------------------------------------
# Page Setup
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Student Performance Advisor",
    page_icon="🎓",
    layout="centered",
)

st.title("🎓 Student Performance Advisor")
st.caption("LangGraph Agent • Scikit-Learn ML • ChromaDB RAG • Neo4j Knowledge Graph")

# ---------------------------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------------------------
if "chat_display" not in st.session_state:
    # Stores UI bubbles: {"role": "user"|"assistant", "content": str, "tool_results": list, "iterations": int}
    st.session_state.chat_display = []

if "lc_history" not in st.session_state:
    # Stores LangChain HumanMessage / AIMessage pairs for multi-turn context
    st.session_state.lc_history = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

# ---------------------------------------------------------------------------
# Minimal Sidebar (Tools Info + Demo Prompts + Reset)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("About the Advisor")
    st.markdown(
        """
        This agent dynamically chooses between **3 tools** (up to **5 iterations**):
        - **ML Regression**: Predicts Performance Index (0–100) & *"what-if"* scenarios.
        - **ChromaDB RAG**: Searches Data Science course PDFs.
        - **Neo4j Graph**: Looks up prerequisites, topics, resources, and department credits.
        """
    )

    st.divider()
    st.subheader("Try an Example")
    example_prompts = [
        "What are the prerequisites and learning resources for AI 330?",
        (
            "I study 6 hours, scored 75 previously, do extracurriculars (Yes), "
            "sleep 7 hours, and practiced 4 sample papers. What is my predicted grade, "
            "and what if I study 9 hours and practice 8 sample papers?"
        ),
        "Explain Linear Regression from our study materials and list the AI department credit requirements.",
        "Can you predict my final grade? I study 7 hours a day.",
    ]
    for idx, example in enumerate(example_prompts, start=1):
        label = example if len(example) <= 55 else example[:55] + "..."
        if st.button(f"{idx}. {label}", key=f"ex_{idx}", use_container_width=True):
            st.session_state.pending_prompt = example

    st.divider()
    if st.button("Clear Conversation", use_container_width=True):
        st.session_state.chat_display = []
        st.session_state.lc_history = []
        st.session_state.pending_prompt = None
        st.rerun()

# ---------------------------------------------------------------------------
# Render Existing Conversation
# ---------------------------------------------------------------------------
for msg in st.session_state.chat_display:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg.get("tool_results"):
            iters = msg.get("iterations", 0)
            with st.expander(f"🔍 Agent Tool Trace ({iters}/{MAX_ITERATIONS} iterations)"):
                for step in msg["tool_results"]:
                    st.markdown(f"**Iteration {step['iteration']} — `{step['action']}`**")
                    st.json({"input": step["tool_input"], "output": step["tool_output"]})

# ---------------------------------------------------------------------------
# Handle New User Input (Chat Box or Example Button)
# ---------------------------------------------------------------------------
user_input = st.chat_input("Ask about grade prediction, study topics, or course prerequisites...")
prompt = user_input or st.session_state.pending_prompt
st.session_state.pending_prompt = None

if prompt:
    # Show user message immediately
    st.session_state.chat_display.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call the LangGraph agent and display grounded response + trace
    with st.chat_message("assistant"):
        with st.spinner("Consulting tools and generating grounded advice..."):
            try:
                result = run_advisor(prompt, chat_history=st.session_state.lc_history)
                answer = result["final_answer"]
                tool_results = result["tool_results"]
                iterations = result["iteration_count"]

                st.markdown(answer)
                if tool_results:
                    with st.expander(f"🔍 Agent Tool Trace ({iterations}/{MAX_ITERATIONS} iterations)"):
                        for step in tool_results:
                            st.markdown(f"**Iteration {step['iteration']} — `{step['action']}`**")
                            st.json({"input": step["tool_input"], "output": step["tool_output"]})

                # Save turn into UI and LangChain conversation history
                st.session_state.chat_display.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "tool_results": tool_results,
                        "iterations": iterations,
                    }
                )
                st.session_state.lc_history.append(HumanMessage(content=prompt))
                st.session_state.lc_history.append(AIMessage(content=answer))
            except Exception as exc:  # noqa: BLE001
                error_msg = f"Sorry, an error occurred while running the advisor: `{exc}`"
                st.error(error_msg)
                st.session_state.chat_display.append({"role": "assistant", "content": error_msg})
