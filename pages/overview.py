"""Overview operational dashboard page."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import plotly.express as px
import streamlit as st

from src.alerts.pipeline import MonitoringPipeline
from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig
from src.utilities.ui import (
    lucide_icon,
    navigate_to,
    render_empty_state,
    render_kpi_grid,
    severity_pill,
)


def render_overview_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render the operational Overview dashboard connected strictly to SQLite."""
    kpis = repo.get_kpis()
    now_str = datetime.now(timezone.utc).strftime("%A, %d %b %Y · %H:%M UTC")
    sessions = repo.list_sessions(limit=5)
    latest_tel = repo.get_latest_telemetry()
    events = repo.list_events(limit=8)
    activity = repo.list_activity_logs(limit=8)

    # Welcome Section
    st.markdown(
        f"""
        <div class="ag-card" style="margin-bottom:1.15rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;">
            <div>
                <h2 style="margin:0;font-size:1.45rem;font-weight:700;color:#F8FAFC;">Good evening. Here's your security overview.</h2>
                <div style="margin-top:0.35rem;font-size:0.86rem;color:#94A3B8;">
                    Monitoring Date: <b>{now_str}</b> &nbsp;·&nbsp; Drone Unit: <code>{config.drone_id}</code>
                </div>
            </div>
            <div style="display:flex;gap:0.5rem;flex-wrap:wrap;">
                <span class="ag-pill ag-pill-blue">{'SIMULATED DEMO MODE' if config.demo_mode else 'LOCAL MODE'}</span>
                <span class="ag-pill {'ag-pill-green' if kpis['total_frames'] > 0 else 'ag-pill-slate'}">
                    {'DATA INDEXED' if kpis['total_frames'] > 0 else 'AWAITING STREAM'}
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Real KPI Statistics (No fabricated uptime or hardcoded numbers)
    latency_txt = f"{kpis['avg_processing_ms']} ms" if kpis["avg_processing_ms"] is not None else "Not measured"
    render_kpi_grid(
        [
            {
                "label": "Total Frames Processed",
                "value": f"{kpis['total_frames']:,}",
                "sub": f"Across {kpis['sessions_total']} monitoring session(s)",
                "icon": "video",
                "color": "#3B82F6",
            },
            {
                "label": "Objects Detected",
                "value": f"{kpis['total_detections']:,}",
                "sub": f"Mean frame latency: {latency_txt}",
                "icon": "search",
                "color": "#06B6D4",
            },
            {
                "label": "Active Security Alerts",
                "value": f"{kpis['open_alerts']:,}",
                "sub": f"{kpis['total_alerts']} total ({kpis['severity_counts']['critical']} critical)",
                "icon": "bell",
                "color": "#EF4444",
            },
            {
                "label": "Under Investigation",
                "value": f"{kpis['investigations_open']:,}",
                "sub": "Evidence-linked incident cases",
                "icon": "file-search",
                "color": "#F59E0B",
            },
        ]
    )

    # Bento Grid Row 1: Monitoring Overview + Alert Overview + Quick Actions
    col_mon, col_alert, col_actions = st.columns([1.25, 1.0, 1.0], gap="medium")

    with col_mon:
        last_f = kpis["last_frame"]
        last_frame_txt = f"{last_f['frame_uid']} ({last_f['zone_name']} @ {last_f['timestamp']})" if last_f else "None processed yet"
        tel_status = (
            f"{latest_tel['drone_id']} · {latest_tel['battery_pct']}% · GPS {latest_tel['gps_status']} ({'Simulated' if latest_tel.get('is_simulated', 1) else 'CSV'})"
            if latest_tel
            else "No telemetry ingested yet"
        )
        vid_status = f"{sessions[0]['name']} ({sessions[0]['status']})" if sessions else "Idle — ready for simulation or upload"
        st.markdown(
            f"""
            <div class="ag-card" style="height:100%;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.75rem;">
                    <span style="font-weight:600;color:#F8FAFC;">Monitoring Overview</span>
                    {lucide_icon("radar", 17, "#3B82F6")}
                </div>
                <div style="font-size:0.84rem;color:#94A3B8;line-height:1.7;">
                    <div><b style="color:#E2E8F0;">Drone Sim Status:</b> {'Active' if kpis['active_sessions'] else 'Standby'} ({'Simulated' if config.demo_mode else 'Local'})</div>
                    <div><b style="color:#E2E8F0;">Telemetry Status:</b> {tel_status}</div>
                    <div><b style="color:#E2E8F0;">Video Pipeline:</b> {vid_status}</div>
                    <div><b style="color:#E2E8F0;">Last Frame:</b> <code>{last_frame_txt}</code></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_alert:
        sev = kpis["severity_counts"]
        st.markdown(
            f"""
            <div class="ag-card" style="height:100%;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.75rem;">
                    <span style="font-weight:600;color:#F8FAFC;">Alert Overview</span>
                    {lucide_icon("bell", 17, "#F59E0B")}
                </div>
                <div style="display:flex;flex-direction:column;gap:0.55rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:0.45rem 0.65rem;border-radius:10px;background:rgba(239,68,68,0.09);border:1px solid rgba(239,68,68,0.22);">
                        <span style="font-size:0.84rem;color:#FCA5A5;">Critical Alerts</span>
                        <b style="font-size:1.05rem;color:#F8FAFC;">{sev['critical']}</b>
                    </div>
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:0.45rem 0.65rem;border-radius:10px;background:rgba(245,158,11,0.09);border:1px solid rgba(245,158,11,0.22);">
                        <span style="font-size:0.84rem;color:#FCD34D;">Warning Alerts</span>
                        <b style="font-size:1.05rem;color:#F8FAFC;">{sev['warning']}</b>
                    </div>
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:0.45rem 0.65rem;border-radius:10px;background:rgba(6,182,212,0.09);border:1px solid rgba(6,182,212,0.22);">
                        <span style="font-size:0.84rem;color:#67E8F9;">Informational</span>
                        <b style="font-size:1.05rem;color:#F8FAFC;">{sev['info']}</b>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_actions:
        st.markdown(
            f"""
            <div class="ag-card" style="margin-bottom:0.5rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
                    <span style="font-weight:600;color:#F8FAFC;">Quick Actions</span>
                    {lucide_icon("sparkles", 17, "#06B6D4")}
                </div>
                <div style="font-size:0.8rem;color:#94A3B8;">Run a full simulated patrol or jump directly into an investigative workflow.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("▶ Start Monitoring Simulation", key="ov_quick_sim", type="primary", use_container_width=True):
            with st.spinner("Running simulated drone security patrol..."):
                pipeline = MonitoringPipeline(repo, config)
                res = pipeline.run_demo_scenario("full_assessment_patrol")
            st.toast(f"Simulation complete: {res['frames_processed']} frames, {len(res['alerts_generated'])} alerts generated.")
            st.rerun()
        qa1, qa2 = st.columns(2)
        with qa1:
            if st.button("Upload Video", key="ov_quick_vid", use_container_width=True):
                navigate_to("video_intelligence")
                st.rerun()
            if st.button("Explore Frames", key="ov_quick_frames", use_container_width=True):
                navigate_to("detection_explorer")
                st.rerun()
        with qa2:
            if st.button("Upload Telemetry", key="ov_quick_tel", use_container_width=True):
                navigate_to("live_monitoring")
                st.rerun()
            if st.button("Ask AI Assistant", key="ov_quick_ai", use_container_width=True):
                navigate_to("ai_assistant")
                st.rerun()

    st.write("")

    # Bento Grid Row 2: Detection Analytics + Security Activity Timeline + Recent Activity
    col_chart, col_timeline, col_recent = st.columns([1.1, 1.25, 1.0], gap="medium")

    with col_chart:
        st.markdown("#### Detection Analytics")
        cat_counts = kpis["category_counts"]
        if cat_counts:
            df_cat = pd.DataFrame([{"Category": k.title(), "Count": v} for k, v in cat_counts.items()])
            fig = px.bar(
                df_cat,
                x="Category",
                y="Count",
                color="Category",
                color_discrete_map={"Person": "#EF4444", "Vehicle": "#3B82F6", "Other": "#06B6D4"},
            )
            fig.update_layout(
                paper_bgcolor="rgba(15,22,36,0.85)",
                plot_bgcolor="rgba(15,22,36,0.0)",
                font_color="#CBD5E1",
                showlegend=False,
                height=280,
                margin=dict(l=12, r=12, t=16, b=12),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            render_empty_state(
                "No Detections Yet",
                "Run a monitoring simulation or process a video to populate real object detection analytics.",
                icon="bar-chart-3",
            )

    with col_timeline:
        st.markdown("#### Security Activity Timeline")
        if events:
            for ev in events[:6]:
                st.markdown(
                    f"""
                    <div class="ag-timeline-item">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
                            <span style="font-size:0.78rem;color:#94A3B8;"><code>{ev['timestamp']}</code> · <b>{ev['zone_name']}</b></span>
                            {severity_pill(ev['severity'])}
                        </div>
                        <div style="font-size:0.84rem;color:#E2E8F0;margin-top:0.2rem;">{ev['summary']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            render_empty_state(
                "No Timeline Events",
                "Events appear chronologically once frames and telemetry are processed.",
                icon="radar",
            )

    with col_recent:
        st.markdown("#### Recent Activity")
        if activity:
            for log in activity[:6]:
                st.markdown(
                    f"""
                    <div style="padding:0.55rem 0.7rem;border-radius:12px;background:rgba(15,22,36,0.75);border:1px solid rgba(148,163,184,0.12);margin-bottom:0.45rem;">
                        <div style="font-size:0.72rem;color:#64748B;">{log['timestamp']} · {log['actor']}</div>
                        <div style="font-size:0.82rem;color:#E2E8F0;">{log['message']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            render_empty_state(
                "No Activity Logged",
                "System actions, alerts, and investigation updates will appear here.",
                icon="check-circle-2",
            )
