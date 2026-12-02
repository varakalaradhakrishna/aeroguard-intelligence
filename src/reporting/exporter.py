"""CSV and branded PDF report export utilities."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
from fpdf import FPDF, XPos, YPos

from src.database.repository import AeroGuardRepository
from src.reporting.analytics import compute_analytics_bundle


def _pdf_safe(text: object) -> str:
    """Normalize Unicode punctuation to Latin-1 safe equivalents for standard PDF fonts."""
    s = str(text or "")
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2192": "->",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u00b1": "+/-",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame cleanly as UTF-8 CSV bytes."""
    if df.empty:
        return b""
    return df.to_csv(index=False).encode("utf-8")


class _AeroGuardPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(11, 18, 32)
        self.rect(0, 0, 210, 22, style="F")
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(241, 245, 249)
        self.set_xy(12, 6)
        self.cell(0, 8, "AEROGUARD INTELLIGENCE  |  Security Operations Report", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(148, 163, 184)
        self.set_xy(12, 13)
        self.cell(0, 5, "See Beyond Surveillance - Evidence-Based Drone Security Intelligence", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(8)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"AeroGuard Intelligence | Page {self.page_no()}/{{nb}}", align="C")


def generate_pdf_security_report(
    repo: AeroGuardRepository,
    output_path: Optional[str | Path] = None,
) -> bytes:
    """Build a structured PDF security summary from live SQLite records."""
    kpis = repo.get_kpis()
    bundle = compute_analytics_bundle(repo)
    alerts = repo.list_alerts(limit=30)

    pdf = _AeroGuardPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 6, _pdf_safe(f"Generated: {generated_at} | Data Source: Local SQLite Store"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # KPI Summary
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, "1. Operational Metrics (Measured Database Counts)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    perf = bundle["perf_stats"]
    mean_ms_txt = f"{perf['mean_ms']} ms" if perf["mean_ms"] is not None else "Not measured"
    metrics_lines = [
        f"- Total Frames Indexed: {kpis['total_frames']}",
        f"- Total Objects Detected: {kpis['total_detections']}",
        f"- Total Alerts Generated: {kpis['total_alerts']} (Open: {kpis['open_alerts']})",
        f"- Severity Breakdown: Critical={kpis['severity_counts']['critical']}, Warning={kpis['severity_counts']['warning']}, Info={kpis['severity_counts']['info']}",
        f"- Open / Active Investigations: {kpis['investigations_open']}",
        f"- Mean Frame Processing Latency: {mean_ms_txt}",
    ]
    for line in metrics_lines:
        pdf.cell(0, 6, _pdf_safe(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # Category Distribution
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, "2. Detection Category Distribution", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    if kpis["category_counts"]:
        for cat, cnt in kpis["category_counts"].items():
            pdf.cell(0, 6, _pdf_safe(f"- {cat}: {cnt} observation(s)"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 6, "No object detections recorded yet.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # Recent Alerts
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, "3. Recent Contextual Security Alerts", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    if alerts:
        for a in alerts[:15]:
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(
                0,
                5,
                _pdf_safe(f"[{a['severity'].upper()}] {a['alert_uid']} | {a['timestamp']} | {a['zone_name']} | Status: {a['status']}"),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            pdf.set_font("Helvetica", "", 9)
            pdf.multi_cell(0, 5, _pdf_safe(f"Reason: {a['reason']} (Frame: {a['frame_uid']})"))
            pdf.ln(1)
    else:
        pdf.cell(0, 6, "No security alerts recorded.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(3)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(
        0,
        4.5,
        _pdf_safe(
            "Disclosure: Simulated telemetry and synthetic demo scenes are explicitly flagged in the AeroGuard database. "
            "No physical drone hardware connection is claimed. Detection confidence values are shown only when produced by an active vision model."
        ),
    )

    raw_bytes = bytes(pdf.output())
    if output_path is not None:
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw_bytes)
    return raw_bytes
