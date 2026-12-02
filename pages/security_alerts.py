"""Page 4: Security Alerts and Configurable Rule Engine."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig
from src.utilities.ui import navigate_to, render_empty_state, severity_pill


@st.dialog("Security Alert Details", width="large")
def _show_alert_modal(alert_id: int, repo: AeroGuardRepository) -> None:
    alert = repo.get_alert(alert_id)
    if not alert:
        st.error("Alert not found.")
        return

    st.markdown(f"### `{alert['alert_uid']}` — {alert['title']}")
    st.markdown(severity_pill(alert["severity"]), unsafe_allow_html=True)
    st.write(f"**Timestamp:** `{alert['timestamp']}` | **Zone:** `{alert['zone_name']}` | **Status:** `{alert['status'].upper()}`")
    st.info(f"**Reason Triggered:** {alert['reason']}")
    st.markdown(f"**Detection & Telemetry Evidence:** {alert['detection_evidence']}")
    st.markdown(f"**Recommended Action:** {alert['recommended_action']}")

    img_path = alert.get("annotated_path") or alert.get("image_path")
    if img_path and Path(img_path).exists():
        st.image(img_path, caption=f"Supporting Frame: {alert['frame_uid']}", use_container_width=True)

    b1, b2 = st.columns(2)
    with b1:
        if alert["status"] == "open":
            if st.button("Acknowledge Alert", key=f"modal_ack_{alert_id}", type="primary", use_container_width=True):
                repo.acknowledge_alert(alert_id)
                st.toast(f"Alert {alert['alert_uid']} acknowledged.")
                st.rerun()
        else:
            st.success(f"Acknowledged by {alert.get('acknowledged_by') or 'Analyst'} at {alert.get('acknowledged_at')}")
    with b2:
        if st.button("Open Incident Investigation →", key=f"modal_inv_{alert_id}", use_container_width=True):
            navigate_to("incident_investigation", selected_alert_id=alert_id)
            st.rerun()


def render_security_alerts_page(repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render Security Alerts queue and Configurable Security Rules manager."""
    tab_alerts, tab_rules = st.tabs(["Active & Historical Alerts", "Configurable Security Rules"])

    with tab_alerts:
        kpis = repo.get_kpis()
        sev = kpis["severity_counts"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Critical", sev["critical"])
        c2.metric("Warning", sev["warning"])
        c3.metric("Informational", sev["info"])
        c4.metric("Open / Unacknowledged", kpis["open_alerts"])

        f1, f2, f3 = st.columns(3)
        with f1:
            sev_filter = st.selectbox("Filter Severity", ["All", "critical", "warning", "info"], key="sa_sev")
        with f2:
            status_filter = st.selectbox("Filter Status", ["All", "open", "acknowledged"], key="sa_status")
        with f3:
            cat_filter = st.selectbox(
                "Filter Category",
                ["All", "person_restricted_hours", "loitering_detected", "restricted_zone_vehicle", "repeated_observation", "abnormal_telemetry"],
                key="sa_cat",
            )

        alerts = repo.list_alerts(severity=sev_filter, status=status_filter, category=cat_filter, limit=200)
        if not alerts:
            render_empty_state(
                "No Security Alerts Match Filters",
                "Alerts are generated only when configured security rules trigger—never blindly on raw detections.",
                icon="bell",
            )
        else:
            for a in alerts:
                with st.container(border=True):
                    top_l, top_r = st.columns([4.2, 1.3])
                    with top_l:
                        st.markdown(
                            f"{severity_pill(a['severity'])} &nbsp; **`{a['alert_uid']}`** · **{a['title']}**",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"Timestamp: `{a['timestamp']}` · Frame: `{a['frame_uid']}` · Rule: `{a['rule_code']}` · Status: `{a['status'].upper()}`")
                        st.write(a["reason"])
                    with top_r:
                        if st.button("View Details", key=f"sa_det_{a['id']}", use_container_width=True):
                            _show_alert_modal(a["id"], repo)
                        if a["status"] == "open":
                            if st.button("Acknowledge", key=f"sa_ack_{a['id']}", type="primary", use_container_width=True):
                                repo.acknowledge_alert(a["id"])
                                st.toast(f"Acknowledged {a['alert_uid']}.")
                                st.rerun()
                        if st.button("Investigate", key=f"sa_inv_{a['id']}", use_container_width=True):
                            navigate_to("incident_investigation", selected_alert_id=a["id"])
                            st.rerun()

    with tab_rules:
        st.markdown("#### Configurable Security Rules")
        st.caption("Rules below are stored persistently in SQLite and evaluated on every newly processed frame.")
        rules = repo.list_rules()
        for r in rules:
            with st.container(border=True):
                rc1, rc2, rc3, rc4 = st.columns([2.2, 1.0, 1.0, 1.0])
                with rc1:
                    st.markdown(f"**{r['name']}** (`{r['rule_code']}`)")
                    st.caption(r["description"])
                with rc2:
                    enabled = st.checkbox("Enabled", value=bool(r["enabled"]), key=f"rule_en_{r['id']}")
                    severity = st.selectbox("Severity", ["critical", "warning", "info"], index=["critical", "warning", "info"].index(r["severity"]), key=f"rule_sev_{r['id']}")
                with rc3:
                    start_hr = st.number_input("Start Hour", 0, 23, int(r["start_hour"]), key=f"rule_sh_{r['id']}")
                    end_hr = st.number_input("End Hour", 0, 24, int(r["end_hour"]), key=f"rule_eh_{r['id']}")
                with rc4:
                    min_dur = st.number_input("Min Duration (s)", 0, 3600, int(r["min_duration_sec"]), key=f"rule_dur_{r['id']}")
                    min_rep = st.number_input("Min Repeat Count", 1, 100, int(r["min_repeat_count"]), key=f"rule_rep_{r['id']}")

                if st.button("Save Rule", key=f"rule_save_{r['id']}"):
                    repo.update_rule(
                        r["id"],
                        {
                            "enabled": 1 if enabled else 0,
                            "severity": severity,
                            "start_hour": int(start_hr),
                            "end_hour": int(end_hr),
                            "min_duration_sec": int(min_dur),
                            "min_repeat_count": int(min_rep),
                        },
                    )
                    repo.log_activity("rule_updated", f"Updated rule {r['rule_code']} (enabled={enabled}, sev={severity})", "Analyst", r["rule_code"])
                    st.toast(f"Saved rule {r['rule_code']}.")
                    st.rerun()
