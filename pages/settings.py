"""Page 8: System Settings, Restricted Zones, AI Models, and Data Management."""

from __future__ import annotations

import streamlit as st

from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig
from src.video.sample_generator import generate_sample_video_and_csv


def render_settings_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render System Settings page."""
    tab_zones, tab_models, tab_data, tab_about = st.tabs(
        ["Restricted Zones & Monitoring", "AI & Vision Configuration", "Data Management", "Application Info"]
    )

    with tab_zones:
        st.markdown("#### Property Zones & Access Policies")
        st.caption("Configure which property zones are strictly restricted to vehicles and whether restricted night hours apply.")
        zones = repo.list_zones()
        for z in zones:
            with st.container(border=True):
                zc1, zc2, zc3, zc4 = st.columns([2.2, 1.0, 1.1, 0.9])
                with zc1:
                    st.markdown(f"**{z['zone_name']}**")
                    st.caption(f"{z['description']} (`{z['latitude']}, {z['longitude']}`)")
                with zc2:
                    is_rest = st.checkbox("Restricted Zone", value=bool(z["is_restricted"]), key=f"set_zrest_{z['id']}")
                with zc3:
                    enf_hrs = st.checkbox("Enforce Restricted Hours", value=bool(z["enforce_restricted_hours"]), key=f"set_zhrs_{z['id']}")
                with zc4:
                    if st.button("Save Zone", key=f"set_zsave_{z['id']}", use_container_width=True):
                        repo.update_zone(z["zone_name"], is_rest, enf_hrs)
                        repo.log_activity("zone_updated", f"Updated zone '{z['zone_name']}' (restricted={is_rest})", "Analyst", z["zone_name"])
                        st.toast(f"Saved settings for {z['zone_name']}.")
                        st.rerun()

        st.markdown("#### Runtime Monitoring Defaults")
        c1, c2 = st.columns(2)
        with c1:
            new_interval = st.number_input("Frame Sampling Interval (seconds)", 0.5, 30.0, float(config.default_sampling_interval), 0.5, key="set_interval")
        with c2:
            new_drone_id = st.text_input("Simulated Drone Identifier", value=config.drone_id, key="set_drone_id")
        if st.button("Apply Session Monitoring Defaults", key="set_apply_mon"):
            config.default_sampling_interval = float(new_interval)
            config.drone_id = new_drone_id.strip() or "AG-DRONE-01"
            st.toast("Updated runtime monitoring parameters for this session.")

    with tab_models:
        st.markdown("#### Computer Vision & Language Model Responsibilities")
        st.info(
            "AeroGuard separates Object Detection (Ultralytics YOLO / labeled synthetic fixtures), "
            "Image Captioning (optional Hugging Face BLIP), and Q&A Grounding (LangChain + SQLite) as distinct responsibilities."
        )
        m1, m2 = st.columns(2)
        with m1:
            backend = st.selectbox(
                "Object Detector Backend",
                ["auto", "yolo", "simulated"],
                index=["auto", "yolo", "simulated"].index(config.detector_backend if config.detector_backend in ("auto", "yolo", "simulated") else "auto"),
                key="set_det_backend",
            )
            conf_thr = st.slider("YOLO Confidence Threshold", 0.1, 0.9, float(config.yolo_confidence), 0.05, key="set_yolo_conf")
        with m2:
            vlm_enable = st.checkbox("Enable Optional Hugging Face BLIP Image Captioning (CPU)", value=config.enable_vlm_captioning, key="set_vlm_en")
            st.text_input("BLIP Caption Model", value=config.vlm_model, disabled=True, key="set_vlm_name")

        if st.button("Apply AI Model Settings", key="set_apply_ai", type="primary"):
            config.detector_backend = backend
            config.yolo_confidence = float(conf_thr)
            config.enable_vlm_captioning = bool(vlm_enable)
            st.toast("AI model settings updated for active session.")

        st.markdown("**Configured Assistant LLM Status**")
        st.write(f"- Active Provider: `{config.active_llm_provider}`")
        st.write(f"- `OPENAI_API_KEY` set: `{'Yes' if config.has_openai_key else 'No (using SQLite-grounded fallback)'}`")
        st.write(f"- `GOOGLE_API_KEY` set: `{'Yes' if config.has_google_key else 'No (using SQLite-grounded fallback)'}`")

    with tab_data:
        st.markdown("#### Sample Data & Database Maintenance")
        kpis = repo.get_kpis()
        st.write(f"SQLite Path: `{config.db_path}`")
        st.write(f"Stored Records: **{kpis['total_frames']}** frames · **{kpis['total_detections']}** detections · **{kpis['total_alerts']}** alerts")

        if st.button("Generate / Refresh Sample Patrol Video & Telemetry CSV", key="set_gen_sample"):
            vid_p, csv_p = generate_sample_video_and_csv(config.sample_dir, config.drone_id)
            st.success(f"Created sample assets: `{vid_p.name}` and `{csv_p.name}` in `data/sample/`.")

        st.markdown("---")
        confirm_clear = st.checkbox("I confirm deleting all monitoring sessions, frames, detections, alerts, and investigations (rules and zones are preserved).", key="set_confirm_clear")
        if st.button("Clear All Monitoring Data", key="set_clear_btn", disabled=not confirm_clear):
            repo.clear_all_monitoring_data()
            st.session_state["ai_chat_history"] = []
            st.toast("Cleared all monitoring data from SQLite.")
            st.rerun()

    with tab_about:
        st.markdown("#### AeroGuard Intelligence")
        st.write("**Tagline:** See Beyond Surveillance.")
        st.write("**Assessment Scope:** Docked Drone Security Analyst Agent with simulated telemetry, OpenCV video processing, YOLO object detection, contextual security rules, SQLite frame-level indexing, LangChain evidence assistant, and automated verification.")
        st.caption("Notice: All drone telemetry and synthetic assessment scenarios are explicitly marked as simulated. No physical drone connectivity is claimed.")
