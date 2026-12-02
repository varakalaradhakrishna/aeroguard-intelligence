"""Shared UI components, Lucide-style SVG icons, topbar, sidebar, and theme injection."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from src.database.repository import AeroGuardRepository
from src.utilities.config import AppConfig

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"

NAV_PAGES: List[Tuple[str, str, str]] = [
    ("overview", "Overview", "layout-dashboard"),
    ("live_monitoring", "Live Monitoring", "radar"),
    ("video_intelligence", "Video Intelligence", "video"),
    ("detection_explorer", "Detection Explorer", "search"),
    ("security_alerts", "Security Alerts", "bell"),
    ("incident_investigation", "Incident Investigation", "file-search"),
    ("ai_assistant", "AI Security Assistant", "bot"),
    ("analytics_reports", "Analytics & Reports", "bar-chart-3"),
    ("settings", "System Settings", "settings"),
]

_LUCIDE_PATHS: Dict[str, str] = {
    "layout-dashboard": '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    "radar": '<path d="M19.07 4.93A10 10 0 0 0 6.99 3.34"/><path d="M4 6h.01"/><path d="M2.29 9.62A10 10 0 1 0 21.31 8.35"/><path d="M16.24 7.76A6 6 0 1 0 8.23 16.67"/><path d="M12 18h.01"/><path d="M17.99 11.66A6 6 0 0 1 15.77 16.67"/><circle cx="12" cy="12" r="2"/><path d="m13.41 10.59 5.66-5.66"/>',
    "video": '<path d="m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"/><rect x="2" y="6" width="14" height="12" rx="2"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "file-search": '<path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M4.268 21a2 2 0 0 0 1.727 1H18a2 2 0 0 0 2-2V7l-5-5H6a2 2 0 0 0-2 2v3"/><circle cx="7" cy="14" r="3"/><path d="m10 17-1.5-1.5"/>',
    "bot": '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>',
    "bar-chart-3": '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "settings": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "cpu": '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2"/><path d="M15 20v2"/><path d="M2 15h2"/><path d="M2 9h2"/><path d="M20 15h2"/><path d="M20 9h2"/><path d="M9 2v2"/><path d="M9 20v2"/>',
    "sparkles": '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>',
    "alert-triangle": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "check-circle-2": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
}


def lucide_icon(name: str, size: int = 18, color: str = "currentColor") -> str:
    """Return an inline Lucide-style SVG icon string."""
    body = _LUCIDE_PATHS.get(name, _LUCIDE_PATHS["shield"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" style="vertical-align:middle;flex-shrink:0;">{body}</svg>'
    )


def get_logo_svg(size: int = 34) -> str:
    """Read and size the AeroGuard SVG brand logo."""
    logo_path = ASSETS_DIR / "logo" / "aeroguard_logo.svg"
    if logo_path.exists():
        svg = logo_path.read_text(encoding="utf-8")
        return svg.replace('viewBox="0 0 120 120"', f'width="{size}" height="{size}" viewBox="0 0 120 120"')
    return lucide_icon("shield", size=size, color="#3B82F6")


def inject_theme_css() -> None:
    """Inject the AeroGuard custom CSS system into the Streamlit page."""
    css_path = ASSETS_DIR / "styles" / "theme.css"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def navigate_to(page_key: str, **extra_state: Any) -> None:
    """Navigate cleanly to a dashboard page and store optional contextual parameters."""
    st.session_state["view"] = "dashboard"
    st.session_state["active_page"] = page_key
    for k, v in extra_state.items():
        st.session_state[k] = v


def severity_pill(severity: str) -> str:
    """Return an HTML pill badge for alert/event severity."""
    sev = (severity or "info").lower()
    if sev == "critical":
        return '<span class="ag-pill ag-pill-red">CRITICAL</span>'
    if sev == "warning":
        return '<span class="ag-pill ag-pill-amber">WARNING</span>'
    return '<span class="ag-pill ag-pill-cyan">INFO</span>'


def render_kpi_grid(cards: List[Dict[str, str]]) -> None:
    """Render a responsive Bento KPI grid with animated fade-in counters."""
    items_html = []
    for c in cards:
        icon_html = lucide_icon(c.get("icon", "shield"), size=16, color=c.get("color", "#3B82F6"))
        items_html.append(
            f"""
            <div class="ag-kpi-card">
                <div class="ag-kpi-label"><span>{c['label']}</span>{icon_html}</div>
                <div class="ag-kpi-value">{c['value']}</div>
                <div class="ag-kpi-sub">{c.get('sub', '')}</div>
            </div>
            """
        )
    st.markdown(f'<div class="ag-kpi-grid">{"".join(items_html)}</div>', unsafe_allow_html=True)


def render_empty_state(title: str, message: str, icon: str = "radar") -> None:
    """Render a branded empty state block."""
    st.markdown(
        f"""
        <div class="ag-empty-state">
            <div style="margin-bottom:0.65rem;">{lucide_icon(icon, size=34, color="#3B82F6")}</div>
            <div style="font-size:1.05rem;font-weight:600;color:#F1F5F9;margin-bottom:0.35rem;">{title}</div>
            <div style="font-size:0.88rem;color:#94A3B8;max-width:520px;margin:0 auto;">{message}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(repo: AeroGuardRepository, config: AppConfig) -> str:
    """Render the collapsible AeroGuard sidebar navigation and return active page key."""
    active_page = st.session_state.get("active_page", "overview")
    kpis = repo.get_kpis()

    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:0.7rem;padding:0.35rem 0.25rem 0.9rem 0.25rem;border-bottom:1px solid rgba(148,163,184,0.14);margin-bottom:0.85rem;">
                {get_logo_svg(36)}
                <div>
                    <div style="font-weight:700;font-size:0.98rem;color:#F8FAFC;line-height:1.15;">AeroGuard</div>
                    <div style="font-size:0.72rem;color:#38BDF8;letter-spacing:0.04em;">INTELLIGENCE</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        nav_labels = {
            "overview": "Overview",
            "live_monitoring": "Live Monitoring",
            "video_intelligence": "Video Intelligence",
            "detection_explorer": "Detection Explorer",
            "security_alerts": f"Security Alerts ({kpis['open_alerts']})" if kpis["open_alerts"] else "Security Alerts",
            "incident_investigation": "Incident Investigation",
            "ai_assistant": "AI Security Assistant",
            "analytics_reports": "Analytics & Reports",
            "settings": "System Settings",
        }
        emoji_prefix = {
            "overview": "◈",
            "live_monitoring": "◉",
            "video_intelligence": "▣",
            "detection_explorer": "⌕",
            "security_alerts": "▲",
            "incident_investigation": "⊞",
            "ai_assistant": "✦",
            "analytics_reports": "▥",
            "settings": "⚙",
        }

        for key, _, _ in NAV_PAGES:
            btn_type = "primary" if active_page == key else "secondary"
            if st.button(f"{emoji_prefix[key]}  {nav_labels[key]}", key=f"nav_{key}", type=btn_type, use_container_width=True):
                navigate_to(key)
                st.rerun()

        st.markdown("---")
        sim_badge = "SIMULATED DEMO" if config.demo_mode else "UPLOAD / LOCAL"
        st.markdown(
            f"""
            <div style="padding:0.65rem 0.75rem;border-radius:12px;background:rgba(15,22,36,0.8);border:1px solid rgba(148,163,184,0.14);font-size:0.76rem;color:#94A3B8;">
                <div style="color:#E2E8F0;font-weight:600;margin-bottom:0.25rem;">System Telemetry Mode</div>
                <span class="ag-pill ag-pill-blue">{sim_badge}</span>
                <div style="margin-top:0.45rem;">Drone: <code>{config.drone_id}</code></div>
                <div>Frames Indexed: <b>{kpis['total_frames']}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        if st.button("← Product Landing Page", key="nav_back_landing", use_container_width=True):
            st.session_state["view"] = "landing"
            st.rerun()

    return st.session_state.get("active_page", "overview")


def render_top_navbar(page_key: str, repo: AeroGuardRepository, config: AppConfig) -> None:
    """Render the top operational navbar with title, breadcrumb, global search, status, notifications, and profile."""
    title_map = {k: title for k, title, _ in NAV_PAGES}
    page_title = title_map.get(page_key, "Overview")
    kpis = repo.get_kpis()
    open_alerts = repo.list_alerts(status="open", limit=5)

    col_title, col_search, col_status, col_notif, col_profile = st.columns([2.4, 2.0, 1.35, 1.15, 1.1])

    with col_title:
        st.markdown(
            f"""
            <div class="ag-breadcrumb">AeroGuard Intelligence &nbsp;/&nbsp; Operations &nbsp;/&nbsp; {page_title}</div>
            <div class="ag-page-title">{page_title}</div>
            """,
            unsafe_allow_html=True,
        )

    with col_search:
        search_val = st.text_input(
            "Global Search",
            value=st.session_state.get("global_search_query", ""),
            placeholder="Search frames, objects, zones, timestamps...",
            label_visibility="collapsed",
            key="topbar_global_search",
        )
        if search_val and search_val != st.session_state.get("_last_submitted_search", ""):
            st.session_state["_last_submitted_search"] = search_val
            st.session_state["global_search_query"] = search_val
            if page_key not in ("detection_explorer", "video_intelligence"):
                navigate_to("detection_explorer", explorer_search=search_val)
                st.rerun()

    with col_status:
        is_active = st.session_state.get("sim_running", False) or kpis["active_sessions"] > 0
        pill_cls = "ag-pill-green" if is_active else "ag-pill-blue"
        status_txt = "MONITORING ACTIVE" if is_active else "STANDBY · READY"
        st.markdown(
            f'<div style="padding-top:0.55rem;"><span class="ag-pill {pill_cls}">● {status_txt}</span></div>',
            unsafe_allow_html=True,
        )

    with col_notif:
        with st.popover(f"Alerts ({kpis['open_alerts']})", use_container_width=True):
            st.markdown("**Open Security Alerts**")
            if not open_alerts:
                st.caption("No unacknowledged alerts.")
            else:
                for a in open_alerts:
                    st.markdown(f"- **{a['severity'].upper()}** `{a['alert_uid']}` · {a['zone_name']} (`{a['timestamp']}`)")
                if st.button("Open Security Alerts", key="topbar_goto_alerts", use_container_width=True):
                    navigate_to("security_alerts")
                    st.rerun()

    with col_profile:
        with st.popover("Analyst", use_container_width=True):
            st.markdown("**Security Analyst**")
            st.caption(f"Drone ID: `{config.drone_id}`")
            st.caption(f"AI Mode: `{config.active_llm_provider}`")
            st.caption(f"DB: `{config.db_path.name}`")
            if st.button("System Settings", key="topbar_goto_settings", use_container_width=True):
                navigate_to("settings")
                st.rerun()

    st.markdown('<hr style="margin:0.35rem 0 1rem 0;border-color:rgba(148,163,184,0.12);">', unsafe_allow_html=True)


def ensure_hero_preview_image() -> Path:
    """Generate a realistic annotated drone preview image for the landing page hero."""
    demo_dir = ASSETS_DIR / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    out_path = demo_dir / "hero_preview_annotated.jpg"
    if out_path.exists():
        return out_path

    import cv2
    from src.video.sample_generator import _draw_aerial_property_base, _draw_truck, _overlay_drone_hud
    from src.vision.detector import render_annotated_frame

    raw_path = demo_dir / "_hero_raw.jpg"
    img = _draw_aerial_property_base(720, 405, "Garage Driveway", is_night=False)
    bbox_truck = _draw_truck(img, 420, 235, color_bgr=(195, 110, 35))
    _overlay_drone_hud(img, "2026-12-02T12:00:00Z", "Garage Driveway", "AG-DRONE-01")
    cv2.imwrite(str(raw_path), img, [int(cv2.IMWRITE_JPEG_QUALITY), 94])

    detections = [
        {
            "label": "truck",
            "category": "vehicle",
            "color_hint": "blue",
            "bbox": bbox_truck,
            "confidence": None,
            "is_simulated": True,
        }
    ]
    render_annotated_frame(raw_path, detections, out_path)
    raw_path.unlink(missing_ok=True)
    return out_path
