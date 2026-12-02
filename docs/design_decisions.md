# Design Decisions — AeroGuard Intelligence

## 1. Streamlit Single-Runtime Multi-Page Architecture
- **Decision**: Use `app.py` with `showSidebarNavigation = false` in `.streamlit/config.toml` dispatching cleanly to modular page renderers in `pages/*.py`, combined with a custom CSS design system (`assets/styles/theme.css`).
- **Why**: Enables both a full-bleed product Landing Page (`pages/landing.py`) and a cohesive SaaS Application Shell with a persistent custom sidebar, global search topbar, notifications popover, and responsive Bento Grids—without duplicating shell boilerplate across pages.

## 2. Separation of Detection, Captioning, and Reasoning
- **Decision**: Keep object detection (`ObjectDetectorService`), optional image captioning (`ImageCaptioner`), context synthesis (`ContextAnalyzer`), and rule evaluation (`SecurityRuleEngine`) as separate modules.
- **Why**: Prevents conflating object detection with captioning or VLM text similarity. Simulated scene fixtures explicitly set `confidence=None` and `is_simulated=True` so synthetic tests never masquerade as neural network probability outputs.

## 3. SQLite with WAL Mode and Deterministic Deduplication
- **Decision**: Use SQLite (`WAL` journal mode, foreign keys enabled, explicit indexes on timestamps, categories, sessions, and alert severities) with deterministic `alert_uid` hashes and frame checksum checks.
- **Why**: Guarantees zero-setup local persistence across application restarts, sub-millisecond indexed lookups up to 5,000+ frames, and safe idempotency when re-running pipelines.

## 4. Rule-Driven Alerting Instead of Detection-Driven Alerting
- **Decision**: Alerts are generated only when an enabled rule in `security_rules` matches contextualized conditions (e.g., restricted hours, loitering duration, restricted zone vehicle entry, repeated category count, or abnormal telemetry).
- **Why**: Detecting a person at 12:01 PM near the main gate is routine activity, not an alert; detecting a person at 00:01 AM during restricted hours is actionable. Each alert records *why* it fired and *what remains unknown*.

## 5. LangChain Grounding with Zero-Key Fallback
- **Decision**: Build `SecurityAssistantAgent` on `langchain_core` runnables backed by `EvidenceRetriever` (SQLite queries), supporting optional OpenAI/Gemini chat models when keys exist, and a deterministic evidence-synthesizing fallback when no API key is configured.
- **Why**: Ensures the assistant works reliably in offline/evaluation environments without paid API keys while preserving strict evidence citation (`FRM-...`, `ALT-...`, exact timestamps).
