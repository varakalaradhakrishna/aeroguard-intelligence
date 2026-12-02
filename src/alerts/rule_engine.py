"""Configurable security rule evaluation and evidence-backed alert generation."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Sequence

from src.database.repository import AeroGuardRepository
from src.intelligence.context_engine import is_hour_in_window
from src.telemetry.simulator import parse_timestamp


class SecurityRuleEngine:
    """Evaluates SQLite-configured security rules against contextualized frame observations."""

    def __init__(self, repo: AeroGuardRepository) -> None:
        self.repo = repo

    def evaluate(
        self,
        session_id: int,
        frame: Dict[str, Any],
        detections: Sequence[Dict[str, Any]],
        telemetry: Optional[Dict[str, Any]],
        event: Dict[str, Any],
        zone_map: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Evaluate all enabled rules and create deduplicated alerts + investigation scaffolds."""
        rules = self.repo.list_rules(enabled_only=True)
        ts = str(frame["timestamp"])
        zone_name = str(event.get("zone_name", "Unknown"))
        zone_info = zone_map.get(zone_name, {})
        dt = parse_timestamp(ts)

        persons = [d for d in detections if d.get("category") == "person"]
        vehicles = [d for d in detections if d.get("category") == "vehicle"]

        triggered_alerts: List[Dict[str, Any]] = []

        for rule in rules:
            rtype = rule["rule_type"]
            rule_zone = str(rule.get("zone_name", "any"))
            if rule_zone not in ("any", "restricted") and rule_zone != zone_name:
                continue

            triggered = False
            reason = ""
            evidence_items: List[str] = []
            recommended = ""
            category = event["event_category"]

            if rtype == "restricted_hours_person" and persons:
                enforce_hours = bool(zone_info.get("enforce_restricted_hours", 1))
                if dt is not None and enforce_hours and is_hour_in_window(dt.hour, int(rule["start_hour"]), int(rule["end_hour"])):
                    triggered = True
                    category = "person_restricted_hours"
                    reason = (
                        f"Person detected in '{zone_name}' at {ts} during configured restricted hours "
                        f"({int(rule['start_hour']):02d}:00–{int(rule['end_hour']):02d}:00 UTC)."
                    )
                    evidence_items = [
                        f"Frame {frame['frame_uid']} @ {ts}",
                        f"{len(persons)} person detection(s) via {persons[0].get('detector_model')}",
                    ]
                    recommended = "Verify gate access logs, inspect adjacent frames in Incident Investigation, and dispatch perimeter check if unauthorized."

            elif rtype == "loitering_duration" and persons:
                min_sec = int(rule.get("min_duration_sec", 60))
                min_cnt = int(rule.get("min_repeat_count", 2))
                prior_persons = self.repo.query_detections(
                    category="person",
                    zone_name=zone_name,
                    session_id=session_id,
                    limit=100,
                )
                if len(prior_persons) >= min_cnt and dt is not None:
                    times = [parse_timestamp(p["timestamp"]) for p in prior_persons]
                    valid_times = [t for t in times if t is not None]
                    if valid_times:
                        span_sec = (max(valid_times) - min(valid_times)).total_seconds()
                        if span_sec >= min_sec:
                            triggered = True
                            category = "loitering_detected"
                            reason = (
                                f"Person category observed {len(prior_persons)} times in '{zone_name}' "
                                f"spanning {int(span_sec)}s (threshold: {min_sec}s)."
                            )
                            evidence_items = [
                                f"Earliest observation: {min(valid_times).strftime('%Y-%m-%dT%H:%M:%SZ')}",
                                f"Latest frame: {frame['frame_uid']} @ {ts}",
                            ]
                            recommended = "Review full frame sequence for movement pattern and verify whether individual has property authorization."

            elif rtype == "restricted_zone_vehicle" and vehicles:
                is_restricted = bool(zone_info.get("is_restricted", 0))
                if is_restricted or (rule_zone == zone_name):
                    triggered = True
                    category = "restricted_zone_vehicle"
                    veh_desc = ", ".join(
                        f"{v.get('color_hint', 'unknown')} {v.get('label', 'vehicle')}".strip()
                        for v in vehicles
                    )
                    reason = f"Vehicle ({veh_desc}) entered restricted zone '{zone_name}' at {ts}."
                    evidence_items = [
                        f"Frame {frame['frame_uid']} @ {ts}",
                        f"Restricted zone flag enabled on '{zone_name}'",
                    ]
                    recommended = "Confirm vehicle authorization for restricted access, capture visual evidence, and log entry timestamp."

            elif rtype == "repeated_observation" and detections:
                min_cnt = int(rule.get("min_repeat_count", 3))
                for cat in sorted({str(d["category"]) for d in detections}):
                    prior_cat = self.repo.query_detections(
                        category=cat,
                        zone_name=zone_name,
                        session_id=session_id,
                        limit=100,
                    )
                    if len(prior_cat) >= min_cnt:
                        triggered = True
                        category = "repeated_observation"
                        reason = (
                            f"Object category '{cat}' observed {len(prior_cat)} times in '{zone_name}' "
                            f"within session #{session_id} (threshold: {min_cnt}). Note: category match only."
                        )
                        evidence_items = [
                            f"Frame {frame['frame_uid']} @ {ts}",
                            f"Total matching category records in zone: {len(prior_cat)}",
                        ]
                        recommended = "Inspect historical appearances in Detection Explorer to determine whether activity reflects routine traffic or repeated entry."
                        break

            elif rtype == "abnormal_telemetry" and telemetry is not None:
                bat = float(telemetry.get("battery_pct", 100.0))
                thresh = float(rule.get("battery_threshold", 20.0))
                gps = str(telemetry.get("gps_status", "OK")).upper()
                flt = str(telemetry.get("flight_status", "PATROL")).upper()
                issues: List[str] = []
                if bat <= thresh:
                    issues.append(f"battery={bat}% (<= {thresh}%)")
                if gps != "OK":
                    issues.append(f"GPS={gps}")
                if any(k in flt for k in ("EMERGENCY", "FAULT", "RTL", "LOST")):
                    issues.append(f"flight_status={flt}")
                if issues:
                    triggered = True
                    category = "abnormal_telemetry"
                    reason = (
                        f"Drone '{telemetry.get('drone_id', 'AG-DRONE-01')}' reported abnormal telemetry at {ts}: "
                        + ", ".join(issues)
                        + "."
                    )
                    evidence_items = [
                        f"Telemetry @ {telemetry.get('timestamp')}",
                        f"Zone: {zone_name}, Alt: {telemetry.get('altitude_m')}m",
                    ]
                    recommended = "Initiate return-to-dock inspection, verify battery health, and confirm GPS lock before resuming patrol."

            if not triggered:
                continue

            if telemetry:
                evidence_items.append(
                    f"Drone {telemetry.get('drone_id')} @ ({telemetry.get('latitude')}, {telemetry.get('longitude')}), "
                    f"alt={telemetry.get('altitude_m')}m, bat={telemetry.get('battery_pct')}%"
                )

            # Deterministic deduplication key per (session, frame, rule)
            dedup_seed = f"{session_id}:{frame['id']}:{rule['rule_code']}"
            alert_uid = f"ALT-{hashlib.sha1(dedup_seed.encode()).hexdigest()[:8].upper()}"

            alert_row, created = self.repo.insert_alert(
                {
                    "alert_uid": alert_uid,
                    "session_id": session_id,
                    "event_id": event["id"],
                    "frame_id": frame["id"],
                    "telemetry_id": telemetry["id"] if telemetry else None,
                    "rule_id": rule["id"],
                    "timestamp": ts,
                    "severity": rule["severity"],
                    "event_category": category,
                    "zone_name": zone_name,
                    "title": f"{rule['name']} — {zone_name}",
                    "reason": reason,
                    "detection_evidence": " | ".join(evidence_items),
                    "recommended_action": recommended,
                    "status": "open",
                }
            )
            if created:
                self._create_investigation_scaffold(alert_row, frame, detections, telemetry, event, rule)
            triggered_alerts.append(alert_row)

        return triggered_alerts

    def _create_investigation_scaffold(
        self,
        alert: Dict[str, Any],
        frame: Dict[str, Any],
        detections: Sequence[Dict[str, Any]],
        telemetry: Optional[Dict[str, Any]],
        event: Dict[str, Any],
        rule: Dict[str, Any],
    ) -> None:
        """Create an evidence-backed investigation workspace record for a new alert."""
        related_events = self.repo.list_events(session_id=alert["session_id"], limit=15)
        timeline = [
            {
                "timestamp": ev["timestamp"],
                "frame_uid": ev["frame_uid"],
                "zone": ev["zone_name"],
                "severity": ev["severity"],
                "summary": ev["summary"],
            }
            for ev in reversed(related_events)
        ]

        det_summary = (
            ", ".join(
                f"{d.get('color_hint', 'unknown')} {d['label']} (model={d['detector_model']}, conf={d['confidence'] if d['confidence'] is not None else 'N/A (simulated)'})"
                for d in detections
            )
            if detections
            else "No visual object detections in triggering frame (telemetry-driven alert)."
        )

        tel_text = (
            f"Telemetry ID #{telemetry['id']} ({'Simulated' if telemetry.get('is_simulated', True) else 'Uploaded'}): "
            f"Drone {telemetry['drone_id']} at ({telemetry['latitude']}, {telemetry['longitude']}), "
            f"alt={telemetry['altitude_m']}m, speed={telemetry['speed_mps']}m/s, bat={telemetry['battery_pct']}%, GPS={telemetry['gps_status']}."
            if telemetry
            else "No telemetry record available within ±30s of the frame timestamp."
        )

        explanation = (
            f"Alert {alert['alert_uid']} was generated because rule '{rule['name']}' ({rule['rule_code']}) matched stored evidence "
            f"in zone '{alert['zone_name']}' on frame {frame['frame_uid']} at {alert['timestamp']}. "
            f"Observed detections: {det_summary}. {tel_text}"
        )

        self.repo.upsert_investigation(
            alert_id=alert["id"],
            incident_summary=alert["reason"],
            timeline=timeline,
            triggered_rules=[
                {
                    "rule_code": rule["rule_code"],
                    "name": rule["name"],
                    "severity": rule["severity"],
                    "description": rule["description"],
                }
            ],
            ai_explanation=explanation,
            missing_information=event["unknowns"],
            recommended_steps=alert["recommended_action"],
            status="open",
        )
