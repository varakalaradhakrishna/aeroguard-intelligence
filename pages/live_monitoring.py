"""Page 1: Live Monitoring simulation and telemetry stream page."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import streamlit as st

from src.alerts.pipeline import MonitoringPipeline
from src.database.repository import AeroGuardRepository
from src.telemetry.simulator import load_telemetry_csv
from src.utilities.config import PROPERTY_ZONES, AppConfig
from src.utilities.ui import navigate_to, render_empty_state, severity_pill
from src.video.sample_generator import DEMO_SCENARIOS


def render_live_monitoring_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render Live Monitoring page supporting simulated patrol and custom video+CSV ingestion."""
    st.markdown(
        """
        <div class="ag-card" style="margin-bottom:1rem;border-color:rgba(6,182,212,0.35);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
            <div>
                <span class="ag-pill ag-pill-cyan">SIMULATED DEMO MODE · NO PHYSICAL DRONE HARDWARE</span>
                <div style="font-size:0.86rem;color:#94A3B8;margin-top:0.35rem;">
                    Simulated drone telemetry and synthetic property scenes are explicitly marked in SQLite and separated from uploaded video detections.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_sim, tab_upload = st.tabs(["Simulated Drone Patrol", "Upload Video & Telemetry Stream"])

    with tab_sim:
        c_ctrl, c_preview = st.columns([1.0, 1.5], gap="large")
        with c_ctrl:
            st.markdown("#### Simulation Controls")
            scenario_keys = list(DEMO_SCENARIOS.keys())
            selected_key = st.selectbox(
                "Select Assessment Scenario",
                options=scenario_keys,
                format_func=lambda k: DEMO_SCENARIOS[k]["name"],
                key="lm_scenario_select",
            )
            st.caption(DEMO_SCENARIOS[selected_key]["description"])

            step_delay = st.slider("Playback Step Delay (seconds)", 0.0, 1.0, 0.15, 0.05, key="lm_step_delay")
            session_label = st.text_input(
                "Session Label",
                value=f"Live Sim · {DEMO_SCENARIOS[selected_key]['name'][:34]}",
                key="lm_session_name",
            )

            btn_start, btn_stop = st.columns(2)
            start_clicked = btn_start.button("▶ Start Simulation", key="lm_start_sim", type="primary", use_container_width=True)
            stop_clicked = btn_stop.button("■ Stop Simulation", key="lm_stop_sim", use_container_width=True)

            if stop_clicked:
                st.session_state["sim_running"] = False
                st.session_state["sim_stop_requested"] = True
                st.toast("Simulation stop requested.")

        with c_preview:
            st.markdown("#### Live Feed & Telemetry Monitor")
            status_slot = st.empty()
            progress_slot = st.empty()
            frame_slot = st.empty()
            telemetry_slot = st.empty()

            if start_clicked:
                st.session_state["sim_running"] = True
                st.session_state["sim_stop_requested"] = False
                pipeline = MonitoringPipeline(repo, config)

                def _on_progress(pct: float, msg: str) -> None:
                    progress_slot.progress(min(1.0, max(0.0, pct)), text=msg)
                    if step_delay > 0:
                        time.sleep(step_delay)

                status_slot.info("Running simulated drone patrol & context rule engine...")
                result = pipeline.run_demo_scenario(
                    scenario_key=selected_key,
                    session_name=session_label.strip() or None,
                    progress_callback=_on_progress,
                )
                st.session_state["sim_running"] = False
                st.session_state["lm_last_session_id"] = result["session"]["id"]
                status_slot.success(
                    f"Completed session #{result['session']['id']}: {result['frames_processed']} frames, "
                    f"{result['detections_created']} detections, {len(result['alerts_generated'])} alert(s)."
                )
                st.toast("Simulated drone patrol finished and indexed to SQLite.")

            # Show latest session frame & telemetry
            target_sid = st.session_state.get("lm_last_session_id")
            if target_sid is None:
                sessions = repo.list_sessions(limit=1)
                target_sid = sessions[0]["id"] if sessions else None

            if target_sid is not None:
                frames = repo.list_frames(session_id=target_sid, limit=12)
                if frames:
                    latest_frame = frames[0]
                    img_to_show = latest_frame["annotated_path"] or latest_frame["image_path"]
                    if img_to_show and Path(img_to_show).exists():
                        frame_slot.image(
                            img_to_show,
                            caption=f"{latest_frame['frame_uid']} | {latest_frame['timestamp']} | Zone: {latest_frame['zone_name']}",
                            use_container_width=True,
                        )
                    tel = repo.get_telemetry_by_id(latest_frame.get("telemetry_id"))
                    if tel:
                        t_cols = telemetry_slot.columns(4)
                        t_cols[0].metric("Drone / Zone", tel["drone_id"], tel["zone_name"])
                        t_cols[1].metric("Altitude / Speed", f"{tel['altitude_m']} m", f"{tel['speed_mps']} m/s")
                        t_cols[2].metric("Battery", f"{tel['battery_pct']}%", tel["flight_status"])
                        t_cols[3].metric("GPS / Camera", tel["gps_status"], "SIMULATED" if tel.get("is_simulated", 1) else "CSV")
                else:
                    with frame_slot.container():
                        render_empty_state("No Frames in Session", "Click Start Simulation to generate and analyze frames.", "radar")
            else:
                with frame_slot.container():
                    render_empty_state("Ready for Aerial Monitoring", "Select an assessment scenario and click Start Simulation.", "radar")

    with tab_upload:
        st.markdown("#### Upload Custom Video & Telemetry CSV")
        u_col1, u_col2 = st.columns(2, gap="medium")
        with u_col1:
            uploaded_video = st.file_uploader("Upload Drone Video (.mp4, .avi, .mov, .mkv)", type=["mp4", "avi", "mov", "mkv"], key="lm_up_vid")
            up_zone = st.selectbox("Primary Property Zone", options=list(PROPERTY_ZONES.keys()), key="lm_up_zone")
            up_interval = st.number_input("Sampling Interval (seconds)", min_value=0.5, max_value=30.0, value=float(config.default_sampling_interval), step=0.5, key="lm_up_int")
        with u_col2:
            uploaded_csv = st.file_uploader("Upload Telemetry CSV (optional)", type=["csv"], key="lm_up_csv")
            up_start_ts = st.text_input("Video Start Timestamp (UTC ISO)", value="2026-12-02T12:00:00Z", key="lm_up_ts")
            gen_sim_tel = st.checkbox("Generate simulated telemetry if CSV is omitted", value=True, key="lm_up_gentel")

        if st.button("Process Uploaded Stream", key="lm_process_upload", type="primary"):
            if uploaded_video is None:
                st.error("Please upload a video file first.")
            else:
                save_dir = config.sample_dir / "uploads"
                save_dir.mkdir(parents=True, exist_ok=True)
                vid_path = save_dir / uploaded_video.name
                vid_path.write_bytes(uploaded_video.getbuffer())

                tel_records = None
                if uploaded_csv is not None:
                    val_res = load_telemetry_csv(uploaded_csv.getvalue(), session_id=0, default_drone_id=config.drone_id, mark_simulated=False)
                    if val_res.errors:
                        for err in val_res.errors:
                            st.error(err)
                        return
                    for w in val_res.warnings[:5]:
                        st.warning(w)
                    tel_records = val_res.records
                    st.info(f"Validated {val_res.valid_rows}/{val_res.total_rows} telemetry rows from CSV.")

                pbar = st.progress(0.0, text="Starting OpenCV extraction...")
                try:
                    pipeline = MonitoringPipeline(repo, config)
                    res = pipeline.process_video_file(
                        video_path=vid_path,
                        session_name=f"Upload · {uploaded_video.name}",
                        sampling_interval_sec=float(up_interval),
                        start_timestamp=up_start_ts.strip() or None,
                        telemetry_records=tel_records,
                        generate_fallback_telemetry=gen_sim_tel,
                        default_zone=up_zone,
                        is_simulated=False,
                        progress_callback=lambda p, m: pbar.progress(min(1.0, p), text=m),
                    )
                    st.session_state["lm_last_session_id"] = res["session"]["id"]
                    st.success(f"Processed {res['frames_processed']} frames, {res['detections_created']} detections, {len(res['alerts_generated'])} alerts.")
                except Exception as exc:
                    st.error(f"Video processing failed: {exc}")

    # Recent Session Observations & Detections
    st.markdown("---")
    st.markdown("#### Recent Observations & Triggered Events")
    recent_events = repo.list_events(limit=8)
    if recent_events:
        for ev in recent_events:
            c1, c2 = st.columns([4.5, 1.0])
            with c1:
                st.markdown(
                    f"**{ev['zone_name']}** · `{ev['timestamp']}` · Frame `{ev['frame_uid']}` — {ev['summary']}"
                )
            with c2:
                st.markdown(severity_pill(ev["severity"]), unsafe_allow_html=True)
    else:
        st.caption("No events recorded yet. Start a simulation or upload a video stream above.")
