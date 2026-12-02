# AeroGuard Intelligence — System Architecture

## 1. High-Level Architecture

AeroGuard Intelligence uses a layered, modular Python architecture that cleanly separates UI presentation (`app.py`, `pages/`), orchestration (`src/alerts/pipeline.py`), domain intelligence (`src/vision/`, `src/telemetry/`, `src/intelligence/`, `src/alerts/`, `src/assistant/`), and persistence (`src/database/`).

```text
[ Video File / Demo Scene ]       [ Telemetry CSV / Simulator ]
            │                                  │
            ▼                                  ▼
   OpenCV Frame Sampler              CSV Validator & Associator
     (src/video/)                        (src/telemetry/)
            │                                  │
            └──────────────┬───────────────────┘
                           ▼
             MonitoringPipeline (src/alerts/pipeline.py)
              ├── ObjectDetectorService (YOLO / Labeled Fixture + HSV Color)
              ├── ImageCaptioner (Optional HF BLIP CPU)
              ├── SQLite Persistence (frames, detected_objects, telemetry)
              ├── ContextAnalyzer (What, Where, When, Telemetry, History, Unknowns)
              └── SecurityRuleEngine (5 Configurable SQLite Rules -> alerts + investigations)
                           │
                           ▼
          SQLite Database (data/processed/aeroguard.db)
              ├── Overview & Analytics (Plotly + CSV/PDF Exporter)
              ├── Frame & Detection Explorers
              ├── Incident Investigation Workspace
              └── LangChain SecurityAssistantAgent (SQLite Retriever -> LLM / Fallback)
```

---

## 2. Data Flow

1. **Ingestion**: `Live Monitoring` or `Video Intelligence` triggers either `run_demo_scenario(...)` or `process_video_file(...)`.
2. **Telemetry Association**: `associate_telemetry(...)` aligns each frame timestamp with the nearest telemetry record within a ±30-second tolerance window. Missing telemetry remains `None` rather than being fabricated.
3. **Computer Vision**:
   - `ObjectDetectorService` runs Ultralytics YOLO when configured and weights are present, or processes explicitly labeled synthetic fixtures (`is_simulated=True`, `confidence=None`).
   - `estimate_dominant_color(...)` analyzes the center HSV crop of detected vehicles using OpenCV.
   - `ImageCaptioner` optionally generates natural-language scene captions via Hugging Face BLIP when enabled.
4. **Indexing & Deduplication**: `AeroGuardRepository.insert_frame(...)` computes SHA-256 image checksums and checks `(session_id, video_source_id, frame_index)` and `(session_id, checksum, timestamp)` before inserting, preventing duplicate records on re-runs.
5. **Contextual Synthesis**: `ContextAnalyzer.analyze_frame_context(...)` joins detections, timestamp, zone policy (`restricted_zones`), telemetry health, and prior session category observations into an explainable `security_events` row with an explicit `unknowns` field.
6. **Rule Evaluation**: `SecurityRuleEngine.evaluate(...)` checks all enabled `security_rules`, generates deduplicated `alerts`, and initializes an `investigations` case scaffold with a chronological timeline.
7. **Natural-Language Querying**: `SecurityAssistantAgent.ask(...)` uses a `langchain_core` `RunnableLambda` retrieval pipeline (`EvidenceRetriever` -> `ChatPromptTemplate` -> optional external LLM or deterministic SQLite-grounded fallback).

---

## 3. SQLite Database Design

All tables reside in `data/processed/aeroguard.db` with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`:

| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `monitoring_sessions` | Tracks live simulation & video upload runs | `session_uid` UNIQUE |
| `video_sources` | Metadata for uploaded/sample videos | `source_uid` UNIQUE, FK `session_id` |
| `telemetry` | Drone GPS, altitude, speed, battery, status | `UNIQUE(session_id, drone_id, timestamp)`, `idx_telemetry_timestamp` |
| `frames` | Frame-by-frame index with checksum & processing ms | `frame_uid` UNIQUE, `idx_frames_timestamp`, `idx_frames_session` |
| `detected_objects` | Bounding boxes, labels, categories, HSV colors | `idx_detections_category`, `idx_detections_timestamp`, `idx_detections_frame` |
| `security_rules` | Configurable rules persisted across restarts | `rule_code` UNIQUE |
| `restricted_zones` | Property zones & restricted-hour policies | `zone_name` UNIQUE |
| `security_events` | Contextualized event summaries & unknowns | `idx_events_category`, `idx_events_timestamp` |
| `alerts` | Rule-triggered alerts with acknowledgement state | `alert_uid` UNIQUE, `idx_alerts_severity`, `idx_alerts_status` |
| `investigations` | Analyst case workspace, timeline JSON, notes | `alert_id` UNIQUE FK |
| `activity_logs` | Audit trail for Overview Recent Activity | Ordered by `id DESC` |

---

## 4. AI Model Responsibilities

| Component | Model / Library | Responsibility | Hardware Requirement |
|---|---|---|---|
| Object Detection | Ultralytics `yolov8n.pt` (optional CPU) / `simulated_scene_fixture` | Detect `person`, `car`, `truck`, etc. with bounding boxes | CPU compatible |
| Vehicle Color Hint | OpenCV HSV Median/Mean Crop Analysis | Classify dominant vehicle hue (`blue`, `red`, `silver`, etc.) | CPU (OpenCV) |
| Image Captioning (Optional) | Hugging Face `Salesforce/blip-image-captioning-base` | Natural-language scene captioning when enabled | CPU (lazy-loaded) |
| Q&A Orchestration | `langchain_core` (`ChatPromptTemplate` + `RunnableLambda`) | Evidence retrieval + grounded response formatting | CPU / Optional API key |
