"""Landing page for AeroGuard Intelligence."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from src.utilities.ui import ensure_hero_preview_image, get_logo_svg, lucide_icon, navigate_to


def _img_to_base64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def render_landing_page() -> None:
    """Render the AeroGuard Intelligence product landing page."""
    preview_path = ensure_hero_preview_image()
    preview_b64 = _img_to_base64(preview_path)
    logo_svg = get_logo_svg(32)

    # Floating Glass Navigation Bar
    nav_left, nav_right = st.columns([5.2, 1.3])
    with nav_left:
        st.markdown(
            f"""
            <div class="ag-glass-nav" style="margin-bottom:0;">
                <div style="display:flex;align-items:center;gap:0.65rem;">
                    {logo_svg}
                    <div>
                        <span style="font-weight:700;font-size:1rem;color:#F8FAFC;">AeroGuard</span>
                        <span style="font-size:0.75rem;color:#38BDF8;margin-left:0.35rem;font-weight:600;">INTELLIGENCE</span>
                    </div>
                </div>
                <div class="ag-nav-links">
                    <a href="#product">Product</a>
                    <a href="#capabilities">Capabilities</a>
                    <a href="#technology">Technology</a>
                    <a href="#about">About</a>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with nav_right:
        st.write("")
        if st.button("Launch Dashboard →", key="landing_nav_launch", type="primary", use_container_width=True):
            navigate_to("overview")
            st.rerun()

    st.write("")

    # Hero Section
    hero_left, hero_right = st.columns([1.08, 1.15], gap="large")
    with hero_left:
        st.markdown(
            """
            <div id="product" style="padding-top:0.5rem;">
                <span class="ag-pill ag-pill-blue">DOCKED DRONE SECURITY ANALYST · SEE BEYOND SURVEILLANCE</span>
                <h1 style="font-size:clamp(2.0rem, 3.6vw, 3.05rem);font-weight:800;line-height:1.1;letter-spacing:-0.03em;margin:1rem 0 0.85rem 0;color:#F8FAFC;">
                    Your Property. Under Intelligent Aerial Protection.
                </h1>
                <p style="font-size:1.02rem;line-height:1.65;color:#94A3B8;margin-bottom:1.35rem;">
                    AeroGuard transforms drone video and telemetry into real-time security intelligence,
                    helping teams detect unusual activity, investigate incidents, and understand what is
                    happening across their property.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta1, cta2 = st.columns([1, 1])
        with cta1:
            if st.button("Explore Live Dashboard", key="hero_explore_btn", type="primary", use_container_width=True):
                navigate_to("overview")
                st.rerun()
        with cta2:
            st.markdown(
                '<a href="#capabilities" style="display:flex;align-items:center;justify-content:center;height:38px;border-radius:12px;border:1px solid rgba(148,163,184,0.28);color:#E2E8F0;text-decoration:none;font-size:0.9rem;font-weight:500;background:rgba(15,22,36,0.6);">Discover Capabilities ↓</a>',
                unsafe_allow_html=True,
            )

        st.markdown(
            """
            <div style="display:flex;gap:1.25rem;flex-wrap:wrap;margin-top:1.35rem;font-size:0.82rem;color:#94A3B8;">
                <span>● Frame-Level SQLite Indexing</span>
                <span>● Rule-Backed Context Alerts</span>
                <span>● Evidence-Cited AI Assistant</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with hero_right:
        st.markdown(
            f"""
            <div class="ag-card" style="padding:1rem;border-color:rgba(59,130,246,0.32);">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.65rem;">
                    <span style="font-size:0.8rem;font-weight:600;color:#E2E8F0;">SIMULATED DRONE SURVEILLANCE FEED · AG-DRONE-01</span>
                    <span class="ag-pill ag-pill-cyan">PREVIEW · SIMULATED</span>
                </div>
                <img src="data:image/jpeg;base64,{preview_b64}" style="width:100%;border-radius:12px;border:1px solid rgba(148,163,184,0.18);display:block;" alt="Simulated AeroGuard Aerial Surveillance Preview"/>
                <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:0.55rem;margin-top:0.75rem;">
                    <div style="background:#0B111E;border:1px solid rgba(148,163,184,0.12);border-radius:10px;padding:0.5rem 0.65rem;">
                        <div style="font-size:0.68rem;color:#64748B;">ZONE</div>
                        <div style="font-size:0.82rem;font-weight:600;color:#F1F5F9;">Garage Driveway</div>
                    </div>
                    <div style="background:#0B111E;border:1px solid rgba(148,163,184,0.12);border-radius:10px;padding:0.5rem 0.65rem;">
                        <div style="font-size:0.68rem;color:#64748B;">ALTITUDE / SPD</div>
                        <div style="font-size:0.82rem;font-weight:600;color:#F1F5F9;">18.4m · 4.1 m/s</div>
                    </div>
                    <div style="background:#0B111E;border:1px solid rgba(148,163,184,0.12);border-radius:10px;padding:0.5rem 0.65rem;">
                        <div style="font-size:0.68rem;color:#64748B;">BATTERY / GPS</div>
                        <div style="font-size:0.82rem;font-weight:600;color:#6EE7B7;">88% · GPS OK</div>
                    </div>
                    <div style="background:#0B111E;border:1px solid rgba(148,163,184,0.12);border-radius:10px;padding:0.5rem 0.65rem;">
                        <div style="font-size:0.68rem;color:#64748B;">DETECTION</div>
                        <div style="font-size:0.82rem;font-weight:600;color:#93C5FD;">Blue Truck @ 12:00</div>
                    </div>
                </div>
                <div style="margin-top:0.7rem;padding:0.65rem 0.8rem;border-radius:12px;background:rgba(239,68,68,0.10);border:1px solid rgba(239,68,68,0.28);display:flex;justify-content:space-between;align-items:center;gap:0.75rem;">
                    <div style="font-size:0.8rem;color:#FECACA;">
                        <b>Contextual Alert Example:</b> Person near Main Gate at 00:01 UTC — Restricted Hours Rule Triggered
                    </div>
                    <span class="ag-pill ag-pill-red">CRITICAL</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    st.write("")

    # Feature Showcase Bento Grid
    st.markdown(
        f"""
        <div id="capabilities" style="margin-top:1.5rem;">
            <span class="ag-pill ag-pill-cyan">CAPABILITIES</span>
            <h2 style="font-size:1.75rem;font-weight:700;margin:0.5rem 0 0.35rem 0;color:#F8FAFC;">Intelligence Built for Fixed-Property Aerial Security</h2>
            <p style="color:#94A3B8;font-size:0.95rem;max-width:680px;">Every detection is linked to drone telemetry, restricted-zone rules, and historical frame evidence—eliminating blind alerts.</p>
            <div class="ag-bento-grid">
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("search", 20, "#60A5FA")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">1. Intelligent Object Detection</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Detects people, vehicles, and property objects using CPU-capable Ultralytics YOLO with honest confidence reporting and HSV vehicle color estimation.</p>
                </div>
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("bell", 20, "#F59E0B")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">2. Context-Aware Security Alerts</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Evaluates restricted hours, loitering duration, restricted zones, repeated observations, and abnormal telemetry before raising an alert.</p>
                </div>
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("video", 20, "#06B6D4")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">3. Frame-by-Frame Video Intelligence</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Samples video streams at configurable intervals, generates SHA-256 deduplicated frame records, and builds a searchable visual index.</p>
                </div>
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("radar", 20, "#10B981")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">4. Drone Telemetry Monitoring</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Associates GPS coordinates, altitude, speed, battery level, and flight status with every video frame via timestamp alignment and CSV validation.</p>
                </div>
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("file-search", 20, "#93C5FD")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">5. Historical Incident Investigation</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Inspect alert timelines, frame evidence, triggered rules, and explicitly documented unknowns inside an analyst investigation workspace.</p>
                </div>
                <div class="ag-card">
                    <div class="ag-feature-icon">{lucide_icon("bot", 20, "#38BDF8")}</div>
                    <h4 style="margin:0 0 0.4rem 0;color:#F8FAFC;">6. AI Security Assistant</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Ask natural-language security questions powered by LangChain retrieval over SQLite—with grounded citations and zero fabricated events.</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    st.write("")

    # How AeroGuard Works (3-step workflow)
    st.markdown(
        f"""
        <div id="technology" style="margin-top:1.75rem;">
            <span class="ag-pill ag-pill-blue">WORKFLOW & ARCHITECTURE</span>
            <h2 style="font-size:1.75rem;font-weight:700;margin:0.5rem 0 1rem 0;color:#F8FAFC;">Monitor → Understand → Respond</h2>
            <div class="ag-steps-grid">
                <div class="ag-card">
                    <span class="ag-pill ag-pill-blue">STEP 01 · MONITOR</span>
                    <h4 style="margin:0.65rem 0 0.35rem 0;">Ingest Frames & Telemetry</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">OpenCV samples video streams alongside simulated or CSV-uploaded drone telemetry, indexing every frame uniquely in SQLite.</p>
                </div>
                <div class="ag-card">
                    <span class="ag-pill ag-pill-cyan">STEP 02 · UNDERSTAND</span>
                    <h4 style="margin:0.65rem 0 0.35rem 0;">Contextualize Observations</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Vision detections combine with zone policies, time-of-day rules, telemetry health, and session history to establish factual context.</p>
                </div>
                <div class="ag-card">
                    <span class="ag-pill ag-pill-green">STEP 03 · RESPOND</span>
                    <h4 style="margin:0.65rem 0 0.35rem 0;">Investigate & Query Evidence</h4>
                    <p style="margin:0;color:#94A3B8;font-size:0.87rem;line-height:1.55;">Security teams review explainable alerts, inspect frame evidence, query history with AI, and export auditable CSV/PDF reports.</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")

    # Technology Architecture & About Section
    st.markdown(
        """
        <div id="about" class="ag-card" style="margin-top:1.5rem;">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:1.5rem;align-items:center;">
                <div style="max-width:660px;">
                    <span class="ag-pill ag-pill-slate">ARCHITECTURE & TRANSPARENCY</span>
                    <h3 style="margin:0.6rem 0 0.4rem 0;color:#F8FAFC;">Built for Explainable, CPU-Accessible Security Intelligence</h3>
                    <p style="margin:0;color:#94A3B8;font-size:0.88rem;line-height:1.6;">
                        Designed around Python, Streamlit, OpenCV, Ultralytics YOLO, optional Hugging Face BLIP captioning,
                        SQLite, Plotly, and LangChain. All simulated telemetry and synthetic scenes are explicitly badged—no physical
                        drone hardware connection is claimed, and no detection confidences or benchmarks are ever fabricated.
                    </p>
                </div>
                <div style="display:flex;flex-direction:column;gap:0.4rem;font-size:0.82rem;color:#CBD5E1;">
                    <span>✓ SQLite Indexed Persistence</span>
                    <span>✓ Zero-GPU Baseline Compatibility</span>
                    <span>✓ Grounded Evidence & Unknowns Disclosure</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    cta_col1, cta_col2, cta_col3 = st.columns([1, 1.4, 1])
    with cta_col2:
        if st.button("Launch AeroGuard Operations Dashboard →", key="landing_bottom_cta", type="primary", use_container_width=True):
            navigate_to("overview")
            st.rerun()

    st.markdown(
        """
        <div style="margin-top:2.2rem;padding:1.25rem 0;border-top:1px solid rgba(148,163,184,0.14);display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.75rem;font-size:0.8rem;color:#64748B;">
            <div><b style="color:#E2E8F0;">AeroGuard Intelligence</b> · See Beyond Surveillance.</div>
            <div>Drone Security Analyst Assessment Platform · Python · SQLite · OpenCV · YOLO · LangChain</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
