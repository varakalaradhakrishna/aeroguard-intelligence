# AeroGuard Intelligence

**Tagline:** *See Beyond Surveillance.*

AeroGuard Intelligence is an AI-powered Drone Security Analyst Agent built for docked-drone fixed-property monitoring. It transforms simulated or uploaded drone video footage and flight telemetry into searchable frame-level intelligence, context-aware security alerts, evidence-backed incident investigations, and grounded natural-language Q&A.

> **Simulation & Integrity Disclosure:** AeroGuard Intelligence does **not** connect to physical drone hardware. Simulated drone telemetry and synthetic property surveillance frames are explicitly marked as simulated throughout the UI, database, and exported reports. Detection confidence scores are reported only when produced by an active computer vision model.

---

## Key Capabilities

1. **Product Landing & Enterprise SaaS Dashboard**: Responsive dark-mode UI built with Streamlit, custom CSS, Bento Grid layout, Lucide-style SVG icons, and an original AeroGuard SVG brand mark.
2. **Live Monitoring Simulation & Stream Upload**: Step through realistic multi-zone property patrols or upload custom `.mp4`/`.avi`/`.mov` videos paired with validated telemetry CSV files.
3. **Frame-by-Frame Video Intelligence**: Configurable OpenCV sampling, SHA-256 duplicate-frame prevention, SQLite frame indexing, optional CPU BLIP image captioning, and a Frame Evidence Inspector modal.
4. **Detection Explorer**: Multi-filter explorer by object category, color hint (HSV analysis), property zone, monitoring session, confidence threshold, and timestamp.
5. **Context-Aware Security Alert Engine**: Evaluates configurable SQLite rules—restricted hours, loitering duration, restricted zone vehicle entry, repeated category observations, and abnormal drone telemetry—explaining *why* each alert triggered and *what remains unknown*.
6. **Incident Investigation Workspace**: Connects triggering frames, adjacent frames, telemetry, triggered rules, historical category matches, missing-information disclosures, and analyst notes.
7. **AI Security Assistant (LangChain + SQLite)**: LangChain retrieval chain over SQLite supporting optional OpenAI/Gemini LLMs as well as a fully functional, zero-key **Database-Backed Grounded Fallback Mode**.
8. **Analytics & Exportable Reports**: Real Plotly charts connected to SQLite records plus one-click CSV and branded PDF report downloads.

---

## Project Structure

```text
aeroguard-intelligence/
├── app.py                          # Main Streamlit application & router
├── requirements.txt                # Python 3.11+ dependencies
├── pytest.ini                      # Pytest configuration
├── .env.example                    # Environment configuration template
├── .streamlit/config.toml          # Streamlit dark theme & navigation config
├── assets/
│   ├── logo/aeroguard_logo.svg     # Original radar + drone + shield SVG logo
│   ├── styles/theme.css            # Linear/Stripe/Vercel-inspired design system
│   └── demo/                       # Generated hero preview assets
├── pages/
│   ├── landing.py                  # Product landing page
│   ├── overview.py                 # Operational overview dashboard
│   ├── live_monitoring.py          # Simulated & uploaded live monitoring
│   ├── video_intelligence.py       # Video ingestion & frame evidence modal
│   ├── detection_explorer.py       # Object detection filter & history explorer
│   ├── security_alerts.py          # Alert triage & configurable rules
│   ├── incident_investigation.py   # Evidence-based case workspace
│   ├── ai_assistant.py             # LangChain SQLite Q&A assistant
│   ├── analytics_reports.py        # Plotly analytics & CSV/PDF exports
│   └── settings.py                 # Zones, AI backends & DB maintenance
├── src/
│   ├── database/                   # SQLite schema, connection manager, repository
│   ├── telemetry/                  # Simulated telemetry, CSV validator, associator
│   ├── video/                      # OpenCV frame extractor & synthetic scene builder
│   ├── vision/                     # Ultralytics YOLO wrapper, HSV color, optional BLIP
│   ├── intelligence/               # Context-aware event synthesis & unknowns analysis
│   ├── alerts/                     # Configurable rule engine & orchestration pipeline
│   ├── assistant/                  # SQLite evidence retriever & LangChain Q&A agent
│   ├── reporting/                  # Real analytics aggregations & CSV/PDF exporter
│   └── utilities/                  # Config, logging, shared UI components
├── data/
│   ├── sample/                     # Generated sample MP4 video & telemetry CSV
│   └── processed/                  # Persistent SQLite DB, frames, benchmark outputs
├── tests/
│   ├── test_aeroguard.py           # Automated functional & scenario test suite
│   └── benchmark_scalability.py    # 100–5,000 frame scalability benchmark
└── docs/
    ├── architecture.md
    ├── design_decisions.md
    ├── testing_report.md
    ├── scalability_results.md
    ├── limitations.md
    ├── ai_tool_usage.md
    ├── demo_script.md
    └── AeroGuard_Intelligence_Assessment_Report.pdf
```

---

## Setup & Installation

### 1. Clone or Open Project Directory

```bash
cd aeroguard-intelligence
```

### 2. Create Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional)

```bash
cp .env.example .env
```

By default, AeroGuard runs completely offline/locally on CPU without requiring any paid API keys. To optionally enable an external LLM inside the AI Security Assistant, set `OPENAI_API_KEY` or `GOOGLE_API_KEY` in `.env`.

---

## Running the Application

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`). Click **Explore Live Dashboard** on the landing page, then visit **Live Monitoring** -> **Start Simulation** to immediately populate and explore the full assessment scenarios.

---

## Running Automated Tests & Benchmarks

```bash
pytest -v
python tests/benchmark_scalability.py
```

See [docs/testing_report.md](docs/testing_report.md) and [docs/scalability_results.md](docs/scalability_results.md) for verified results.
