"""UI module, design asset, and end-to-end controller verification tests."""

from __future__ import annotations

import importlib
from pathlib import Path

from src.utilities.ui import ASSETS_DIR, NAV_PAGES, ensure_hero_preview_image, get_logo_svg, lucide_icon


def test_branding_assets_and_theme_present() -> None:
    """Verify SVG logo, CSS theme, and generated hero preview image exist and render."""
    logo_svg = ASSETS_DIR / "logo" / "aeroguard_logo.svg"
    theme_css = ASSETS_DIR / "styles" / "theme.css"
    assert logo_svg.exists()
    assert theme_css.exists()
    assert "<svg" in get_logo_svg(32)
    assert "<svg" in lucide_icon("radar", size=18)

    hero_img = ensure_hero_preview_image()
    assert hero_img.exists()
    assert hero_img.stat().st_size > 1000


def test_all_pages_importable_and_nav_complete() -> None:
    """Verify landing page and all 9 dashboard page modules expose their render functions."""
    landing = importlib.import_module("pages.landing")
    assert callable(getattr(landing, "render_landing_page"))

    expected_renderers = {
        "overview": "render_overview_page",
        "live_monitoring": "render_live_monitoring_page",
        "video_intelligence": "render_video_intelligence_page",
        "detection_explorer": "render_detection_explorer_page",
        "security_alerts": "render_security_alerts_page",
        "incident_investigation": "render_incident_investigation_page",
        "ai_assistant": "render_ai_assistant_page",
        "analytics_reports": "render_analytics_reports_page",
        "settings": "render_settings_page",
    }
    nav_keys = [k for k, _, _ in NAV_PAGES]
    assert nav_keys == list(expected_renderers.keys())

    for page_key, fn_name in expected_renderers.items():
        mod = importlib.import_module(f"pages.{page_key}")
        assert callable(getattr(mod, fn_name)), f"Missing {fn_name} in pages.{page_key}"
