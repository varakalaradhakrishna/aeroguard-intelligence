"""Page 5: Evidence-Based Incident Investigation Workspace."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig
from src.utilities.ui import render_empty_state, severity_pill


def render_incident_investigation_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render the evidence-based Incident Investigation workspace."""
    alerts = repo.list_alerts(limit=100)
    if not alerts:
        render_empty_state(
            "No Incidents Available to Investigate",
            "Run a simulated patrol or process video footage to trigger rule-based alerts for investigation.",
            icon="file-search",
        )
        return

    preselected_id = st.session_state.get("selected_alert_id")
    alert_ids = [a["id"] for a in alerts]
    default_idx = alert_ids.index(preselected_id) if preselected_id in alert_ids else 0

    selected_id = st.selectbox(
        "Select Security Alert / Incident Case",
        options=alert_ids,
        index=default_idx,
        format_func=lambda aid: next(
            f"{a['alert_uid']} | [{a['severity'].upper()}] {a['zone_name']} @ {a['timestamp']} ({a['status'].upper()})"
            for a in alerts if a["id"] == aid
        ),
        key="inv_select_alert",
    )

    alert = repo.get_alert(selected_id)
    if not alert:
        st.error("Could not load selected alert.")
        return

    inv = repo.get_investigation(selected_id)
    frame = repo.get_frame(alert["frame_id"])
    detections = repo.get_detections_for_frame(alert["frame_id"])
    telemetry = repo.get_telemetry_by_id(alert.get("telemetry_id"))
    session_frames = repo.list_frames(session_id=alert["session_id"], limit=12)

    # Top Incident Summary Header
    st.markdown(
        f"""
        <div class="ag-card" style="margin-bottom:1rem;">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
                <div>
                    {severity_pill(alert['severity'])} &nbsp;
                    <span class="ag-pill ag-pill-slate">CASE {alert['alert_uid']}</span> &nbsp;
                    <span class="ag-pill ag-pill-blue">STATUS: {(inv['status'] if inv else alert['status']).upper()}</span>
                    <h3 style="margin:0.55rem 0 0.25rem 0;color:#F8FAFC;">{alert['title']}</h3>
                    <div style="font-size:0.86rem;color:#94A3B8;">Timestamp: <code>{alert['timestamp']}</code> · Trigger Frame: <code>{alert['frame_uid']}</code> · Zone: <b>{alert['zone_name']}</b></div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.25, 1.0], gap="large")

    with col_left:
        st.markdown("#### Supporting Frame Evidence")
        if frame:
            img_path = frame.get("annotated_path") or frame.get("image_path")
            if img_path and Path(img_path).exists():
                st.image(img_path, caption=f"Trigger Frame {frame['frame_uid']} @ {frame['timestamp']}", use_container_width=True)

        st.markdown("#### Detected Objects in Trigger Frame")
        if detections:
            for d in detections:
                conf_txt = f"{d['confidence']:.3f}" if d["confidence"] is not None else "N/A (Simulated Fixture)"
                st.markdown(
                    f"- **{d.get('color_hint', 'unknown')} {d['label']}** (`{d['category']}`) · Confidence: `{conf_txt}` · Model: `{d['detector_model']}`"
                )
        else:
            st.caption("No visual object detections in this frame (telemetry-triggered alert).")

        st.markdown("#### Adjacent Session Frames")
        if session_frames:
            fcols = st.columns(3)
            for idx, sf in enumerate(session_frames[:6]):
                with fcols[idx % 3]:
                    p = sf.get("annotated_path") or sf.get("image_path")
                    if p and Path(p).exists():
                        st.image(p, caption=f"{sf['frame_uid']}\n{sf['timestamp']}", use_container_width=True)

        st.markdown("#### Previous Related Observations (Category Match Only)")
        if detections:
            cat = detections[0]["category"]
            prior = repo.query_detections(category=cat, zone_name=alert["zone_name"], limit=10)
            if prior:
                for pr in prior[:6]:
                    st.markdown(f"- `{pr['timestamp']}` · Frame `{pr['frame_uid']}` · {pr['color_hint']} {pr['label']}")
                st.caption("Note: Matches same object category and zone; physical identity re-identification is not established.")
            else:
                st.caption("No prior observations of this category in this zone.")
        else:
            st.caption("Not applicable for non-visual telemetry alert.")

    with col_right:
        st.markdown("#### AI Evidence-Based Explanation")
        if inv:
            st.info(inv["ai_explanation"])
        else:
            st.info(alert["reason"])

        st.markdown("#### Missing Information & Unknowns")
        st.warning(inv["missing_information"] if inv else "Additional identity and ground-level verification data is unavailable.")

        st.markdown("#### Triggered Security Rule")
        if inv:
            rules_json = json.loads(inv["triggered_rules_json"])
            for r in rules_json:
                st.markdown(f"- **`{r['rule_code']}`** ({r['severity'].upper()}): {r['name']} — {r['description']}")
        else:
            st.markdown(f"- **`{alert['rule_code']}`**: {alert['rule_name']}")

        st.markdown("#### Telemetry Around Event")
        if telemetry:
            st.json(
                {
                    "drone_id": telemetry["drone_id"],
                    "timestamp": telemetry["timestamp"],
                    "zone": telemetry["zone_name"],
                    "latitude": telemetry["latitude"],
                    "longitude": telemetry["longitude"],
                    "altitude_m": telemetry["altitude_m"],
                    "speed_mps": telemetry["speed_mps"],
                    "battery_pct": telemetry["battery_pct"],
                    "gps_status": telemetry["gps_status"],
                    "flight_status": telemetry["flight_status"],
                    "is_simulated": bool(telemetry["is_simulated"]),
                }
            )
        else:
            st.caption("Telemetry unavailable within ±30s of the triggering frame timestamp.")

        st.markdown("#### Timeline of Related Events")
        timeline = json.loads(inv["timeline_json"]) if inv else []
        if timeline:
            for item in timeline[-8:]:
                st.markdown(
                    f"""
                    <div class="ag-timeline-item">
                        <div style="font-size:0.76rem;color:#94A3B8;"><code>{item['timestamp']}</code> · {item['frame_uid']} · {item['zone']}</div>
                        <div style="font-size:0.82rem;color:#E2E8F0;">{item['summary']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.markdown("#### Recommended Next Steps & Analyst Notes")
        st.success(inv["recommended_steps"] if inv else alert["recommended_action"])
        current_notes = inv.get("analyst_notes", "") if inv else ""
        current_status = inv.get("status", "open") if inv else "open"
        notes_val = st.text_area("Analyst Notes", value=current_notes, placeholder="Record verification findings or patrol response...", key=f"inv_notes_{selected_id}")
        status_opts = ["open", "in_progress", "resolved"]
        status_val = st.selectbox("Investigation Status", options=status_opts, index=status_opts.index(current_status) if current_status in status_opts else 0, key=f"inv_status_{selected_id}")

        if st.button("Save Investigation Record", key=f"inv_save_{selected_id}", type="primary", use_container_width=True):
            if inv:
                repo.update_investigation_notes(selected_id, notes_val, status_val)
            else:
                repo.upsert_investigation(
                    alert_id=selected_id,
                    incident_summary=alert["reason"],
                    timeline=[],
                    triggered_rules=[],
                    ai_explanation=alert["reason"],
                    missing_information="Manual investigation created.",
                    recommended_steps=alert["recommended_action"],
                    analyst_notes=notes_val,
                    status=status_val,
                )
            if status_val == "resolved" and alert["status"] == "open":
                repo.acknowledge_alert(selected_id, actor="Security Analyst")
            st.toast("Investigation notes and status saved to SQLite.")
            st.rerun()
