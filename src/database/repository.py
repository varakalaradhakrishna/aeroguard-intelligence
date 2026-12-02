"""Repository layer separating SQLite persistence from UI and domain services."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any, Dict, List, Optional, Tuple

from src.database.db import DatabaseManager, utc_now_iso


def _rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(row) for row in rows]


class AeroGuardRepository:
    """Data access layer for AeroGuard Intelligence."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Monitoring Sessions & Video Sources
    # ------------------------------------------------------------------
    def create_session(
        self,
        name: str,
        mode: str = "simulated",
        drone_id: str = "AG-DRONE-01",
        status: str = "active",
        started_at: Optional[str] = None,
        notes: str = "",
        session_uid: Optional[str] = None,
    ) -> Dict[str, Any]:
        uid = session_uid or f"SES-{uuid.uuid4().hex[:8].upper()}"
        ts = started_at or utc_now_iso()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO monitoring_sessions (session_uid, name, mode, status, drone_id, started_at, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, name, mode, status, drone_id, ts, notes),
            )
            row = conn.execute("SELECT * FROM monitoring_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.execute(
                "INSERT INTO activity_logs (timestamp, action_type, actor, message, related_uid) VALUES (?, ?, ?, ?, ?)",
                (utc_now_iso(), "session_created", "system", f"Started monitoring session '{name}' ({mode})", uid),
            )
        return dict(row)

    def update_session_status(self, session_id: int, status: str, ended_at: Optional[str] = None) -> None:
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE monitoring_sessions
                SET status = ?, ended_at = COALESCE(?, ended_at)
                WHERE id = ?
                """,
                (status, ended_at, session_id),
            )

    def list_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM monitoring_sessions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return _rows_to_dicts(rows)

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM monitoring_sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(row) if row else None

    def register_video_source(
        self,
        session_id: int,
        filename: str,
        filepath: str,
        source_type: str = "simulated",
        duration_sec: float = 0.0,
        fps: float = 0.0,
        width: int = 0,
        height: int = 0,
        total_frames: int = 0,
    ) -> Dict[str, Any]:
        uid = f"VID-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO video_sources (
                    source_uid, session_id, filename, filepath, source_type,
                    duration_sec, fps, width, height, total_frames, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, session_id, filename, filepath, source_type, duration_sec, fps, width, height, total_frames, now),
            )
            row = conn.execute("SELECT * FROM video_sources WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    # ------------------------------------------------------------------
    # Telemetry
    # ------------------------------------------------------------------
    def insert_telemetry_batch(self, records: List[Dict[str, Any]]) -> int:
        """Insert telemetry records, ignoring duplicates on (session_id, drone_id, timestamp)."""
        if not records:
            return 0
        now = utc_now_iso()
        inserted = 0
        with self.db.connection() as conn:
            for rec in records:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO telemetry (
                        session_id, timestamp, drone_id, latitude, longitude,
                        altitude_m, speed_mps, battery_pct, gps_status,
                        flight_status, camera_status, zone_name, is_simulated, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec["session_id"],
                        rec["timestamp"],
                        rec.get("drone_id", "AG-DRONE-01"),
                        float(rec["latitude"]),
                        float(rec["longitude"]),
                        float(rec["altitude_m"]),
                        float(rec["speed_mps"]),
                        float(rec["battery_pct"]),
                        rec.get("gps_status", "OK"),
                        rec.get("flight_status", "PATROL"),
                        rec.get("camera_status", "ACTIVE"),
                        rec.get("zone_name", "Unknown"),
                        1 if rec.get("is_simulated", True) else 0,
                        now,
                    ),
                )
                inserted += cur.rowcount
        return inserted

    def get_telemetry_for_session(self, session_id: int, limit: int = 1000) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM telemetry WHERE session_id = ? ORDER BY timestamp ASC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        return _rows_to_dicts(rows)

    def get_latest_telemetry(self, session_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            if session_id is not None:
                row = conn.execute(
                    "SELECT * FROM telemetry WHERE session_id = ? ORDER BY timestamp DESC, id DESC LIMIT 1",
                    (session_id,),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM telemetry ORDER BY timestamp DESC, id DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def get_telemetry_by_id(self, telemetry_id: Optional[int]) -> Optional[Dict[str, Any]]:
        if telemetry_id is None:
            return None
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM telemetry WHERE id = ?", (telemetry_id,)).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # Frames & Detections (with duplicate prevention)
    # ------------------------------------------------------------------
    def insert_frame(
        self,
        session_id: int,
        frame_index: int,
        timestamp: str,
        image_path: str,
        checksum: str,
        width: int = 0,
        height: int = 0,
        annotated_path: str = "",
        processing_ms: float = 0.0,
        ai_caption: str = "",
        caption_model: str = "not_loaded",
        zone_name: str = "Unknown",
        telemetry_id: Optional[int] = None,
        video_source_id: Optional[int] = None,
        is_simulated: bool = True,
        frame_uid: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        """Insert a frame safely. Returns (frame_dict, created_new_bool)."""
        uid = frame_uid or f"FRM-{session_id:03d}-{frame_index:05d}-{checksum[:6].upper()}"
        now = utc_now_iso()
        with self.db.connection() as conn:
            # Check duplicate by frame_uid or (session_id, video_source_id, frame_index) or checksum in same session+timestamp
            existing = conn.execute(
                """
                SELECT * FROM frames
                WHERE frame_uid = ?
                   OR (session_id = ? AND checksum = ? AND timestamp = ?)
                   OR (? IS NOT NULL AND session_id = ? AND video_source_id = ? AND frame_index = ?)
                LIMIT 1
                """,
                (uid, session_id, checksum, timestamp, video_source_id, session_id, video_source_id, frame_index),
            ).fetchone()
            if existing:
                return dict(existing), False

            cur = conn.execute(
                """
                INSERT INTO frames (
                    frame_uid, session_id, video_source_id, frame_index, timestamp,
                    image_path, annotated_path, width, height, checksum, processing_ms,
                    ai_caption, caption_model, zone_name, telemetry_id, is_simulated, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid, session_id, video_source_id, frame_index, timestamp,
                    image_path, annotated_path, width, height, checksum, float(processing_ms),
                    ai_caption, caption_model, zone_name, telemetry_id, 1 if is_simulated else 0, now,
                ),
            )
            conn.execute(
                "UPDATE monitoring_sessions SET frames_processed = frames_processed + 1 WHERE id = ?",
                (session_id,),
            )
            row = conn.execute("SELECT * FROM frames WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row), True

    def insert_frames_bulk(self, frames_data: List[Dict[str, Any]]) -> int:
        """High-throughput bulk insert for scalability benchmarks and batch indexing."""
        if not frames_data:
            return 0
        now = utc_now_iso()
        inserted = 0
        with self.db.connection() as conn:
            for f in frames_data:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO frames (
                        frame_uid, session_id, video_source_id, frame_index, timestamp,
                        image_path, annotated_path, width, height, checksum, processing_ms,
                        ai_caption, caption_model, zone_name, telemetry_id, is_simulated, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f["frame_uid"],
                        f["session_id"],
                        f.get("video_source_id"),
                        f["frame_index"],
                        f["timestamp"],
                        f["image_path"],
                        f.get("annotated_path", ""),
                        f.get("width", 640),
                        f.get("height", 360),
                        f["checksum"],
                        float(f.get("processing_ms", 0.0)),
                        f.get("ai_caption", ""),
                        f.get("caption_model", "not_loaded"),
                        f.get("zone_name", "Unknown"),
                        f.get("telemetry_id"),
                        1 if f.get("is_simulated", True) else 0,
                        now,
                    ),
                )
                inserted += cur.rowcount
            if inserted > 0:
                session_id = frames_data[0]["session_id"]
                conn.execute(
                    "UPDATE monitoring_sessions SET frames_processed = frames_processed + ? WHERE id = ?",
                    (inserted, session_id),
                )
        return inserted

    def insert_detections(self, frame_id: int, session_id: int, detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not detections:
            return []
        now = utc_now_iso()
        saved: List[Dict[str, Any]] = []
        with self.db.connection() as conn:
            for idx, det in enumerate(detections):
                uid = det.get("detection_uid") or f"DET-{frame_id:05d}-{idx:02d}-{uuid.uuid4().hex[:4].upper()}"
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO detected_objects (
                        detection_uid, frame_id, session_id, label, category, color_hint,
                        confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, zone_name,
                        detector_model, is_simulated, timestamp, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uid,
                        frame_id,
                        session_id,
                        det["label"],
                        det["category"],
                        det.get("color_hint", "unknown"),
                        det.get("confidence"),
                        int(det["bbox"][0]),
                        int(det["bbox"][1]),
                        int(det["bbox"][2]),
                        int(det["bbox"][3]),
                        det.get("zone_name", "Unknown"),
                        det.get("detector_model", "unknown"),
                        1 if det.get("is_simulated", False) else 0,
                        det["timestamp"],
                        now,
                    ),
                )
                if cur.rowcount:
                    row = conn.execute("SELECT * FROM detected_objects WHERE id = ?", (cur.lastrowid,)).fetchone()
                    saved.append(dict(row))
        return saved

    def list_frames(
        self,
        session_id: Optional[int] = None,
        search_text: Optional[str] = None,
        zone_name: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT f.*,
                   COUNT(d.id) AS detection_count,
                   GROUP_CONCAT(DISTINCT d.label) AS detected_labels
            FROM frames f
            LEFT JOIN detected_objects d ON d.frame_id = f.id
            WHERE 1=1
        """
        params: List[Any] = []
        if session_id is not None:
            query += " AND f.session_id = ?"
            params.append(session_id)
        if zone_name and zone_name != "All":
            query += " AND f.zone_name = ?"
            params.append(zone_name)
        if search_text:
            like = f"%{search_text.strip()}%"
            query += " AND (f.frame_uid LIKE ? OR f.timestamp LIKE ? OR f.ai_caption LIKE ? OR f.zone_name LIKE ? OR EXISTS (SELECT 1 FROM detected_objects d2 WHERE d2.frame_id = f.id AND (d2.label LIKE ? OR d2.category LIKE ? OR d2.color_hint LIKE ?)))"
            params.extend([like, like, like, like, like, like, like])
        query += " GROUP BY f.id ORDER BY f.timestamp DESC, f.id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return _rows_to_dicts(rows)

    def get_frame(self, frame_id: int) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM frames WHERE id = ?", (frame_id,)).fetchone()
        return dict(row) if row else None

    def get_frame_by_uid(self, frame_uid: str) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM frames WHERE frame_uid = ?", (frame_uid,)).fetchone()
        return dict(row) if row else None

    def get_detections_for_frame(self, frame_id: int) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM detected_objects WHERE frame_id = ? ORDER BY id ASC",
                (frame_id,),
            ).fetchall()
        return _rows_to_dicts(rows)

    def query_detections(
        self,
        category: Optional[str] = None,
        color_hint: Optional[str] = None,
        zone_name: Optional[str] = None,
        session_id: Optional[int] = None,
        min_confidence: Optional[float] = None,
        timestamp_query: Optional[str] = None,
        limit: int = 300,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT d.*, f.frame_uid, f.image_path, f.annotated_path, f.ai_caption
            FROM detected_objects d
            JOIN frames f ON f.id = d.frame_id
            WHERE 1=1
        """
        params: List[Any] = []
        if category and category != "All":
            query += " AND (d.category = ? OR d.label = ?)"
            params.extend([category, category])
        if color_hint and color_hint != "All":
            query += " AND d.color_hint = ?"
            params.append(color_hint)
        if zone_name and zone_name != "All":
            query += " AND d.zone_name = ?"
            params.append(zone_name)
        if session_id is not None:
            query += " AND d.session_id = ?"
            params.append(session_id)
        if min_confidence is not None and min_confidence > 0:
            query += " AND (d.confidence IS NOT NULL AND d.confidence >= ?)"
            params.append(min_confidence)
        if timestamp_query:
            query += " AND d.timestamp LIKE ?"
            params.append(f"%{timestamp_query.strip()}%")
        query += " ORDER BY d.timestamp DESC, d.id DESC LIMIT ?"
        params.append(limit)
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return _rows_to_dicts(rows)

    # ------------------------------------------------------------------
    # Security Rules & Restricted Zones
    # ------------------------------------------------------------------
    def list_rules(self, enabled_only: bool = False) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            sql = "SELECT * FROM security_rules"
            if enabled_only:
                sql += " WHERE enabled = 1"
            sql += " ORDER BY id ASC"
            rows = conn.execute(sql).fetchall()
        return _rows_to_dicts(rows)

    def update_rule(self, rule_id: int, updates: Dict[str, Any]) -> None:
        allowed = {"start_hour", "end_hour", "min_duration_sec", "min_repeat_count", "battery_threshold", "severity", "enabled", "zone_name"}
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [rule_id]
        with self.db.connection() as conn:
            conn.execute(f"UPDATE security_rules SET {set_clause} WHERE id = ?", params)

    def list_zones(self) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT * FROM restricted_zones ORDER BY zone_name ASC").fetchall()
        return _rows_to_dicts(rows)

    def update_zone(self, zone_name: str, is_restricted: bool, enforce_restricted_hours: bool) -> None:
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE restricted_zones
                SET is_restricted = ?, enforce_restricted_hours = ?, updated_at = ?
                WHERE zone_name = ?
                """,
                (1 if is_restricted else 0, 1 if enforce_restricted_hours else 0, utc_now_iso(), zone_name),
            )

    # ------------------------------------------------------------------
    # Events, Alerts, Investigations & Activity Logs
    # ------------------------------------------------------------------
    def insert_security_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        uid = event.get("event_uid") or f"EVT-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self.db.connection() as conn:
            existing = conn.execute("SELECT * FROM security_events WHERE event_uid = ?", (uid,)).fetchone()
            if existing:
                return dict(existing)
            cur = conn.execute(
                """
                INSERT INTO security_events (
                    event_uid, session_id, frame_id, telemetry_id, timestamp,
                    event_category, severity, zone_name, summary, context_details,
                    unknowns, is_simulated, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    event["session_id"],
                    event["frame_id"],
                    event.get("telemetry_id"),
                    event["timestamp"],
                    event["event_category"],
                    event.get("severity", "info"),
                    event.get("zone_name", "Unknown"),
                    event["summary"],
                    event["context_details"],
                    event["unknowns"],
                    1 if event.get("is_simulated", True) else 0,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM security_events WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def list_events(self, session_id: Optional[int] = None, limit: int = 200) -> List[Dict[str, Any]]:
        sql = """
            SELECT e.*, f.frame_uid
            FROM security_events e
            JOIN frames f ON f.id = e.frame_id
            WHERE 1=1
        """
        params: List[Any] = []
        if session_id is not None:
            sql += " AND e.session_id = ?"
            params.append(session_id)
        sql += " ORDER BY e.timestamp DESC, e.id DESC LIMIT ?"
        params.append(limit)
        with self.db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return _rows_to_dicts(rows)

    def insert_alert(self, alert: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        uid = alert.get("alert_uid") or f"ALT-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self.db.connection() as conn:
            existing = conn.execute("SELECT * FROM alerts WHERE alert_uid = ?", (uid,)).fetchone()
            if existing:
                return dict(existing), False
            cur = conn.execute(
                """
                INSERT INTO alerts (
                    alert_uid, session_id, event_id, frame_id, telemetry_id, rule_id,
                    timestamp, severity, event_category, zone_name, title, reason,
                    detection_evidence, recommended_action, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    alert["session_id"],
                    alert["event_id"],
                    alert["frame_id"],
                    alert.get("telemetry_id"),
                    alert["rule_id"],
                    alert["timestamp"],
                    alert["severity"],
                    alert["event_category"],
                    alert["zone_name"],
                    alert["title"],
                    alert["reason"],
                    alert["detection_evidence"],
                    alert["recommended_action"],
                    alert.get("status", "open"),
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.execute(
                "INSERT INTO activity_logs (timestamp, action_type, actor, message, related_uid) VALUES (?, ?, ?, ?, ?)",
                (now, "alert_generated", "rule_engine", f"[{alert['severity'].upper()}] {alert['title']}", uid),
            )
        return dict(row), True

    def list_alerts(
        self,
        severity: Optional[str] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        session_id: Optional[int] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT a.*, f.frame_uid, f.image_path, f.annotated_path, r.rule_code, r.name AS rule_name
            FROM alerts a
            JOIN frames f ON f.id = a.frame_id
            JOIN security_rules r ON r.id = a.rule_id
            WHERE 1=1
        """
        params: List[Any] = []
        if severity and severity != "All":
            sql += " AND a.severity = ?"
            params.append(severity.lower())
        if status and status != "All":
            sql += " AND a.status = ?"
            params.append(status.lower())
        if category and category != "All":
            sql += " AND a.event_category = ?"
            params.append(category)
        if session_id is not None:
            sql += " AND a.session_id = ?"
            params.append(session_id)
        sql += " ORDER BY a.timestamp DESC, a.id DESC LIMIT ?"
        params.append(limit)
        with self.db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return _rows_to_dicts(rows)

    def get_alert(self, alert_id: int) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT a.*, f.frame_uid, f.image_path, f.annotated_path, f.ai_caption,
                       r.rule_code, r.name AS rule_name, r.description AS rule_description
                FROM alerts a
                JOIN frames f ON f.id = a.frame_id
                JOIN security_rules r ON r.id = a.rule_id
                WHERE a.id = ?
                """,
                (alert_id,),
            ).fetchone()
        return dict(row) if row else None

    def acknowledge_alert(self, alert_id: int, actor: str = "Security Analyst") -> None:
        now = utc_now_iso()
        with self.db.connection() as conn:
            row = conn.execute("SELECT alert_uid, title FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            conn.execute(
                "UPDATE alerts SET status = 'acknowledged', acknowledged_by = ?, acknowledged_at = ? WHERE id = ?",
                (actor, now, alert_id),
            )
            if row:
                conn.execute(
                    "INSERT INTO activity_logs (timestamp, action_type, actor, message, related_uid) VALUES (?, ?, ?, ?, ?)",
                    (now, "alert_acknowledged", actor, f"Acknowledged alert {row['alert_uid']}: {row['title']}", row["alert_uid"]),
                )

    def upsert_investigation(
        self,
        alert_id: int,
        incident_summary: str,
        timeline: List[Dict[str, Any]],
        triggered_rules: List[Dict[str, Any]],
        ai_explanation: str,
        missing_information: str,
        recommended_steps: str,
        analyst_notes: str = "",
        status: str = "open",
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO investigations (
                    alert_id, incident_summary, timeline_json, triggered_rules_json,
                    ai_explanation, missing_information, recommended_steps, analyst_notes, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(alert_id) DO UPDATE SET
                    incident_summary = excluded.incident_summary,
                    timeline_json = excluded.timeline_json,
                    triggered_rules_json = excluded.triggered_rules_json,
                    ai_explanation = excluded.ai_explanation,
                    missing_information = excluded.missing_information,
                    recommended_steps = excluded.recommended_steps,
                    analyst_notes = CASE WHEN excluded.analyst_notes != '' THEN excluded.analyst_notes ELSE investigations.analyst_notes END,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    alert_id,
                    incident_summary,
                    json.dumps(timeline),
                    json.dumps(triggered_rules),
                    ai_explanation,
                    missing_information,
                    recommended_steps,
                    analyst_notes,
                    status,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM investigations WHERE alert_id = ?", (alert_id,)).fetchone()
        return dict(row)

    def update_investigation_notes(self, alert_id: int, analyst_notes: str, status: str) -> None:
        now = utc_now_iso()
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE investigations SET analyst_notes = ?, status = ?, updated_at = ? WHERE alert_id = ?",
                (analyst_notes, status, now, alert_id),
            )
            conn.execute(
                "INSERT INTO activity_logs (timestamp, action_type, actor, message, related_uid) VALUES (?, ?, ?, ?, ?)",
                (now, "investigation_updated", "Security Analyst", f"Updated investigation for alert #{alert_id} ({status})", f"INV-{alert_id}"),
            )

    def get_investigation(self, alert_id: int) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM investigations WHERE alert_id = ?", (alert_id,)).fetchone()
        return dict(row) if row else None

    def list_activity_logs(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return _rows_to_dicts(rows)

    def log_activity(self, action_type: str, message: str, actor: str = "system", related_uid: str = "") -> None:
        with self.db.connection() as conn:
            conn.execute(
                "INSERT INTO activity_logs (timestamp, action_type, actor, message, related_uid) VALUES (?, ?, ?, ?, ?)",
                (utc_now_iso(), action_type, actor, message, related_uid),
            )

    # ------------------------------------------------------------------
    # Dashboard KPIs & Maintenance
    # ------------------------------------------------------------------
    def get_kpis(self) -> Dict[str, Any]:
        with self.db.connection() as conn:
            total_frames = conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0]
            total_detections = conn.execute("SELECT COUNT(*) FROM detected_objects").fetchone()[0]
            open_alerts = conn.execute("SELECT COUNT(*) FROM alerts WHERE status = 'open'").fetchone()[0]
            total_alerts = conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            investigations_open = conn.execute(
                "SELECT COUNT(*) FROM investigations WHERE status IN ('open', 'in_progress')"
            ).fetchone()[0]
            sessions_total = conn.execute("SELECT COUNT(*) FROM monitoring_sessions").fetchone()[0]
            active_sessions = conn.execute(
                "SELECT COUNT(*) FROM monitoring_sessions WHERE status = 'active'"
            ).fetchone()[0]
            avg_proc = conn.execute(
                "SELECT AVG(processing_ms) FROM frames WHERE processing_ms > 0"
            ).fetchone()[0]

            severity_rows = conn.execute(
                "SELECT severity, COUNT(*) AS cnt FROM alerts GROUP BY severity"
            ).fetchall()
            severity_counts = {"critical": 0, "warning": 0, "info": 0}
            for r in severity_rows:
                sev = (r["severity"] or "").lower()
                if sev in severity_counts:
                    severity_counts[sev] = r["cnt"]

            category_rows = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM detected_objects GROUP BY category"
            ).fetchall()
            category_counts = {r["category"]: r["cnt"] for r in category_rows}

            last_frame = conn.execute(
                "SELECT frame_uid, timestamp, zone_name FROM frames ORDER BY timestamp DESC, id DESC LIMIT 1"
            ).fetchone()

        return {
            "total_frames": total_frames,
            "total_detections": total_detections,
            "open_alerts": open_alerts,
            "total_alerts": total_alerts,
            "investigations_open": investigations_open,
            "sessions_total": sessions_total,
            "active_sessions": active_sessions,
            "avg_processing_ms": round(float(avg_proc), 2) if avg_proc is not None else None,
            "severity_counts": severity_counts,
            "category_counts": category_counts,
            "last_frame": dict(last_frame) if last_frame else None,
        }

    def clear_all_monitoring_data(self) -> None:
        """Delete all monitoring session data while preserving security rules and zone settings."""
        with self.db.connection() as conn:
            conn.executescript(
                """
                DELETE FROM investigations;
                DELETE FROM alerts;
                DELETE FROM security_events;
                DELETE FROM detected_objects;
                DELETE FROM frames;
                DELETE FROM telemetry;
                DELETE FROM video_sources;
                DELETE FROM monitoring_sessions;
                DELETE FROM activity_logs;
                """
            )
