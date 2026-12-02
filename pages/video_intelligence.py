"""Page 2: Video Intelligence frame extraction, indexing, and evidence modal."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.alerts.pipeline import MonitoringPipeline
from src.database.repository import AeroGuardRepository
from src.telemetry.simulator import load_telemetry_csv
from src.utilities.config import PROPERTY_ZONES, AppConfig
from src.utilities.ui import render_empty_state, severity_pill
from src.video.sample_generator import generate_sample_video_and_csv


@st.dialog("Frame Evidence Inspector", width="large")
def _show_frame_modal(frame_id: int, repo: AeroGuardRepository) -> None:
    frame = repo.get_frame(frame_id)
    if not frame:
        st.error("Frame record not found.")
        return

    dets = repo.get_detections_for_frame(frame_id)
    tel = repo.get_telemetry_by_id(frame.get("telemetry_id"))
    all_events = [e for e in repo.list_events(session_id=frame["session_id"], limit=100) if e["frame_id"] == frame_id]

    st.markdown(f"### `{frame['frame_uid']}` · {frame['zone_name']}")
    st.caption(f"Timestamp: `{frame['timestamp']}` | Processing Time: `{frame['processing_ms']} ms` | Checksum: `{frame['checksum'][:12]}...`")

    img_col, meta_col = st.columns([1.25, 1.0], gap="medium")
    with img_col:
        show_ann = st.toggle("Show Detection Bounding Boxes", value=bool(frame.get("annotated_path")), key=f"modal_ann_{frame_id}")
        img_path = frame["annotated_path"] if (show_ann and frame.get("annotated_path")) else frame["image_path"]
        if img_path and Path(img_path).exists():
            st.image(img_path, use_container_width=True)
        else:
            st.warning("Image file missing from local disk.")

    with meta_col:
        st.markdown("**AI Scene Description**")
        if frame.get("ai_caption"):
            st.info(f"{frame['ai_caption']} *(Model: {frame.get('caption_model')})*")
        else:
            st.caption(f"Not generated (VLM status: `{frame.get('caption_model', 'disabled')}`).")

        st.markdown("**Associated Drone Telemetry**")
        if tel:
            st.json(
                {
                    "drone_id": tel["drone_id"],
                    "timestamp": tel["timestamp"],
                    "zone": tel["zone_name"],
                    "lat_lon": [tel["latitude"], tel["longitude"]],
                    "altitude_m": tel["altitude_m"],
                    "speed_mps": tel["speed_mps"],
                    "battery_pct": tel["battery_pct"],
                    "gps_status": tel["gps_status"],
                    "flight_status": tel["flight_status"],
                    "simulated": bool(tel["is_simulated"]),
                }
            )
        else:
            st.caption("No telemetry within ±30s of this frame.")

    st.markdown("**Detected Objects in Frame**")
    if dets:
        for d in dets:
            conf_str = f"{d['confidence']:.2f}" if d["confidence"] is not None else "N/A (Simulated Fixture)"
            st.markdown(
                f"- **{d.get('color_hint', 'unknown')} {d['label']}** (`{d['category']}`) | "
                f"Confidence: `{conf_str}` | BBox: `({d['bbox_x1']}, {d['bbox_y1']}, {d['bbox_x2']}, {d['bbox_y2']})` | "
                f"Model: `{d['detector_model']}`"
            )
    else:
        st.caption("No objects detected in this frame.")

    if all_events:
        st.markdown("**Related Security Events**")
        for ev in all_events:
            st.markdown(f"- {severity_pill(ev['severity'])} `{ev['event_uid']}`: {ev['summary']}", unsafe_allow_html=True)


def render_video_intelligence_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render the Video Intelligence upload, indexing, and frame gallery page."""
    with st.expander("Ingest & Index Video Footage", expanded=True):
        c1, c2, c3 = st.columns([1.4, 1.0, 1.0])
        with c1:
            vid_file = st.file_uploader("Upload Video (.mp4, .avi, .mov, .mkv)", type=["mp4", "avi", "mov", "mkv"], key="vi_upload")
        with c2:
            sampling_sec = st.number_input("Sampling Interval (s)", min_value=0.5, max_value=30.0, value=float(config.default_sampling_interval), step=0.5, key="vi_interval")
            zone_choice = st.selectbox("Default Property Zone", options=list(PROPERTY_ZONES.keys()), key="vi_zone")
        with c3:
            start_ts = st.text_input("Start Timestamp (UTC ISO)", value="2026-12-02T12:00:00Z", key="vi_start_ts")
            max_frames = st.number_input("Max Frames to Sample", min_value=1, max_value=500, value=60, key="vi_max_frames")

        b1, b2 = st.columns([1, 1])
        with b1:
            if st.button("Extract & Index Uploaded Video", key="vi_run_upload", type="primary", use_container_width=True):
                if vid_file is None:
                    st.error("Please select a video file to process.")
                else:
                    up_dir = config.sample_dir / "uploads"
                    up_dir.mkdir(parents=True, exist_ok=True)
                    dest = up_dir / vid_file.name
                    dest.write_bytes(vid_file.getbuffer())
                    pbar = st.progress(0.0, text="Extracting and indexing frames...")
                    try:
                        pipeline = MonitoringPipeline(repo, config)
                        res = pipeline.process_video_file(
                            video_path=dest,
                            session_name=f"Video Index · {vid_file.name}",
                            sampling_interval_sec=float(sampling_sec),
                            start_timestamp=start_ts.strip() or None,
                            default_zone=zone_choice,
                            max_frames=int(max_frames),
                            is_simulated=False,
                            progress_callback=lambda p, m: pbar.progress(min(1.0, p), text=m),
                        )
                        st.success(f"Indexed {res['frames_processed']} frame(s) and {res['detections_created']} detection(s).")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Processing failed: {exc}")

        with b2:
            if st.button("Generate & Index Built-in Sample Patrol Video", key="vi_run_sample", use_container_width=True):
                pbar = st.progress(0.0, text="Generating sample patrol MP4 + telemetry CSV...")
                vid_path, csv_path = generate_sample_video_and_csv(config.sample_dir, config.drone_id)
                val_res = load_telemetry_csv(csv_path, session_id=0, default_drone_id=config.drone_id, mark_simulated=True)
                pipeline = MonitoringPipeline(repo, config)
                res = pipeline.process_video_file(
                    video_path=vid_path,
                    session_name="Sample Patrol Video (MP4 + CSV)",
                    sampling_interval_sec=1.0,
                    start_timestamp="2026-12-02T00:01:00Z",
                    telemetry_records=val_res.records,
                    default_zone="Unknown",
                    is_simulated=True,
                    progress_callback=lambda p, m: pbar.progress(min(1.0, p), text=m),
                )
                st.success(f"Sample MP4 indexed: {res['frames_processed']} frames, {len(res['alerts_generated'])} alerts.")
                st.rerun()

    st.markdown("#### Searchable Frame-by-Frame Index")
    sessions = repo.list_sessions(limit=50)
    f1, f2, f3 = st.columns([1.6, 1.0, 1.0])
    with f1:
        search_txt = st.text_input("Search by Frame ID, Timestamp, Object, Color, or Zone", value=st.session_state.get("global_search_query", ""), key="vi_search")
    with f2:
        sess_opts = [("All", None)] + [(f"#{s['id']} · {s['name']}", s["id"]) for s in sessions]
        selected_sess = st.selectbox("Session", options=sess_opts, format_func=lambda x: x[0], key="vi_sess_filter")[1]
    with f3:
        zone_filter = st.selectbox("Zone", options=["All"] + list(PROPERTY_ZONES.keys()), key="vi_zone_filter")

    frames = repo.list_frames(session_id=selected_sess, search_text=search_txt or None, zone_name=zone_filter, limit=60)
    if not frames:
        render_empty_state(
            "No Indexed Frames Match",
            "Upload a video, load the built-in sample patrol video, or run a simulation in Live Monitoring.",
            icon="video",
        )
        return

    st.caption(f"Showing {len(frames)} indexed frame(s). Click **Inspect Evidence** on any frame for details.")
    cols = st.columns(3, gap="medium")
    for idx, f in enumerate(frames):
        with cols[idx % 3]:
            with st.container(border=True):
                img_path = f["annotated_path"] or f["image_path"]
                if img_path and Path(img_path).exists():
                    st.image(img_path, use_container_width=True)
                st.markdown(f"**`{f['frame_uid']}`** · {f['zone_name']}")
                st.caption(f"`{f['timestamp']}` · Detections: **{f['detection_count']}** ({f['detected_labels'] or 'none'})")
                if st.button("Inspect Evidence", key=f"vi_inspect_{f['id']}", use_container_width=True):
                    _show_frame_modal(f["id"], repo)
