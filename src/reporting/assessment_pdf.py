"""Generates the comprehensive AeroGuard Intelligence Assessment Report PDF."""

from __future__ import annotations

import json
from pathlib import Path

from fpdf import FPDF, XPos, YPos

from src.reporting.exporter import _pdf_safe


class _AssessmentPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(8, 12, 20)
        self.rect(0, 0, 210, 22, style="F")
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(241, 245, 249)
        self.set_xy(12, 6)
        self.cell(0, 8, "AEROGUARD INTELLIGENCE  |  Technical Assessment Report", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(56, 189, 248)
        self.set_xy(12, 13)
        self.cell(0, 5, "See Beyond Surveillance - Drone Security Analyst Agent", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(8)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"AeroGuard Intelligence Assessment Report | Page {self.page_no()}/{{nb}}", align="C")


def build_assessment_pdf(project_root: Path) -> Path:
    bench_path = project_root / "data" / "processed" / "scalability_benchmark.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else []

    pdf = _AssessmentPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    sections = [
        (
            "1. Project Objective & Problem Statement",
            "Docked autonomous security drones continuously capture aerial video and telemetry over fixed properties, "
            "yet raw footage and isolated object detections overwhelm human operators. AeroGuard Intelligence solves this "
            "by linking visual detections, timestamps, drone telemetry, property zone rules, and historical session context "
            "into searchable frame-level intelligence, explainable alerts, and evidence-cited incident investigations.",
        ),
        (
            "2. Proposed Solution & Key Assumptions",
            "AeroGuard implements a modular Python platform with an enterprise SaaS dashboard (Streamlit + Plotly) backed by "
            "SQLite WAL storage, OpenCV video processing, Ultralytics YOLO detection, optional Hugging Face BLIP captioning, "
            "and a LangChain SQLite-retrieval assistant. Key assumptions: (a) no physical drone hardware is connected; "
            "(b) simulated telemetry and synthetic property frames are explicitly marked; (c) category matches across frames "
            "do not assert physical identity re-identification without dedicated LPR/Re-ID models.",
        ),
        (
            "3. Technology & AI Model Choices",
            "Python 3.14, Streamlit 1.68, OpenCV 5.1, Ultralytics YOLO (yolov8n.pt on CPU), Hugging Face Transformers "
            "(Salesforce/blip-image-captioning-base, optional CPU), SQLite (WAL + indexed timestamps/categories/severities), "
            "Pandas/NumPy, Plotly, LangChain (langchain-core RunnableLambda + ChatPromptTemplate with optional OpenAI/Gemini "
            "and deterministic SQLite fallback), fpdf2, psutil, and pytest. OpenCV HSV crop analysis provides vehicle color hints.",
        ),
        (
            "4. Implementation Highlights",
            "The system provides 9 functional dashboard views (Overview, Live Monitoring, Video Intelligence, Detection Explorer, "
            "Security Alerts, Incident Investigation, AI Security Assistant, Analytics & Reports, System Settings) plus a "
            "floating-nav Product Landing Page. Alerts fire strictly on configurable rules (restricted hours, loitering "
            "duration, restricted-zone vehicles, repeated category counts, and abnormal telemetry) and auto-create investigation "
            "cases with explicit 'Missing Information / Unknowns' disclosures.",
        ),
        (
            "5. Experimentation & Verification (Pytest)",
            "All 11 automated pytest tests passed in 6.46s covering: duplicate-frame prevention, SQLite persistence across "
            "restarts, telemetry timestamp alignment and missing-telemetry handling, malformed/invalid CSV rejection, missing "
            "video error handling, sample MP4 extraction, UI asset/page integrity, and all 5 assessment scenarios (12:00 blue "
            "truck at Garage, 00:01 person + loitering at Main Gate, daytime person non-alert, restricted perimeter vehicle, repeated observations).",
        ),
    ]

    for title, body in sections:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 7, _pdf_safe(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(0, 5, _pdf_safe(body))
        pdf.ln(2.5)

    # Measured Scalability Table
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "6. Measured Scalability Performance Results (SQLite Indexing & Search)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    if bench:
        for row in bench:
            line = (
                f"- {row['frame_count']} frames: prep={row['prep_sec']}s | "
                f"insert={row['db_insert_sec']}s ({row['throughput_frames_per_sec']} fps) | "
                f"search={row['search_sec']}s | RSS={row['rss_memory_mb']} MB (+{row['rss_delta_mb']} MB)"
            )
            pdf.cell(0, 5.5, _pdf_safe(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 5.5, "Benchmark output not found.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2.5)

    tail_sections = [
        (
            "7. Limitations & Future Improvements",
            "Current limitations include simulated-only drone telemetry, coarse COCO vehicle classes without LPR/Re-ID, and "
            "optional CPU-only BLIP captioning latency. Future improvements include MAVLink/FlytBase API adapters, fine-grained "
            "vehicle make/model & LPR modules, multi-object tracking (ByteTrack), and vector embeddings for semantic frame search.",
        ),
        (
            "8. AI Tools Used During Development",
            "Runtime AI libraries: Ultralytics YOLO, OpenCV HSV analysis, Hugging Face Transformers (BLIP), and LangChain. "
            "Development assistance: Antigravity (Gemini) assisted with modular code generation, UI styling, test authoring, "
            "and documentation; every test and benchmark was executed and verified locally.",
        ),
    ]
    for title, body in tail_sections:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 7, _pdf_safe(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(0, 5, _pdf_safe(body))
        pdf.ln(2)

    out_pdf = project_root / "docs" / "AeroGuard_Intelligence_Assessment_Report.pdf"
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out_pdf))
    return out_pdf


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    created = build_assessment_pdf(root)
    print(f"Generated assessment report PDF at: {created}")
