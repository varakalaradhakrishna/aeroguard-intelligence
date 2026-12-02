"""LangChain-powered AI Security Assistant with deterministic SQLite fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from src.assistant.retriever import EvidenceRetriever, RetrievedEvidence
from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig
from src.utilities.logger import get_logger

logger = get_logger(__name__)


SYSTEM_PROMPT = """You are the AeroGuard Intelligence Security Analyst Assistant.
Answer the operator's question strictly using the retrieved SQLite evidence below.
Rules:
1. Cite exact Frame IDs (e.g., FRM-...), timestamps, zones, and Alert IDs (ALT-...).
2. Never invent detections, vehicle makes/models, confidence scores, or timestamps not present in the evidence.
3. Explicitly note when information is missing or unavailable (e.g., license plates or identities are not established).
4. Keep the answer concise, structured, and factual.

Retrieved Evidence:
{context}
"""


@dataclass
class AssistantResponse:
    """Structured answer returned by the Security Assistant."""

    answer: str
    mode: str
    evidence: RetrievedEvidence
    cited_frames: List[str] = field(default_factory=list)
    cited_alerts: List[str] = field(default_factory=list)


class SecurityAssistantAgent:
    """LangChain-orchestrated Q&A workflow grounded in SQLite monitoring records."""

    def __init__(self, repo: AeroGuardRepository, config: AppConfig) -> None:
        self.repo = repo
        self.config = config
        self.retriever = EvidenceRetriever(repo)
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                ("human", "{question}"),
            ]
        )

    def _synthesize_fallback_answer(self, payload: Dict[str, Any]) -> str:
        """Deterministic, evidence-grounded answer synthesis using retrieved SQLite rows."""
        question: str = payload["question"]
        ev: RetrievedEvidence = payload["evidence"]
        ql = question.lower()

        if ev.is_empty:
            kpis = self.repo.get_kpis()
            if kpis["total_frames"] == 0:
                return (
                    "No monitoring frames or detections are currently stored in the AeroGuard database. "
                    "Start a simulation in **Live Monitoring** or process a video in **Video Intelligence** first, "
                    "then ask your question again."
                )
            return (
                f"No stored records matched your query (`{question}`). "
                f"Currently the database holds {kpis['total_frames']} processed frame(s), "
                f"{kpis['total_detections']} detection(s), and {kpis['total_alerts']} alert(s). "
                "Try broadening the time window, zone name, or object category."
            )

        lines: List[str] = []

        # Summary intent
        if any(w in ql for w in ("summarize", "summary", "overview", "today", "activity")):
            kpis = self.repo.get_kpis()
            lines.append(
                f"**Security Activity Summary (Grounded in SQLite):** "
                f"{kpis['total_frames']} frames processed, {kpis['total_detections']} object detections, "
                f"and {kpis['total_alerts']} alerts ({kpis['severity_counts']['critical']} critical, "
                f"{kpis['severity_counts']['warning']} warning, {kpis['severity_counts']['info']} info)."
            )

        # Why alert generated / alert explanation
        if ev.alerts:
            lines.append("**Matching Security Alerts:**")
            for a in ev.alerts[:6]:
                lines.append(
                    f"- **{a['alert_uid']}** (`{a['severity'].upper()}`, status: `{a['status']}`) at `{a['timestamp']}` "
                    f"in **{a['zone_name']}** (Frame `{a['frame_uid']}`): {a['reason']}"
                )

        # Detections breakdown
        if ev.detections:
            lines.append(f"**Observed Detections ({len(ev.detections)} matching record(s)):**")
            for d in ev.detections[:10]:
                col = d.get("color_hint", "unknown")
                desc = f"{col} {d['label']}" if col and col != "unknown" else d["label"]
                conf_txt = f"conf={d['confidence']:.2f}" if d.get("confidence") is not None else "simulated fixture"
                lines.append(
                    f"- Frame `{d['frame_uid']}` at `{d['timestamp']}` in **{d['zone_name']}**: "
                    f"**{desc}** ({d['category']}, {conf_txt}, model `{d['detector_model']}`)"
                )
            if len(ev.detections) > 10:
                lines.append(f"- *...and {len(ev.detections) - 10} additional matching detection record(s).*")
        elif "which frames" in ql or "person" in ql or "vehicle" in ql:
            lines.append("**Detections:** No object detections matched the specified filters.")

        # Events timeline (especially useful for "before critical alert")
        if ev.events and ("before" in ql or "timeline" in ql or not ev.detections):
            lines.append("**Chronological Event Timeline:**")
            for e in sorted(ev.events, key=lambda x: x["timestamp"])[:10]:
                lines.append(f"- `{e['timestamp']}` | Frame `{e['frame_uid']}` | **{e['zone_name']}**: {e['summary']}")

        # Explicit transparency / limitations note
        if "f150" in ql or "f-150" in ql:
            lines.append(
                "*Verification note:* Object detection identifies vehicle categories (e.g., `truck`, `car`) and HSV crop color (`blue`). "
                "Exact vehicle make/model (e.g., Ford F150) is not verified by a fine-grained vehicle classifier unless noted in a simulated scenario fixture."
            )
        else:
            lines.append(
                "*Evidence note:* All frame IDs, timestamps, and alerts above are read directly from SQLite; "
                "individual identities and license plates are unavailable from aerial frames alone."
            )

        return "\n\n".join(lines)

    def _call_optional_llm(self, formatted_messages: Any, evidence: RetrievedEvidence, question: str) -> tuple[str, str]:
        """Try optional external LLM via LangChain when an API key is set; fallback cleanly if not."""
        if self.config.has_openai_key:
            try:
                from langchain.chat_models import init_chat_model

                llm = init_chat_model(self.config.openai_model, model_provider="openai", temperature=0.1)
                msg = llm.invoke(formatted_messages)
                return str(msg.content), f"LangChain + OpenAI ({self.config.openai_model})"
            except Exception as exc:
                logger.warning("OpenAI LangChain call failed; using SQLite fallback: %s", exc)

        if self.config.has_google_key:
            try:
                from langchain.chat_models import init_chat_model

                llm = init_chat_model(self.config.gemini_model, model_provider="google_genai", temperature=0.1)
                msg = llm.invoke(formatted_messages)
                return str(msg.content), f"LangChain + Gemini ({self.config.gemini_model})"
            except Exception as exc:
                logger.warning("Gemini LangChain call failed; using SQLite fallback: %s", exc)

        answer = self._synthesize_fallback_answer({"question": question, "evidence": evidence})
        return answer, "Database-Backed Grounded Fallback (LangChain Retrieval — No External LLM Key)"

    def ask(self, question: str) -> AssistantResponse:
        """Execute the LangChain retrieval-and-grounding pipeline for a user question."""
        def _retrieve_step(q: str) -> Dict[str, Any]:
            ev = self.retriever.retrieve(q)
            return {"question": q, "evidence": ev, "context": ev.format_context_block()}

        def _answer_step(state: Dict[str, Any]) -> AssistantResponse:
            formatted = self.prompt.format_messages(context=state["context"], question=state["question"])
            answer, mode = self._call_optional_llm(formatted, state["evidence"], state["question"])
            ev: RetrievedEvidence = state["evidence"]
            cited_frames = sorted({d["frame_uid"] for d in ev.detections if "frame_uid" in d} | {f["frame_uid"] for f in ev.frames if "frame_uid" in f})
            cited_alerts = sorted({a["alert_uid"] for a in ev.alerts if "alert_uid" in a})
            return AssistantResponse(
                answer=answer,
                mode=mode,
                evidence=ev,
                cited_frames=cited_frames[:15],
                cited_alerts=cited_alerts[:10],
            )

        chain = RunnableLambda(_retrieve_step) | RunnableLambda(_answer_step)
        return chain.invoke(question)
