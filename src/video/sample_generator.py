"""Synthetic aerial property scene generator for demo simulations and assessment fixtures."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd

from src.telemetry.simulator import format_iso, generate_simulated_telemetry
from src.video.processor import compute_image_checksum


@dataclass
class DemoFrameFixture:
    """Represents a generated simulated surveillance frame and its ground-truth fixture metadata."""

    frame_index: int
    timestamp: str
    zone_name: str
    image_path: str
    width: int
    height: int
    checksum: str
    scenario_note: str
    expected_objects: List[Dict[str, Any]] = field(default_factory=list)


DEMO_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "full_assessment_patrol": {
        "name": "Full Assessment Security Patrol (Day + Night + Perimeter)",
        "description": "Combines daytime garage pickup truck (12:00), midnight main gate loitering (00:01), and restricted perimeter breach.",
        "frame_count": 9,
    },
    "garage_vehicle_1200": {
        "name": "Daytime Garage Observation (Blue Pickup Truck @ 12:00)",
        "description": "Simulated drone pass over Garage Driveway at 12:00 detecting a blue pickup truck (Ford F150 fixture).",
        "frame_count": 4,
    },
    "gate_loitering_0001": {
        "name": "Midnight Main Gate Loitering (Person @ 00:01)",
        "description": "Simulated night patrol over Main Gate from 00:01:00 to 00:02:20 triggering restricted-hours & loitering alerts.",
        "frame_count": 5,
    },
    "perimeter_breach_telemetry": {
        "name": "Restricted Perimeter Vehicle + Low Battery Telemetry",
        "description": "Vehicle enters restricted Perimeter Fence zone while drone reports degraded GPS and low battery.",
        "frame_count": 4,
    },
}


def _draw_aerial_property_base(width: int, height: int, zone_name: str, is_night: bool) -> np.ndarray:
    """Render a crisp top-down/oblique drone property surveillance backdrop."""
    img = np.zeros((height, width, 3), dtype=np.uint8)

    # Terrain base (cool night-vision slate vs daytime asphalt/turf)
    if is_night:
        img[:, :] = (24, 29, 36)
        road_color = (38, 44, 54)
        grass_color = (22, 36, 30)
        building_color = (44, 52, 66)
        line_color = (76, 95, 118)
    else:
        img[:, :] = (54, 68, 56)
        road_color = (64, 68, 74)
        grass_color = (48, 80, 52)
        building_color = (96, 104, 114)
        line_color = (195, 200, 205)

    # Turf & driveway layout
    cv2.rectangle(img, (0, 0), (width, height), grass_color, -1)
    cv2.rectangle(img, (int(width * 0.14), int(height * 0.25)), (int(width * 0.88), int(height * 0.82)), road_color, -1)

    # Subtle grid texture
    for gx in range(0, width, 48):
        cv2.line(img, (gx, 0), (gx, height), (30, 38, 48) if is_night else (58, 72, 62), 1)
    for gy in range(0, height, 48):
        cv2.line(img, (0, gy), (width, gy), (30, 38, 48) if is_night else (58, 72, 62), 1)

    if zone_name == "Garage Driveway":
        # Garage building + apron stripes
        cv2.rectangle(img, (int(width * 0.08), int(height * 0.10)), (int(width * 0.45), int(height * 0.36)), building_color, -1)
        cv2.rectangle(img, (int(width * 0.08), int(height * 0.10)), (int(width * 0.45), int(height * 0.36)), line_color, 2)
        cv2.putText(img, "GARAGE BAY", (int(width * 0.12), int(height * 0.24)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, line_color, 1, cv2.LINE_AA)
    elif zone_name == "Main Gate":
        # Gate pillars and barrier arm
        cv2.rectangle(img, (int(width * 0.15), int(height * 0.32)), (int(width * 0.22), int(height * 0.46)), building_color, -1)
        cv2.rectangle(img, (int(width * 0.72), int(height * 0.32)), (int(width * 0.79), int(height * 0.46)), building_color, -1)
        cv2.line(img, (int(width * 0.22), int(height * 0.39)), (int(width * 0.72), int(height * 0.39)), (50, 70, 210), 4)
        cv2.putText(img, "MAIN GATE", (int(width * 0.41), int(height * 0.34)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, line_color, 1, cv2.LINE_AA)
    elif zone_name in ("Perimeter Fence", "Loading Bay"):
        # Restricted perimeter hash border
        cv2.rectangle(img, (int(width * 0.10), int(height * 0.18)), (int(width * 0.90), int(height * 0.88)), (40, 50, 175), 2)
        cv2.putText(img, f"RESTRICTED: {zone_name.upper()}", (int(width * 0.13), int(height * 0.23)), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (90, 120, 240), 1, cv2.LINE_AA)
    else:
        cv2.putText(img, zone_name.upper(), (int(width * 0.14), int(height * 0.20)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, line_color, 1, cv2.LINE_AA)

    return img


def _draw_truck(img: np.ndarray, cx: int, cy: int, color_bgr: Tuple[int, int, int]) -> Tuple[int, int, int, int]:
    """Draw a top-down pickup truck silhouette and return its bounding box."""
    w, h = 136, 66
    x1, y1 = cx - w // 2, cy - h // 2
    x2, y2 = cx + w // 2, cy + h // 2
    # Shadow
    cv2.rectangle(img, (x1 + 4, y1 + 5), (x2 + 4, y2 + 5), (18, 22, 26), -1)
    # Truck bed & cab
    cv2.rectangle(img, (x1, y1), (x2, y2), color_bgr, -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (220, 232, 245), 2)
    # Cab roof & windshield
    cab_x1 = x1 + int(w * 0.48)
    cab_x2 = x1 + int(w * 0.78)
    cv2.rectangle(img, (cab_x1, y1 + 6), (cab_x2, y2 - 6), (34, 42, 56), -1)
    # Truck bed inner recess
    cv2.rectangle(img, (x1 + 8, y1 + 8), (cab_x1 - 6, y2 - 8), (int(color_bgr[0] * 0.65), int(color_bgr[1] * 0.65), int(color_bgr[2] * 0.65)), -1)
    # Headlights
    cv2.circle(img, (x2 - 4, y1 + 12), 4, (200, 245, 255), -1)
    cv2.circle(img, (x2 - 4, y2 - 12), 4, (200, 245, 255), -1)
    return (x1, y1, x2, y2)


def _draw_person(img: np.ndarray, cx: int, cy: int, is_night: bool) -> Tuple[int, int, int, int]:
    """Draw an aerial/oblique person silhouette and return its bounding box."""
    x1, y1, x2, y2 = cx - 18, cy - 26, cx + 18, cy + 26
    # Ground shadow
    cv2.ellipse(img, (cx + 4, cy + 16), (14, 7), 0, 0, 360, (16, 20, 24), -1)
    # Jacket/torso
    jacket = (165, 180, 200) if is_night else (70, 125, 195)
    cv2.ellipse(img, (cx, cy + 2), (12, 16), 0, 0, 360, jacket, -1)
    # Head
    cv2.circle(img, (cx, cy - 12), 8, (190, 205, 220), -1)
    cv2.circle(img, (cx, cy - 12), 8, (50, 60, 75), 1)
    return (x1, y1, x2, y2)


def _overlay_drone_hud(img: np.ndarray, timestamp: str, zone_name: str, drone_id: str) -> None:
    """Draw clean drone HUD bar indicating simulated feed."""
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, 0), (w, 30), (10, 15, 25), -1)
    cv2.putText(
        img,
        f"SIMULATED DEMO FEED | {drone_id} | {zone_name} | {timestamp}",
        (12, 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (140, 220, 250),
        1,
        cv2.LINE_AA,
    )
    # Corner reticle marks
    c = (59, 130, 246)
    cv2.line(img, (w // 2 - 14, h // 2), (w // 2 + 14, h // 2), c, 1)
    cv2.line(img, (w // 2, h // 2 - 14), (w // 2, h // 2 + 14), c, 1)


def generate_demo_scenario_frames(
    output_dir: str | Path,
    scenario_key: str = "full_assessment_patrol",
    drone_id: str = "AG-DRONE-01",
    width: int = 640,
    height: int = 360,
) -> Tuple[List[DemoFrameFixture], List[Dict[str, Any]]]:
    """Generate simulated property surveillance frames + paired simulated telemetry."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    specs: List[Dict[str, Any]] = []
    if scenario_key == "garage_vehicle_1200":
        specs = [
            {"ts": "2026-12-02T11:59:30Z", "zone": "Courtyard", "night": False, "actor": None, "note": "Routine daytime patrol over courtyard"},
            {"ts": "2026-12-02T12:00:00Z", "zone": "Garage Driveway", "night": False, "actor": "blue_truck", "pos": (350, 205), "note": "Blue pickup truck (Ford F150 fixture) spotted near garage at 12:00"},
            {"ts": "2026-12-02T12:00:20Z", "zone": "Garage Driveway", "night": False, "actor": "blue_truck", "pos": (370, 205), "note": "Blue pickup truck stationary in garage driveway"},
            {"ts": "2026-12-02T12:01:00Z", "zone": "Main Gate", "night": False, "actor": "person", "pos": (320, 220), "note": "Person near main gate during daytime hours (outside restricted hours)"},
        ]
    elif scenario_key == "gate_loitering_0001":
        specs = [
            {"ts": "2026-12-02T00:00:40Z", "zone": "Courtyard", "night": True, "actor": None, "note": "Night patrol baseline sweep"},
            {"ts": "2026-12-02T00:01:00Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (290, 215), "note": "Person detected near Main Gate at 00:01 (restricted hours)"},
            {"ts": "2026-12-02T00:01:35Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (308, 222), "note": "Person still present near Main Gate"},
            {"ts": "2026-12-02T00:02:15Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (315, 218), "note": "Person remains at Main Gate beyond 60s loitering threshold"},
            {"ts": "2026-12-02T00:02:50Z", "zone": "Perimeter Fence", "night": True, "actor": None, "note": "Post-event perimeter check clear"},
        ]
    elif scenario_key == "perimeter_breach_telemetry":
        specs = [
            {"ts": "2026-12-02T14:14:30Z", "zone": "Perimeter Fence", "night": False, "actor": None, "note": "Perimeter patrol clear"},
            {"ts": "2026-12-02T14:15:00Z", "zone": "Perimeter Fence", "night": False, "actor": "blue_truck", "pos": (335, 210), "note": "Vehicle entered restricted Perimeter Fence zone"},
            {"ts": "2026-12-02T14:15:25Z", "zone": "Perimeter Fence", "night": False, "actor": "blue_truck", "pos": (385, 215), "note": "Vehicle moving along restricted perimeter"},
            {"ts": "2026-12-02T14:16:00Z", "zone": "Loading Bay", "night": False, "actor": None, "note": "Low battery + degraded GPS return-to-dock event", "abnormal_telemetry": True},
        ]
    else:
        # Full assessment patrol covering all key scenarios
        specs = [
            {"ts": "2026-12-02T00:01:00Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (295, 215), "note": "Person detected near Main Gate at 00:01 during restricted hours"},
            {"ts": "2026-12-02T00:01:40Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (312, 222), "note": "Person remains near Main Gate"},
            {"ts": "2026-12-02T00:02:20Z", "zone": "Main Gate", "night": True, "actor": "person", "pos": (320, 218), "note": "Loitering duration threshold exceeded near Main Gate"},
            {"ts": "2026-12-02T11:59:30Z", "zone": "Courtyard", "night": False, "actor": None, "note": "Midday courtyard sweep clear"},
            {"ts": "2026-12-02T12:00:00Z", "zone": "Garage Driveway", "night": False, "actor": "blue_truck", "pos": (345, 205), "note": "Blue pickup truck (Ford F150 fixture) spotted near Garage at 12:00"},
            {"ts": "2026-12-02T12:00:30Z", "zone": "Garage Driveway", "night": False, "actor": "blue_truck", "pos": (368, 205), "note": "Blue pickup truck observed again at Garage Driveway"},
            {"ts": "2026-12-02T14:10:00Z", "zone": "Main Gate", "night": False, "actor": "person", "pos": (310, 225), "note": "Person at Main Gate outside restricted hours (normal daytime)"},
            {"ts": "2026-12-02T14:15:00Z", "zone": "Perimeter Fence", "night": False, "actor": "blue_truck", "pos": (350, 215), "note": "Vehicle detected inside restricted Perimeter Fence zone"},
            {"ts": "2026-12-02T14:16:00Z", "zone": "Loading Bay", "night": False, "actor": None, "note": "Telemetry low battery + GPS degraded warning", "abnormal_telemetry": True},
        ]

    fixtures: List[DemoFrameFixture] = []
    telemetry_rows: List[Dict[str, Any]] = []

    for idx, spec in enumerate(specs):
        img = _draw_aerial_property_base(width, height, spec["zone"], spec["night"])
        expected: List[Dict[str, Any]] = []

        actor = spec.get("actor")
        if actor == "blue_truck":
            cx, cy = spec["pos"]
            # Blue BGR: (195, 110, 35) -> distinctly blue in HSV
            bbox = _draw_truck(img, cx, cy, color_bgr=(195, 110, 35))
            expected.append(
                {
                    "label": "truck",
                    "category": "vehicle",
                    "color_hint": "blue",
                    "bbox": bbox,
                    "confidence": None,
                    "note": "Simulated Ford F150-style blue pickup fixture",
                }
            )
        elif actor == "person":
            cx, cy = spec["pos"]
            bbox = _draw_person(img, cx, cy, is_night=spec["night"])
            expected.append(
                {
                    "label": "person",
                    "category": "person",
                    "color_hint": "unknown",
                    "bbox": bbox,
                    "confidence": None,
                    "note": "Simulated pedestrian fixture",
                }
            )

        _overlay_drone_hud(img, spec["ts"], spec["zone"], drone_id)

        fname = f"{scenario_key}_frame_{idx:03d}.jpg"
        fpath = out_dir / fname
        cv2.imwrite(str(fpath), img, [int(cv2.IMWRITE_JPEG_QUALITY), 94])

        fixtures.append(
            DemoFrameFixture(
                frame_index=idx,
                timestamp=spec["ts"],
                zone_name=spec["zone"],
                image_path=str(fpath),
                width=width,
                height=height,
                checksum=compute_image_checksum(img),
                scenario_note=spec["note"],
                expected_objects=expected,
            )
        )

        # Build aligned simulated telemetry point
        base_dt = datetime.strptime(spec["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        t_pt = generate_simulated_telemetry(
            session_id=0,
            start_time=base_dt,
            num_points=1,
            interval_sec=1.0,
            drone_id=drone_id,
            zone_sequence=[spec["zone"]],
            start_battery_pct=91.0 - idx * 3.5,
            include_abnormal_tail=bool(spec.get("abnormal_telemetry")),
        )[0]
        if spec.get("abnormal_telemetry"):
            t_pt["battery_pct"] = 15.0
            t_pt["gps_status"] = "DEGRADED"
            t_pt["flight_status"] = "RTL_LOW_BATTERY"
        telemetry_rows.append(t_pt)

    return fixtures, telemetry_rows


def generate_sample_video_and_csv(sample_dir: str | Path, drone_id: str = "AG-DRONE-01") -> Tuple[Path, Path]:
    """Create a real playable sample MP4 video and matching telemetry CSV inside data/sample/."""
    s_dir = Path(sample_dir)
    s_dir.mkdir(parents=True, exist_ok=True)
    frames_tmp = s_dir / "_tmp_sample_frames"
    fixtures, telemetry = generate_demo_scenario_frames(
        output_dir=frames_tmp,
        scenario_key="full_assessment_patrol",
        drone_id=drone_id,
    )

    video_path = s_dir / "sample_property_patrol.mp4"
    csv_path = s_dir / "sample_patrol_telemetry.csv"

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(video_path), fourcc, 1.0, (640, 360))
    for fix in fixtures:
        frame = cv2.imread(fix.image_path)
        if frame is not None:
            writer.write(frame)
    writer.release()

    df = pd.DataFrame(telemetry).drop(columns=["session_id"])
    df.to_csv(csv_path, index=False)

    # Clean up temp images used only to stitch the sample mp4
    for p in frames_tmp.glob("*.jpg"):
        p.unlink(missing_ok=True)
    if frames_tmp.exists():
        frames_tmp.rmdir()

    return video_path, csv_path
