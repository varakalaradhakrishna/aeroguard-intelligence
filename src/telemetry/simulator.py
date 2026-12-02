"""Simulated drone telemetry generator, CSV validator, and timestamp associator."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import pandas as pd

from src.utilities.config import PROPERTY_ZONES
from src.utilities.logger import get_logger

logger = get_logger(__name__)

REQUIRED_TELEMETRY_COLUMNS = {
    "timestamp",
    "latitude",
    "longitude",
    "altitude_m",
    "speed_mps",
    "battery_pct",
}


@dataclass
class TelemetryValidationResult:
    """Result of parsing and validating uploaded telemetry CSV data."""

    records: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    total_rows: int = 0
    valid_rows: int = 0
    skipped_rows: int = 0

    @property
    def is_valid(self) -> bool:
        return len(self.records) > 0 and len(self.errors) == 0


def parse_timestamp(ts_value: str) -> Optional[datetime]:
    """Parse ISO-8601 or common datetime strings into timezone-aware UTC datetime."""
    if not ts_value or not isinstance(ts_value, str):
        return None
    cleaned = ts_value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(ts_value.strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def format_iso(dt: datetime) -> str:
    """Format datetime cleanly as UTC ISO string."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_simulated_telemetry(
    session_id: int,
    start_time: Optional[datetime] = None,
    num_points: int = 20,
    interval_sec: float = 5.0,
    drone_id: str = "AG-DRONE-01",
    zone_sequence: Optional[Sequence[str]] = None,
    start_battery_pct: float = 92.0,
    battery_drop_per_step: float = 0.35,
    include_abnormal_tail: bool = False,
) -> List[Dict[str, Any]]:
    """Generate realistic simulated patrol telemetry (explicitly marked is_simulated=True)."""
    base_time = start_time or datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc)
    if base_time.tzinfo is None:
        base_time = base_time.replace(tzinfo=timezone.utc)

    zones = list(zone_sequence) if zone_sequence else list(PROPERTY_ZONES.keys())
    records: List[Dict[str, Any]] = []

    for i in range(num_points):
        ts = base_time + timedelta(seconds=i * interval_sec)
        zone_name = zones[i % len(zones)]
        zone_meta = PROPERTY_ZONES.get(zone_name, PROPERTY_ZONES["Main Gate"])

        # Smooth patrol offset around zone center
        angle = i * 0.45
        lat = round(float(zone_meta["lat"]) + 0.00012 * math.sin(angle), 6)
        lon = round(float(zone_meta["lon"]) + 0.00012 * math.cos(angle), 6)
        altitude = round(18.0 + 3.0 * math.sin(i * 0.3), 2)
        speed = round(3.8 + 1.4 * abs(math.cos(i * 0.5)), 2)
        battery = round(max(5.0, start_battery_pct - i * battery_drop_per_step), 1)
        gps_status = "OK"
        flight_status = "PATROL" if speed > 1.0 else "HOVER"

        if include_abnormal_tail and i >= num_points - 2:
            battery = 16.5 if i == num_points - 2 else 14.0
            gps_status = "DEGRADED"
            flight_status = "RTL_LOW_BATTERY"

        records.append(
            {
                "session_id": session_id,
                "timestamp": format_iso(ts),
                "drone_id": drone_id,
                "latitude": lat,
                "longitude": lon,
                "altitude_m": altitude,
                "speed_mps": speed,
                "battery_pct": battery,
                "gps_status": gps_status,
                "flight_status": flight_status,
                "camera_status": "ACTIVE",
                "zone_name": zone_name,
                "is_simulated": True,
            }
        )
    return records


def load_telemetry_csv(
    csv_source: Union[str, Path, bytes, StringIO],
    session_id: int,
    default_drone_id: str = "AG-DRONE-01",
    mark_simulated: bool = True,
) -> TelemetryValidationResult:
    """Parse and validate an uploaded or local telemetry CSV file."""
    result = TelemetryValidationResult()
    try:
        if isinstance(csv_source, bytes):
            df = pd.read_csv(StringIO(csv_source.decode("utf-8-sig")))
        elif isinstance(csv_source, StringIO):
            df = pd.read_csv(csv_source)
        else:
            path = Path(csv_source)
            if not path.exists():
                result.errors.append(f"Telemetry file not found: {path}")
                return result
            df = pd.read_csv(path)
    except Exception as exc:
        result.errors.append(f"Could not parse telemetry CSV: {exc}")
        return result

    if df.empty:
        result.errors.append("Telemetry CSV contains no rows.")
        return result

    df.columns = [str(c).strip().lower() for c in df.columns]
    missing_cols = sorted(REQUIRED_TELEMETRY_COLUMNS - set(df.columns))
    if missing_cols:
        result.errors.append(f"Missing required telemetry columns: {', '.join(missing_cols)}")
        return result

    result.total_rows = len(df)
    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-indexed header + row
        ts_raw = str(row.get("timestamp", "")).strip()
        parsed_dt = parse_timestamp(ts_raw)
        if parsed_dt is None:
            result.skipped_rows += 1
            result.warnings.append(f"Row {row_num}: invalid timestamp '{ts_raw}' (skipped).")
            continue

        try:
            lat = float(row["latitude"])
            lon = float(row["longitude"])
            alt = float(row["altitude_m"])
            spd = float(row["speed_mps"])
            bat = float(row["battery_pct"])
        except (TypeError, ValueError):
            result.skipped_rows += 1
            result.warnings.append(f"Row {row_num}: non-numeric coordinate/flight/battery value (skipped).")
            continue

        if any(math.isnan(v) for v in (lat, lon, alt, spd, bat)):
            result.skipped_rows += 1
            result.warnings.append(f"Row {row_num}: missing numeric telemetry value (NaN) (skipped).")
            continue

        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            result.skipped_rows += 1
            result.warnings.append(f"Row {row_num}: out-of-range GPS coordinates ({lat}, {lon}) (skipped).")
            continue

        if not (0.0 <= bat <= 100.0):
            result.warnings.append(f"Row {row_num}: battery_pct {bat} clamped to [0, 100].")
            bat = max(0.0, min(100.0, bat))

        drone_id = str(row.get("drone_id") or default_drone_id).strip() or default_drone_id
        gps_status = str(row.get("gps_status") or "OK").strip() or "OK"
        flight_status = str(row.get("flight_status") or "PATROL").strip() or "PATROL"
        camera_status = str(row.get("camera_status") or "ACTIVE").strip() or "ACTIVE"
        zone_name = str(row.get("zone_name") or "").strip()
        if not zone_name or zone_name.lower() == "nan":
            zone_name = infer_zone_from_coordinates(lat, lon)

        result.records.append(
            {
                "session_id": session_id,
                "timestamp": format_iso(parsed_dt),
                "drone_id": drone_id,
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "altitude_m": round(alt, 2),
                "speed_mps": round(spd, 2),
                "battery_pct": round(bat, 1),
                "gps_status": gps_status,
                "flight_status": flight_status,
                "camera_status": camera_status,
                "zone_name": zone_name,
                "is_simulated": mark_simulated,
            }
        )

    result.valid_rows = len(result.records)
    if result.valid_rows == 0 and not result.errors:
        result.errors.append("No valid telemetry rows remained after validation.")
    return result


def infer_zone_from_coordinates(latitude: float, longitude: float) -> str:
    """Match GPS coordinates to the nearest configured property zone."""
    best_zone = "Unknown"
    best_dist = float("inf")
    for zone_name, meta in PROPERTY_ZONES.items():
        d_lat = latitude - float(meta["lat"])
        d_lon = longitude - float(meta["lon"])
        dist = d_lat * d_lat + d_lon * d_lon
        if dist < best_dist:
            best_dist = dist
            best_zone = zone_name
    return best_zone if best_dist < 0.001 else "Off-Property"


def associate_telemetry(
    frame_timestamp: str,
    telemetry_records: Sequence[Dict[str, Any]],
    max_delta_sec: float = 30.0,
) -> Optional[Dict[str, Any]]:
    """Find the nearest telemetry record within max_delta_sec of frame_timestamp."""
    if not telemetry_records:
        return None
    target_dt = parse_timestamp(frame_timestamp)
    if target_dt is None:
        return None

    best_rec: Optional[Dict[str, Any]] = None
    best_delta = float("inf")
    for rec in telemetry_records:
        rec_dt = parse_timestamp(str(rec.get("timestamp", "")))
        if rec_dt is None:
            continue
        delta = abs((target_dt - rec_dt).total_seconds())
        if delta < best_delta:
            best_delta = delta
            best_rec = rec

    if best_rec is not None and best_delta <= max_delta_sec:
        return best_rec
    return None


def telemetry_to_dataframe(records: Sequence[Dict[str, Any]]) -> pd.DataFrame:
    """Convert telemetry dicts to a DataFrame with clear simulation labeling."""
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    if "is_simulated" in df.columns:
        df["source_label"] = df["is_simulated"].map(lambda v: "Simulated" if bool(v) else "Uploaded CSV")
    return df
