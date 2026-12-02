"""Comprehensive automated test suite for AeroGuard Intelligence."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.alerts.pipeline import MonitoringPipeline
from src.assistant.agent import SecurityAssistantAgent
from src.database import AeroGuardRepository, DatabaseManager
from src.reporting.analytics import compute_analytics_bundle
from src.reporting.exporter import generate_pdf_security_report
from src.telemetry.simulator import associate_telemetry, generate_simulated_telemetry, load_telemetry_csv
from src.utilities.config import AppConfig
from src.video.processor import VideoProcessingError, extract_frames_from_video
from src.video.sample_generator import generate_sample_video_and_csv


@pytest.fixture
def temp_runtime(tmp_path: Path):
    """Create an isolated temporary AppConfig, DatabaseManager, and AeroGuardRepository."""
    data_dir = tmp_path / "data"
    db_path = data_dir / "processed" / "test_aeroguard.db"
    cfg = AppConfig(
        project_root=tmp_path,
        db_path=db_path,
        data_dir=data_dir,
        demo_mode=True,
        detector_backend="simulated",
    )
    cfg.ensure_directories()
    db = DatabaseManager(db_path)
    repo = AeroGuardRepository(db)
    return cfg, repo


# ---------------------------------------------------------------------------
# 1. Database Persistence & Duplicate Prevention
# ---------------------------------------------------------------------------
def test_frame_indexing_duplicate_prevention_and_restart_persistence(temp_runtime) -> None:
    cfg, repo = temp_runtime
    session = repo.create_session(name="Persistence Test", mode="simulated")

    frame1, created1 = repo.insert_frame(
        session_id=session["id"],
        frame_index=0,
        timestamp="2026-12-02T12:00:00Z",
        image_path="fake/f0.jpg",
        checksum="abc123checksum",
        zone_name="Garage Driveway",
    )
    frame2, created2 = repo.insert_frame(
        session_id=session["id"],
        frame_index=0,
        timestamp="2026-12-02T12:00:00Z",
        image_path="fake/f0.jpg",
        checksum="abc123checksum",
        zone_name="Garage Driveway",
    )
    assert created1 is True
    assert created2 is False
    assert frame1["id"] == frame2["id"]

    # Store detection on frame
    dets = repo.insert_detections(
        frame1["id"],
        session["id"],
        [
            {
                "label": "truck",
                "category": "vehicle",
                "color_hint": "blue",
                "confidence": None,
                "bbox": [10, 20, 100, 80],
                "detector_model": "simulated_scene_fixture",
                "is_simulated": True,
                "timestamp": "2026-12-02T12:00:00Z",
                "zone_name": "Garage Driveway",
            }
        ],
    )
    assert len(dets) == 1

    # Simulate application restart by re-instantiating DatabaseManager & Repository
    db_reloaded = DatabaseManager(cfg.db_path)
    repo_reloaded = AeroGuardRepository(db_reloaded)
    frames_after = repo_reloaded.list_frames(search_text="12:00")
    assert len(frames_after) == 1
    assert frames_after[0]["frame_uid"] == frame1["frame_uid"]
    det_after = repo_reloaded.query_detections(category="vehicle", color_hint="blue")
    assert len(det_after) == 1


# ---------------------------------------------------------------------------
# 2. Telemetry Association, Missing Telemetry & Invalid CSV Handling
# ---------------------------------------------------------------------------
def test_telemetry_association_and_missing_telemetry(temp_runtime) -> None:
    _, repo = temp_runtime
    session = repo.create_session(name="Telemetry Test", mode="simulated")
    t_rows = generate_simulated_telemetry(
        session_id=session["id"],
        start_time=datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc),
        num_points=3,
        interval_sec=10.0,
    )
    inserted = repo.insert_telemetry_batch(t_rows)
    assert inserted == 3

    # Exact / near match within 30s
    matched = associate_telemetry("2026-12-02T12:00:08Z", t_rows, max_delta_sec=30.0)
    assert matched is not None
    assert matched["timestamp"] == "2026-12-02T12:00:10Z"

    # Missing telemetry outside tolerance
    unmatched = associate_telemetry("2026-12-02T13:30:00Z", t_rows, max_delta_sec=30.0)
    assert unmatched is None
    assert associate_telemetry("2026-12-02T12:00:00Z", [], max_delta_sec=30.0) is None


def test_invalid_csv_uploads(tmp_path: Path) -> None:
    # Missing required columns
    bad_cols = b"timestamp,drone_id,battery_pct\n2026-12-02T12:00:00Z,AG-1,90\n"
    res1 = load_telemetry_csv(bad_cols, session_id=1)
    assert res1.is_valid is False
    assert any("Missing required telemetry columns" in e for e in res1.errors)

    # Mixed valid + invalid rows (bad timestamp + out-of-range latitude)
    mixed_csv = (
        "timestamp,latitude,longitude,altitude_m,speed_mps,battery_pct\n"
        "not-a-timestamp,37.42,-122.08,18,4,88\n"
        "2026-12-02T12:00:00Z,199.0,-122.08,18,4,88\n"
        "2026-12-02T12:00:05Z,37.4221,-122.0841,18.5,3.2,87.5\n"
    ).encode("utf-8")
    res2 = load_telemetry_csv(mixed_csv, session_id=1)
    assert res2.is_valid is True
    assert res2.valid_rows == 1
    assert res2.skipped_rows == 2
    assert len(res2.warnings) == 2


# ---------------------------------------------------------------------------
# 3. Missing Video Handling & Real MP4 Extraction
# ---------------------------------------------------------------------------
def test_missing_video_handling(tmp_path: Path) -> None:
    with pytest.raises(VideoProcessingError):
        extract_frames_from_video(tmp_path / "does_not_exist.mp4", tmp_path / "out")


def test_sample_video_generation_and_extraction(temp_runtime) -> None:
    cfg, repo = temp_runtime
    vid_path, csv_path = generate_sample_video_and_csv(cfg.sample_dir, cfg.drone_id)
    assert vid_path.exists()
    assert csv_path.exists()

    val = load_telemetry_csv(csv_path, session_id=0, default_drone_id=cfg.drone_id)
    assert val.is_valid is True

    pipeline = MonitoringPipeline(repo, cfg)
    res = pipeline.process_video_file(
        video_path=vid_path,
        session_name="Sample MP4 Integration",
        sampling_interval_sec=1.0,
        start_timestamp="2026-12-02T00:01:00Z",
        telemetry_records=val.records,
        is_simulated=True,
    )
    assert res["frames_processed"] >= 5


# ---------------------------------------------------------------------------
# 4. All 5 Assessment Scenarios + Rule Evaluation + AI Assistant Retrieval
# ---------------------------------------------------------------------------
def test_assessment_scenario_1_blue_f150_garage_1200(temp_runtime) -> None:
    """Scenario 1: Blue Ford F150 fixture detected near garage at 12:00."""
    cfg, repo = temp_runtime
    pipeline = MonitoringPipeline(repo, cfg)
    res = pipeline.run_demo_scenario("garage_vehicle_1200")
    assert res["frames_processed"] == 4

    blue_vehicles = repo.query_detections(category="vehicle", color_hint="blue", zone_name="Garage Driveway", timestamp_query="12:00")
    assert len(blue_vehicles) >= 1
    assert blue_vehicles[0]["label"] == "truck"
    assert blue_vehicles[0]["confidence"] is None  # Never fabricated for simulated fixtures

    # Assistant answers grounded question about blue vehicles near garage
    agent = SecurityAssistantAgent(repo, cfg)
    ans = agent.ask("Show all blue vehicles detected near the garage.")
    assert len(ans.cited_frames) >= 1
    assert "Garage Driveway" in ans.answer
    assert "12:00" in ans.answer


def test_assessment_scenario_2_person_main_gate_0001_and_loitering(temp_runtime) -> None:
    """Scenario 2: Person detected near main gate at 00:01 triggers critical restricted-hours & loitering alerts."""
    cfg, repo = temp_runtime
    pipeline = MonitoringPipeline(repo, cfg)
    res = pipeline.run_demo_scenario("gate_loitering_0001")
    alerts = res["alerts_generated"]
    rule_codes = {a["rule_code"] for a in repo.list_alerts()}
    assert "RULE_RESTRICTED_HOURS_PERSON" in rule_codes
    assert "RULE_LOITERING_DURATION" in rule_codes
    assert len(alerts) >= 2

    # Investigation scaffold automatically created
    first_alert = repo.list_alerts()[0]
    inv = repo.get_investigation(first_alert["id"])
    assert inv is not None
    assert "Main Gate" in inv["ai_explanation"]
    assert inv["missing_information"] != ""

    # Assistant answers midnight gate question
    agent = SecurityAssistantAgent(repo, cfg)
    ans = agent.ask("Was any person detected near the main gate at midnight?")
    assert "Main Gate" in ans.answer
    assert "00:01" in ans.answer


def test_assessment_scenario_3_person_outside_restricted_hours(temp_runtime) -> None:
    """Scenario 3: Person detected at Main Gate at 12:01 (outside restricted hours) does NOT trigger restricted-hours alert."""
    cfg, repo = temp_runtime
    pipeline = MonitoringPipeline(repo, cfg)
    pipeline.run_demo_scenario("garage_vehicle_1200")  # Includes person at Main Gate @ 12:01:00Z

    alerts = repo.list_alerts()
    restricted_hour_alerts = [a for a in alerts if a["rule_code"] == "RULE_RESTRICTED_HOURS_PERSON"]
    assert len(restricted_hour_alerts) == 0
    persons = repo.query_detections(category="person", zone_name="Main Gate")
    assert len(persons) == 1


def test_assessment_scenario_4_and_5_restricted_zone_vehicle_and_repeated_category(temp_runtime) -> None:
    """Scenarios 4 & 5: Vehicle inside restricted zone + abnormal telemetry + repeated observations."""
    cfg, repo = temp_runtime
    pipeline = MonitoringPipeline(repo, cfg)
    pipeline.run_demo_scenario("full_assessment_patrol")

    alerts = repo.list_alerts()
    rule_codes = {a["rule_code"] for a in alerts}
    assert "RULE_RESTRICTED_ZONE_VEHICLE" in rule_codes
    assert "RULE_ABNORMAL_TELEMETRY" in rule_codes
    assert "RULE_REPEATED_OBSERVATION" in rule_codes

    # Duplicate re-evaluation of same frame+rule should not create duplicate alerts
    before_count = len(alerts)
    last_frame = repo.list_frames(limit=1)[0]
    dets = repo.get_detections_for_frame(last_frame["id"])
    tel = repo.get_telemetry_by_id(last_frame.get("telemetry_id"))
    ev = repo.list_events(limit=1)[0]
    zone_map = {z["zone_name"]: z for z in repo.list_zones()}
    pipeline.rule_engine.evaluate(last_frame["session_id"], last_frame, dets, tel, ev, zone_map)
    assert len(repo.list_alerts()) == before_count

    # Analytics & PDF export work cleanly with real stored records
    bundle = compute_analytics_bundle(repo)
    assert not bundle["frames_df"].empty
    pdf_bytes = generate_pdf_security_report(repo)
    assert pdf_bytes.startswith(b"%PDF")
