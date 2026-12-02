"""Page 7: Analytics & Reports connected strictly to SQLite records."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.database.repository import AeroGuardRepository
from src.reporting.analytics import compute_analytics_bundle
from src.reporting.exporter import dataframe_to_csv_bytes, generate_pdf_security_report
from src.utilities.config import AppConfig
from src.utilities.ui import render_empty_state


def _style_fig(fig):
    fig.update_layout(
        paper_bgcolor="rgba(15,22,36,0.85)",
        plot_bgcolor="rgba(15,22,36,0.0)",
        font_color="#CBD5E1",
        margin=dict(l=16, r=16, t=34, b=16),
        height=310,
    )
    return fig


def render_analytics_reports_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render real data analytics charts and CSV/PDF report exports."""
    bundle = compute_analytics_bundle(repo)
    det_df: pd.DataFrame = bundle["detections_df"]
    alerts_df: pd.DataFrame = bundle["alerts_df"]
    frames_df: pd.DataFrame = bundle["frames_df"]
    events_df: pd.DataFrame = bundle["events_df"]
    perf = bundle["perf_stats"]
    daily_df: pd.DataFrame = bundle["daily_summary"]

    if frames_df.empty:
        render_empty_state(
            "No Analytics Data Available Yet",
            "Run a drone simulation or process video footage first—charts and reports reflect only stored SQLite records.",
            icon="bar-chart-3",
        )
        return

    # Export Toolbar
    st.markdown("#### Export Security Intelligence Reports")
    e1, e2, e3, e4 = st.columns(4)
    with e1:
        st.download_button(
            "Download Alerts CSV",
            data=dataframe_to_csv_bytes(alerts_df) if not alerts_df.empty else b"alert_uid,timestamp,severity,zone_name,status,title\n",
            file_name="aeroguard_alerts.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e2:
        st.download_button(
            "Download Detections CSV",
            data=dataframe_to_csv_bytes(det_df) if not det_df.empty else b"timestamp,category,label,color_hint,zone_name\n",
            file_name="aeroguard_detections.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e3:
        st.download_button(
            "Download Frame Index CSV",
            data=dataframe_to_csv_bytes(frames_df),
            file_name="aeroguard_frames.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e4:
        pdf_bytes = generate_pdf_security_report(repo)
        st.download_button(
            "Download PDF Security Report",
            data=pdf_bytes,
            file_name="AeroGuard_Security_Report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

    st.markdown("---")

    # Processing Performance KPIs
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Measured Frames", perf["measured_frames"])
    p2.metric("Mean Frame Latency", f"{perf['mean_ms']} ms" if perf["mean_ms"] is not None else "N/A")
    p3.metric("Min Frame Latency", f"{perf['min_ms']} ms" if perf["min_ms"] is not None else "N/A")
    p4.metric("Max Frame Latency", f"{perf['max_ms']} ms" if perf["max_ms"] is not None else "N/A")

    # Charts Row 1
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        if not det_df.empty:
            cat_counts = det_df.groupby("category", as_index=False).size().rename(columns={"size": "count"})
            fig1 = px.pie(
                cat_counts,
                names="category",
                values="count",
                title="Object Category Distribution",
                hole=0.52,
                color="category",
                color_discrete_map={"person": "#EF4444", "vehicle": "#3B82F6", "other": "#06B6D4"},
            )
            st.plotly_chart(_style_fig(fig1), use_container_width=True)
        else:
            st.info("No object detections recorded yet.")

    with c2:
        if not alerts_df.empty:
            sev_counts = alerts_df.groupby("severity", as_index=False).size().rename(columns={"size": "count"})
            fig2 = px.bar(
                sev_counts,
                x="severity",
                y="count",
                title="Alert Severity Distribution",
                color="severity",
                color_discrete_map={"critical": "#EF4444", "warning": "#F59E0B", "info": "#06B6D4"},
            )
            st.plotly_chart(_style_fig(fig2), use_container_width=True)
        else:
            st.info("No security alerts recorded yet.")

    # Charts Row 2
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        if not events_df.empty:
            zone_counts = events_df.groupby(["zone_name", "severity"], as_index=False).size().rename(columns={"size": "count"})
            fig3 = px.bar(
                zone_counts,
                x="zone_name",
                y="count",
                color="severity",
                title="Event Frequency by Property Zone",
                color_discrete_map={"critical": "#EF4444", "warning": "#F59E0B", "info": "#3B82F6"},
            )
            st.plotly_chart(_style_fig(fig3), use_container_width=True)
    with c4:
        valid_perf = frames_df[frames_df["processing_ms"] > 0]
        if not valid_perf.empty:
            fig4 = px.line(
                valid_perf,
                x="frame_uid",
                y="processing_ms",
                title="Measured Per-Frame Processing Latency (ms)",
                markers=True,
            )
            fig4.update_traces(line_color="#06B6D4")
            st.plotly_chart(_style_fig(fig4), use_container_width=True)

    st.markdown("#### Daily Activity Summary")
    if not daily_df.empty:
        st.dataframe(daily_df, use_container_width=True, hide_index=True)
