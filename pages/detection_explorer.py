"""Page 3: Detection Explorer for filtering and inspecting detected objects."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.database.repository import AeroGuardRepository
from src.utilities.config import PROPERTY_ZONES, AppConfig
from src.utilities.ui import render_empty_state


def render_detection_explorer_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render Detection Explorer with multi-axis filters and category history."""
    st.info(
        "Transparency Notice: Historical matches below group detections by object category, color hint, and zone. "
        "AeroGuard does not claim two vehicles or people are physically identical unless a dedicated re-identification or LPR model establishes it."
    )

    sessions = repo.list_sessions(limit=50)
    default_ts = st.session_state.pop("explorer_search", "") or ""

    f1, f2, f3, f4, f5 = st.columns([1.0, 1.0, 1.0, 1.2, 1.2])
    with f1:
        cat_filter = st.selectbox("Object Type", ["All", "person", "vehicle", "truck", "car", "other"], key="de_cat")
    with f2:
        color_filter = st.selectbox("Color Hint", ["All", "blue", "red", "white", "black", "silver", "green", "unknown"], key="de_color")
    with f3:
        zone_filter = st.selectbox("Zone", ["All"] + list(PROPERTY_ZONES.keys()), key="de_zone")
    with f4:
        sess_opts = [("All Sessions", None)] + [(f"#{s['id']} · {s['name'][:22]}", s["id"]) for s in sessions]
        sess_filter = st.selectbox("Monitoring Session", sess_opts, format_func=lambda x: x[0], key="de_sess")[1]
    with f5:
        ts_query = st.text_input("Timestamp Filter", value=default_ts, placeholder="e.g. 12:00 or 00:01", key="de_ts")

    min_conf = st.slider(
        "Minimum Model Confidence (excludes simulated fixtures without model confidence when > 0)",
        min_value=0.0,
        max_value=0.95,
        value=0.0,
        step=0.05,
        key="de_conf",
    )

    rows = repo.query_detections(
        category=cat_filter,
        color_hint=color_filter,
        zone_name=zone_filter,
        session_id=sess_filter,
        min_confidence=min_conf if min_conf > 0 else None,
        timestamp_query=ts_query or None,
        limit=300,
    )

    if not rows:
        render_empty_state(
            "No Matching Object Detections",
            "Adjust your filters above or run a monitoring simulation / video indexing job to populate detections.",
            icon="search",
        )
        return

    df = pd.DataFrame(rows)
    display_cols = ["detection_uid", "timestamp", "frame_uid", "category", "label", "color_hint", "zone_name", "confidence", "detector_model", "is_simulated"]
    st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("#### Detection Evidence & Related Frame Preview")
    selected_idx = st.selectbox(
        "Select Detection Record to Inspect",
        options=list(range(len(rows))),
        format_func=lambda i: f"{rows[i]['detection_uid']} | {rows[i]['color_hint']} {rows[i]['label']} @ {rows[i]['timestamp']} ({rows[i]['zone_name']})",
        key="de_select_row",
    )
    sel = rows[selected_idx]
    c_img, c_hist = st.columns([1.2, 1.0], gap="medium")

    with c_img:
        img_path = sel["annotated_path"] or sel["image_path"]
        if img_path and Path(img_path).exists():
            st.image(img_path, caption=f"Frame {sel['frame_uid']} @ {sel['timestamp']}", use_container_width=True)
        conf_txt = f"{sel['confidence']:.3f}" if sel["confidence"] is not None else "N/A (Simulated Fixture)"
        st.markdown(
            f"**Object:** `{sel['color_hint']} {sel['label']}` (`{sel['category']}`) · **Confidence:** `{conf_txt}` · **Model:** `{sel['detector_model']}`"
        )

    with c_hist:
        st.markdown(f"**Previous Appearances of Category `{sel['category']}`**")
        related = repo.query_detections(category=sel["category"], zone_name=sel["zone_name"], limit=15)
        st.caption(f"Found {len(related)} observation(s) of `{sel['category']}` in `{sel['zone_name']}` (category match only).")
        for rel in related[:8]:
            marker = " (Selected)" if rel["id"] == sel["id"] else ""
            st.markdown(f"- `{rel['timestamp']}` · Frame `{rel['frame_uid']}` · {rel['color_hint']} {rel['label']}{marker}")
