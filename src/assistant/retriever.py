"""Evidence retriever querying SQLite monitoring records for the AI Security Assistant."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.database.repository import AeroGuardRepository


@dataclass
class RetrievedEvidence:
    """Grounded SQLite records retrieved for a natural-language security question."""

    query: str
    filters_applied: Dict[str, Any] = field(default_factory=dict)
    detections: List[Dict[str, Any]] = field(default_factory=list)
    alerts: List[Dict[str, Any]] = field(default_factory=list)
    events: List[Dict[str, Any]] = field(default_factory=list)
    frames: List[Dict[str, Any]] = field(default_factory=list)
    telemetry: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not (self.detections or self.alerts or self.events or self.frames)

    def format_context_block(self) -> str:
        """Render retrieved SQLite records as a compact, auditable context string."""
        sections: List[str] = []
        if self.alerts:
            lines = [
                f"- {a['alert_uid']} | {a['timestamp']} | {a['severity'].upper()} | zone={a['zone_name']} | "
                f"frame={a['frame_uid']} | status={a['status']} | reason={a['reason']}"
                for a in self.alerts[:15]
            ]
            sections.append("ALERTS:\n" + "\n".join(lines))
        if self.detections:
            lines = [
                f"- {d['frame_uid']} @ {d['timestamp']} | zone={d['zone_name']} | "
                f"{d.get('color_hint', 'unknown')} {d['label']} ({d['category']}) | "
                f"model={d['detector_model']} | conf={d['confidence'] if d['confidence'] is not None else 'N/A (sim)'}"
                for d in self.detections[:25]
            ]
            sections.append("DETECTIONS:\n" + "\n".join(lines))
        if self.events:
            lines = [
                f"- {e['event_uid']} | {e['timestamp']} | frame={e['frame_uid']} | zone={e['zone_name']} | {e['summary']}"
                for e in self.events[:20]
            ]
            sections.append("SECURITY EVENTS:\n" + "\n".join(lines))
        if self.frames and not self.detections:
            lines = [
                f"- {f['frame_uid']} @ {f['timestamp']} | zone={f['zone_name']} | detections={f.get('detection_count', 0)}"
                for f in self.frames[:15]
            ]
            sections.append("FRAMES:\n" + "\n".join(lines))
        return "\n\n".join(sections) if sections else "NO MATCHING RECORDS FOUND IN SQLITE."


class EvidenceRetriever:
    """Translates natural-language security queries into grounded SQLite lookups."""

    COLOR_WORDS = ("blue", "red", "green", "yellow", "white", "black", "silver", "orange")
    ZONE_KEYWORDS = {
        "main gate": "Main Gate",
        "gate": "Main Gate",
        "garage": "Garage Driveway",
        "driveway": "Garage Driveway",
        "perimeter": "Perimeter Fence",
        "fence": "Perimeter Fence",
        "loading": "Loading Bay",
        "courtyard": "Courtyard",
    }

    def __init__(self, repo: AeroGuardRepository) -> None:
        self.repo = repo

    def retrieve(self, question: str) -> RetrievedEvidence:
        q = (question or "").strip()
        ql = q.lower()
        ev = RetrievedEvidence(query=q)

        # Parse structured filters from question
        category: Optional[str] = None
        if any(w in ql for w in ("person", "people", "pedestrian", "someone", "human", "loiter")):
            category = "person"
        elif any(w in ql for w in ("vehicle", "vehicles", "car", "truck", "f150", "f-150", "pickup")):
            category = "vehicle"

        color_hint: Optional[str] = None
        for col in self.COLOR_WORDS:
            if re.search(rf"\b{col}\b", ql):
                color_hint = col
                break

        zone_name: Optional[str] = None
        for kw, z_val in self.ZONE_KEYWORDS.items():
            if kw in ql:
                zone_name = z_val
                break

        time_query: Optional[str] = None
        time_match = re.search(r"\b(\d{2}:\d{2})\b", ql)
        if time_match:
            time_query = time_match.group(1)
        elif "midnight" in ql:
            time_query = "00:0"

        severity: Optional[str] = None
        for sev in ("critical", "warning", "info"):
            if sev in ql:
                severity = sev
                break

        alert_uid_match = re.search(r"\b(ALT-[A-Z0-9]+)\b", q.upper())
        frame_uid_match = re.search(r"\b(FRM-[A-Z0-9-]+)\b", q.upper())

        ev.filters_applied = {
            "category": category,
            "color_hint": color_hint,
            "zone_name": zone_name,
            "time_query": time_query,
            "severity": severity,
            "alert_uid": alert_uid_match.group(1) if alert_uid_match else None,
            "frame_uid": frame_uid_match.group(1) if frame_uid_match else None,
        }

        # Special temporal pattern: "what happened before the critical alert"
        if "before" in ql and "alert" in ql:
            crit_alerts = self.repo.list_alerts(severity=severity or "critical", limit=1)
            if not crit_alerts:
                crit_alerts = self.repo.list_alerts(limit=1)
            if crit_alerts:
                target_alert = crit_alerts[0]
                ev.alerts = [target_alert]
                all_events = self.repo.list_events(session_id=target_alert["session_id"], limit=100)
                ev.events = [e for e in all_events if e["timestamp"] <= target_alert["timestamp"]]
                all_dets = self.repo.query_detections(session_id=target_alert["session_id"], limit=100)
                ev.detections = [d for d in all_dets if d["timestamp"] <= target_alert["timestamp"]]
                ev.frames = self.repo.list_frames(session_id=target_alert["session_id"], limit=50)
                return ev

        # Specific Alert lookup
        if alert_uid_match:
            uid = alert_uid_match.group(1)
            all_alerts = self.repo.list_alerts(limit=200)
            matched = [a for a in all_alerts if a["alert_uid"] == uid]
            ev.alerts = matched
            if matched:
                a0 = matched[0]
                ev.detections = self.repo.get_detections_for_frame(a0["frame_id"])
                frame = self.repo.get_frame(a0["frame_id"])
                if frame:
                    ev.frames = [frame]
                    ev.detections = [
                        {**d, "frame_uid": frame["frame_uid"]} for d in ev.detections
                    ]
                ev.events = self.repo.list_events(session_id=a0["session_id"], limit=20)
            return ev

        # Specific Frame lookup
        if frame_uid_match:
            frame = self.repo.get_frame_by_uid(frame_uid_match.group(1))
            if frame:
                ev.frames = [frame]
                dets = self.repo.get_detections_for_frame(frame["id"])
                ev.detections = [{**d, "frame_uid": frame["frame_uid"]} for d in dets]
            return ev

        # General filtered queries
        ev.detections = self.repo.query_detections(
            category=category,
            color_hint=color_hint,
            zone_name=zone_name,
            timestamp_query=time_query,
            limit=100,
        )
        alerts = self.repo.list_alerts(severity=severity, limit=100)
        if zone_name:
            alerts = [a for a in alerts if a["zone_name"] == zone_name]
        if time_query:
            alerts = [a for a in alerts if time_query in a["timestamp"]]
        ev.alerts = alerts

        events = self.repo.list_events(limit=100)
        if zone_name:
            events = [e for e in events if e["zone_name"] == zone_name]
        if time_query:
            events = [e for e in events if time_query in e["timestamp"]]
        if category:
            events = [e for e in events if category in e["event_category"] or category in e["summary"].lower()]
        ev.events = events

        ev.frames = self.repo.list_frames(
            search_text=time_query or zone_name,
            zone_name=zone_name,
            limit=50,
        )
        return ev
