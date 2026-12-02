"""AeroGuard Intelligence — Main Streamlit Application Entry Point."""

from __future__ import annotations

import streamlit as st

from pages.ai_assistant import render_ai_assistant_page
from pages.analytics_reports import render_analytics_reports_page
from pages.detection_explorer import render_detection_explorer_page
from pages.incident_investigation import render_incident_investigation_page
from pages.landing import render_landing_page
from pages.live_monitoring import render_live_monitoring_page
from pages.overview import render_overview_page
from pages.security_alerts import render_security_alerts_page
from pages.settings import render_settings_page
from pages.video_intelligence import render_video_intelligence_page
from src.database import AeroGuardRepository, DatabaseManager
from src.utilities.config import AppConfig, get_config
from src.utilities.ui import inject_theme_css, render_sidebar, render_top_navbar


st.set_page_config(
    page_title="AeroGuard Intelligence | See Beyond Surveillance",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def _get_runtime() -> tuple[AppConfig, AeroGuardRepository]:
    cfg = get_config()
    db = DatabaseManager(cfg.db_path)
    repo = AeroGuardRepository(db)
    return cfg, repo


def main() -> None:
    inject_theme_css()
    config, repo = _get_runtime()

    if "view" not in st.session_state:
        st.session_state["view"] = "landing"
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "overview"

    if st.session_state["view"] == "landing":
        # Hide sidebar cleanly on the landing page for full-bleed product presentation
        st.markdown(
            "<style>section[data-testid='stSidebar']{display:none;} button[kind='header']{display:none;}</style>",
            unsafe_allow_html=True,
        )
        render_landing_page()
        return

    active_page = render_sidebar(repo, config)
    render_top_navbar(active_page, repo, config)

    page_dispatch = {
        "overview": render_overview_page,
        "live_monitoring": render_live_monitoring_page,
        "video_intelligence": render_video_intelligence_page,
        "detection_explorer": render_detection_explorer_page,
        "security_alerts": render_security_alerts_page,
        "incident_investigation": render_incident_investigation_page,
        "ai_assistant": render_ai_assistant_page,
        "analytics_reports": render_analytics_reports_page,
        "settings": render_settings_page,
    }
    renderer = page_dispatch.get(active_page, render_overview_page)
    renderer(repo, config)


if __name__ == "__main__":
    main()
