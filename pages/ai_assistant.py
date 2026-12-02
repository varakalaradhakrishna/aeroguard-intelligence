"""Page 6: AI Security Assistant powered by LangChain + SQLite Retrieval."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.assistant.agent import SecurityAssistantAgent
from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig


EXAMPLE_QUESTIONS = [
    "What vehicles were detected today?",
    "Was any person detected near the main gate at midnight?",
    "Show all blue vehicles detected near the garage.",
    "What happened before the critical alert?",
    "Which frames contain people?",
    "Summarize today's security activity.",
]


def render_ai_assistant_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render the LangChain-grounded AI Security Assistant page."""
    provider = config.active_llm_provider
    if provider == "sqlite_fallback":
        mode_badge = '<span class="ag-pill ag-pill-cyan">SQLITE-GROUNDED FALLBACK MODE (NO EXTERNAL LLM KEY)</span>'
    else:
        mode_badge = f'<span class="ag-pill ag-pill-green">LANGCHAIN + {provider.upper()} ACTIVE</span>'

    st.markdown(
        f"""
        <div class="ag-card" style="margin-bottom:1rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
            <div>
                <div style="font-weight:600;color:#F8FAFC;">Evidence-Grounded Security Q&A</div>
                <div style="font-size:0.84rem;color:#94A3B8;">Retrieves matching SQLite frames, detections, telemetry, and alerts via LangChain before generating an answer.</div>
            </div>
            {mode_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("**Quick Assessment Queries**")
    q_cols = st.columns(3)
    queued_question = None
    for idx, q_text in enumerate(EXAMPLE_QUESTIONS):
        with q_cols[idx % 3]:
            if st.button(q_text, key=f"ai_chip_{idx}", use_container_width=True):
                queued_question = q_text

    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = []

    col_hdr1, col_hdr2 = st.columns([4, 1])
    with col_hdr2:
        if st.button("Clear Chat", key="ai_clear_chat", use_container_width=True):
            st.session_state["ai_chat_history"] = []
            st.rerun()

    # Display chat history
    for msg in st.session_state["ai_chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("mode"):
                st.caption(f"Mode: {msg['mode']}")
            if msg.get("cited_frames") or msg.get("cited_alerts"):
                with st.expander("View Cited SQLite Evidence"):
                    if msg.get("cited_alerts"):
                        st.markdown("**Cited Alerts:** " + ", ".join(f"`{a}`" for a in msg["cited_alerts"]))
                    if msg.get("cited_frames"):
                        st.markdown("**Cited Frames:** " + ", ".join(f"`{f}`" for f in msg["cited_frames"]))
                        thumb_cols = st.columns(min(4, len(msg["cited_frames"])))
                        for t_idx, f_uid in enumerate(msg["cited_frames"][:4]):
                            f_row = repo.get_frame_by_uid(f_uid)
                            if f_row:
                                img_p = f_row.get("annotated_path") or f_row.get("image_path")
                                if img_p and Path(img_p).exists():
                                    thumb_cols[t_idx].image(img_p, caption=f_uid, use_container_width=True)

    user_prompt = st.chat_input("Ask about detections, timestamps, vehicles, people, or alerts...")
    active_query = queued_question or user_prompt

    if active_query:
        st.session_state["ai_chat_history"].append({"role": "user", "content": active_query})
        agent = SecurityAssistantAgent(repo, config)
        with st.spinner("Retrieving SQLite evidence and synthesizing answer..."):
            resp = agent.ask(active_query)

        st.session_state["ai_chat_history"].append(
            {
                "role": "assistant",
                "content": resp.answer,
                "mode": resp.mode,
                "cited_frames": resp.cited_frames,
                "cited_alerts": resp.cited_alerts,
            }
        )
        st.rerun()
