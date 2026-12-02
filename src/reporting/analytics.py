"""Real SQLite analytics queries for charts, KPIs, and performance telemetry."""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from src.database.repository import AeroGuardRepository


def compute_analytics_bundle(repo: AeroGuardRepository) -> Dict[str, Any]:
    """Compute real analytics tables directly from SQLite records (no fabricated data)."""
    with repo.db.connection() as conn:
        detections_df = pd.read_sql_query(
            "SELECT timestamp, category, label, color_hint, zone_name, confidence, detector_model, is_simulated FROM detected_objects ORDER BY timestamp ASC",
            conn,
        )
        alerts_df = pd.read_sql_query(
            "SELECT alert_uid, timestamp, severity, event_category, zone_name, status, title FROM alerts ORDER BY timestamp ASC",
            conn,
        )
        frames_df = pd.read_sql_query(
            "SELECT frame_uid, timestamp, zone_name, processing_ms, is_simulated FROM frames ORDER BY timestamp ASC",
            conn,
        )
        events_df = pd.read_sql_query(
            "SELECT event_uid, timestamp, event_category, severity, zone_name FROM security_events ORDER BY timestamp ASC",
            conn,
        )

    perf_stats: Dict[str, Any] = {
        "measured_frames": 0,
        "mean_ms": None,
        "min_ms": None,
        "max_ms": None,
    }
    if not frames_df.empty:
        valid_ms = frames_df[frames_df["processing_ms"] > 0]["processing_ms"]
        if not valid_ms.empty:
            perf_stats = {
                "measured_frames": int(len(valid_ms)),
                "mean_ms": round(float(valid_ms.mean()), 2),
                "min_ms": round(float(valid_ms.min()), 2),
                "max_ms": round(float(valid_ms.max()), 2),
            }

    daily_summary = pd.DataFrame()
    if not frames_df.empty:
        frames_df["date"] = frames_df["timestamp"].astype(str).str.slice(0, 10)
        f_daily = frames_df.groupby("date", as_index=False).agg(frames_processed=("frame_uid", "count"))
        if not detections_df.empty:
            detections_df["date"] = detections_df["timestamp"].astype(str).str.slice(0, 10)
            d_daily = detections_df.groupby("date", as_index=False).agg(detections=("label", "count"))
            f_daily = f_daily.merge(d_daily, on="date", how="left")
        else:
            f_daily["detections"] = 0
        if not alerts_df.empty:
            alerts_df["date"] = alerts_df["timestamp"].astype(str).str.slice(0, 10)
            a_daily = alerts_df.groupby("date", as_index=False).agg(alerts=("alert_uid", "count"))
            f_daily = f_daily.merge(a_daily, on="date", how="left")
        else:
            f_daily["alerts"] = 0
        daily_summary = f_daily.fillna(0)
        daily_summary["detections"] = daily_summary["detections"].astype(int)
        daily_summary["alerts"] = daily_summary["alerts"].astype(int)

    return {
        "detections_df": detections_df,
        "alerts_df": alerts_df,
        "frames_df": frames_df,
        "events_df": events_df,
        "perf_stats": perf_stats,
        "daily_summary": daily_summary,
    }
