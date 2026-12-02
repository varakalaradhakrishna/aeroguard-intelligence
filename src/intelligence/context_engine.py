"""Context-aware security event synthesis connecting vision, telemetry, zones, and history."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from src.database.repository import AeroGuardRepository
from src.telemetry.simulator import parse_timestamp


def is_hour_in_window(hour: int, start_hour: int, end_hour: int) -> bool:
    """Check if hour (0-23) falls within [start_hour, end_hour), supporting overnight wraparound."""
    if start_hour == end_hour:
        return False
    if start_hour < end_hour:
        return start_hour <= hour < end_hour
    return hour >= start_hour or hour < end_hour


class ContextAnalyzer:
    """Synthesizes structured, explainable security events from raw observations."""

    def __init__(self, repo: AeroGuardRepository) -> None:
        self.repo = repo

    def analyze_frame_context(
        self,
        session_id: int,
        frame: Dict[str, Any],
        detections: Sequence[Dict[str, Any]],
        telemetry: Optional[Dict[str, Any]],
        zone_map: Dict[str, Dict[str, Any]],
        restricted_hours: tuple[int, int] = (22, 5),
    ) -> Dict[str, Any]:
        """Combine visual detections, timestamp, telemetry, zone status, and session history."""
        ts = str(frame["timestamp"])
        zone_name = str(frame.get("zone_name") or (telemetry.get("zone_name") if telemetry else "Unknown"))
        zone_info = zone_map.get(zone_name, {})
        is_restricted_zone = bool(zone_info.get("is_restricted", 0))
        enforce_hours = bool(zone_info.get("enforce_restricted_hours", 1))

        dt = parse_timestamp(ts)
        in_restricted_hours = (
            is_hour_in_window(dt.hour, restricted_hours[0], restricted_hours[1])
            if dt is not None and enforce_hours
            else False
        )

        # Categorize detections
        persons = [d for d in detections if d.get("category") == "person"]
        vehicles = [d for d in detections if d.get("category") == "vehicle"]
        others = [d for d in detections if d.get("category") not in ("person", "vehicle")]

        # Historical category count in same session + zone prior to this frame
        history_notes: List[str] = []
        for cat in {d.get("category") for d in detections}:
            prior = self.repo.query_detections(
                category=str(cat),
                zone_name=zone_name if zone_name != "Unknown" else None,
                session_id=session_id,
                limit=50,
            )
            prior_other_frames = [p for p in prior if int(p["frame_id"]) != int(frame["id"])]
            if prior_other_frames:
                history_notes.append(
                    f"{len(prior_other_frames)} prior '{cat}' category observation(s) in {zone_name} "
                    "(category match only; physical identity re-identification is not established)"
                )

        # Telemetry condition check
        abnormal_telemetry = False
        telemetry_summary = "No telemetry linked for this timestamp."
        if telemetry:
            bat = float(telemetry.get("battery_pct", 100.0))
            gps = str(telemetry.get("gps_status", "OK"))
            flt = str(telemetry.get("flight_status", "PATROL"))
            sim_tag = "Simulated" if telemetry.get("is_simulated", True) else "Uploaded"
            telemetry_summary = (
                f"{sim_tag} telemetry ({telemetry.get('drone_id', 'AG-DRONE-01')}): "
                f"zone={zone_name}, alt={telemetry.get('altitude_m')}m, speed={telemetry.get('speed_mps')}m/s, "
                f"battery={bat}%, GPS={gps}, flight={flt}."
            )
            if bat <= 20.0 or gps.upper() != "OK" or any(k in flt.upper() for k in ("EMERGENCY", "FAULT", "RTL", "LOST")):
                abnormal_telemetry = True

        # Determine event category, severity, and factual summary
        event_category = "routine_patrol"
        severity = "info"
        summary_parts: List[str] = []

        if persons:
            summary_parts.append(f"{len(persons)} person(s) observed in {zone_name} at {ts}")
            if in_restricted_hours:
                event_category = "person_restricted_hours"
                severity = "critical"
            else:
                event_category = "person_observation"

        if vehicles:
            veh_descs = []
            for v in vehicles:
                col = v.get("color_hint", "unknown")
                lbl = v.get("label", "vehicle")
                veh_descs.append(f"{col} {lbl}" if col != "unknown" else lbl)
            summary_parts.append(f"Vehicle(s) [{', '.join(veh_descs)}] observed in {zone_name} at {ts}")
            if is_restricted_zone:
                event_category = "restricted_zone_vehicle"
                severity = "critical"
            elif event_category == "routine_patrol":
                event_category = "vehicle_observation"

        if others and not persons and not vehicles:
            summary_parts.append(f"{len(others)} other object(s) observed in {zone_name} at {ts}")
            event_category = "other_observation"

        if abnormal_telemetry:
            summary_parts.append("Abnormal drone telemetry reported")
            if severity == "info":
                severity = "warning"
            if event_category == "routine_patrol":
                event_category = "abnormal_telemetry"

        if not summary_parts:
            summary = f"Routine sweep of {zone_name} at {ts} with no objects detected."
        else:
            summary = "; ".join(summary_parts) + "."

        # Build transparent context details & unknowns
        context_lines = [
            f"What: {summary}",
            f"Where: {zone_name} ({'Restricted Zone' if is_restricted_zone else 'Monitored Zone'}).",
            f"When: {ts} ({'Within configured restricted hours' if in_restricted_hours else 'Outside restricted hours'}).",
            f"Telemetry: {telemetry_summary}",
        ]
        if frame.get("ai_caption"):
            context_lines.append(f"VLM Caption ({frame.get('caption_model')}): {frame['ai_caption']}")
        if history_notes:
            context_lines.append("History: " + "; ".join(history_notes))

        unknowns: List[str] = []
        if persons:
            unknowns.append("Individual identity and authorization status cannot be determined from aerial frame alone.")
        if vehicles:
            unknowns.append("License plate, VIN, and exact make/model are not verified (no LPR/fine-grained vehicle classifier active).")
        if telemetry is None:
            unknowns.append("Drone GPS, altitude, and battery state at this timestamp are missing (no telemetry within tolerance).")
        if not frame.get("ai_caption"):
            unknowns.append("Natural-language VLM scene caption was not generated for this frame.")
        if not unknowns:
            unknowns.append("No anomalies observed; ground-level intent cannot be inferred without physical inspection.")

        return {
            "session_id": session_id,
            "frame_id": frame["id"],
            "telemetry_id": telemetry["id"] if telemetry else None,
            "timestamp": ts,
            "event_category": event_category,
            "severity": severity,
            "zone_name": zone_name,
            "summary": summary,
            "context_details": "\n".join(context_lines),
            "unknowns": " ".join(unknowns),
            "is_simulated": bool(frame.get("is_simulated", True)),
        }
