# AeroGuard Intelligence — Live Demonstration Script

Estimated duration: **3–4 minutes**

1. **Launch Application**:
   - Run `streamlit run app.py` and open `http://localhost:8501`.
   - Present the **Landing Page**: point out the floating navigation bar, hero surveillance preview, Bento capability cards, and `Monitor -> Understand -> Respond` workflow.
   - Click **Explore Live Dashboard**.
2. **Overview Dashboard (Empty / Live State)**:
   - Highlight the top navigation bar (breadcrumb, global search, monitoring status, alerts popover) and SQLite-driven KPI cards.
3. **Start Simulated Drone Monitoring (`Live Monitoring`)**:
   - Navigate to **Live Monitoring** in the sidebar.
   - Note the explicit **SIMULATED DEMO MODE** banner.
   - Select **Full Assessment Security Patrol (Day + Night + Perimeter)** and click **Start Simulation**.
   - Show real-time progress, annotated frame preview, and live telemetry metrics (drone ID, altitude, speed, battery, GPS).
4. **Inspect Frame-by-Frame Intelligence (`Video Intelligence`)**:
   - Open **Video Intelligence**, search for `12:00` or `Main Gate`, and click **Inspect Evidence** on a frame to open the Frame Evidence Inspector modal (raw vs annotated toggle, telemetry JSON, detections, and VLM status).
5. **Explore Object Detections (`Detection Explorer`)**:
   - Filter by `vehicle` + `blue` to locate the `12:00` blue truck observation at `Garage Driveway`, and highlight the category-match transparency notice.
6. **Review Contextual Alerts & Rules (`Security Alerts`)**:
   - Filter alerts by `critical` to examine the `00:01` person-at-Main-Gate alert and the restricted Perimeter Fence vehicle alert.
   - Open **View Details** and demonstrate **Acknowledge** and the **Configurable Security Rules** tab.
7. **Investigate an Incident (`Incident Investigation`)**:
   - Click **Investigate** on the critical night alert.
   - Walk through the chronological event timeline, triggering frame, telemetry, AI explanation, **Missing Information & Unknowns**, and save an analyst note.
8. **Query the AI Assistant (`AI Security Assistant`)**:
   - Click `"Show all blue vehicles detected near the garage."` and `"What happened before the critical alert?"`.
   - Expand **View Cited SQLite Evidence** to show frame IDs, alert IDs, and thumbnails.
9. **Analytics, Reports & Scalability (`Analytics & Reports`)**:
   - Show the live Plotly charts connected to SQLite and download the **PDF Security Report** and CSV exports.
   - Conclude by referencing `docs/scalability_results.md` (100–5,000 frames) and `docs/limitations.md`.
