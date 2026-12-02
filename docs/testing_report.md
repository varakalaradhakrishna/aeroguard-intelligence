# Testing Report — AeroGuard Intelligence

**Test Framework:** `pytest 9.2.0` (Python 3.14.3, Windows)  
**Command:** `.venv\Scripts\python.exe -m pytest -v`  
**Observed Result:** **11 passed in 6.46s** (0 failed, 0 skipped)

---

## Automated Test Cases

| Test Function | Scope Verified | Expected Result | Actual Result |
|---|---|---|---|
| `test_frame_indexing_duplicate_prevention_and_restart_persistence` | Frame indexing, checksum duplicate rejection, detection storage, SQLite reload across restart | Second identical frame rejected (`created=False`); data survives fresh `DatabaseManager` instantiation | **PASSED** |
| `test_telemetry_association_and_missing_telemetry` | Timestamp nearest-neighbor telemetry lookup (±30s) & missing telemetry handling | Matches nearest telemetry at `12:00:10Z`; returns `None` outside tolerance or on empty list | **PASSED** |
| `test_invalid_csv_uploads` | Missing required columns, malformed timestamps, out-of-range latitude | Missing columns returns error; valid rows preserved while invalid rows skipped with warnings | **PASSED** |
| `test_missing_video_handling` | Graceful error handling on non-existent video file | Raises `VideoProcessingError` cleanly without crash | **PASSED** |
| `test_sample_video_generation_and_extraction` | Real MP4 creation, CSV parsing, OpenCV frame extraction, and pipeline indexing | Generates playable MP4 & CSV; extracts & indexes `>= 5` frames | **PASSED** |
| `test_assessment_scenario_1_blue_f150_garage_1200` | Scenario 1: Blue pickup (Ford F150 fixture) near `Garage Driveway` at `12:00` + AI Q&A | Blue truck stored (`confidence=None` for simulated fixture); assistant cites frame & `12:00` | **PASSED** |
| `test_assessment_scenario_2_person_main_gate_0001_and_loitering` | Scenario 2: Person at `Main Gate` at `00:01`–`00:02:15` triggers restricted-hours + loitering alerts + investigation + AI Q&A | Both rules trigger; investigation scaffold populated with unknowns; assistant cites `Main Gate` & `00:01` | **PASSED** |
| `test_assessment_scenario_3_person_outside_restricted_hours` | Scenario 3: Person at `Main Gate` at `12:01` (daytime) | Detection stored; `RULE_RESTRICTED_HOURS_PERSON` does **not** trigger | **PASSED** |
| `test_assessment_scenario_4_and_5_restricted_zone_vehicle_and_repeated_category` | Scenarios 4 & 5: Vehicle in `Perimeter Fence` + abnormal telemetry + repeated category + alert deduplication + analytics + PDF export | All three rules trigger; re-evaluating same frame creates 0 duplicate alerts; valid `%PDF` exported | **PASSED** |
| `test_branding_assets_and_theme_present` | SVG logo, CSS theme, Lucide icons, and hero preview image generation | All brand assets exist and hero preview renders cleanly | **PASSED** |
| `test_all_pages_importable_and_nav_complete` | Landing page and all 9 dashboard page modules expose valid renderers matching `NAV_PAGES` | All 10 UI modules import cleanly and match sidebar navigation | **PASSED** |
