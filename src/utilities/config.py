"""Centralized configuration management for AeroGuard Intelligence."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


PROPERTY_ZONES: Dict[str, Dict[str, Any]] = {
    "Main Gate": {
        "lat": 37.4221,
        "lon": -122.0841,
        "restricted": False,
        "restricted_hours": True,
        "description": "Primary property vehicle and pedestrian entry gate",
    },
    "Garage Driveway": {
        "lat": 37.4224,
        "lon": -122.0837,
        "restricted": False,
        "restricted_hours": True,
        "description": "North residential/facility garage apron and driveway",
    },
    "Perimeter Fence": {
        "lat": 37.4228,
        "lon": -122.0846,
        "restricted": True,
        "restricted_hours": True,
        "description": "High-security east/north perimeter exclusion zone",
    },
    "Loading Bay": {
        "lat": 37.4218,
        "lon": -122.0834,
        "restricted": True,
        "restricted_hours": True,
        "description": "Restricted service and equipment loading dock",
    },
    "Courtyard": {
        "lat": 37.4222,
        "lon": -122.0840,
        "restricted": False,
        "restricted_hours": True,
        "description": "Central interior property courtyard",
    },
}


def _env_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class AppConfig:
    """Runtime configuration loaded from environment variables and defaults."""

    project_root: Path = PROJECT_ROOT
    db_path: Path = field(default_factory=lambda: PROJECT_ROOT / os.getenv("AEROGUARD_DB_PATH", "data/processed/aeroguard.db"))
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / os.getenv("AEROGUARD_DATA_DIR", "data"))
    demo_mode: bool = field(default_factory=lambda: _env_bool("AEROGUARD_DEMO_MODE", True))

    drone_id: str = field(default_factory=lambda: os.getenv("AEROGUARD_DRONE_ID", "AG-DRONE-01"))
    default_sampling_interval: float = field(default_factory=lambda: float(os.getenv("AEROGUARD_DEFAULT_SAMPLING_INTERVAL", "1.0")))
    restricted_start_hour: int = field(default_factory=lambda: int(os.getenv("AEROGUARD_RESTRICTED_START_HOUR", "22")))
    restricted_end_hour: int = field(default_factory=lambda: int(os.getenv("AEROGUARD_RESTRICTED_END_HOUR", "5")))
    loitering_threshold_sec: int = field(default_factory=lambda: int(os.getenv("AEROGUARD_LOITERING_THRESHOLD_SEC", "60")))
    battery_low_threshold: float = field(default_factory=lambda: float(os.getenv("AEROGUARD_BATTERY_LOW_THRESHOLD", "20.0")))

    detector_backend: str = field(default_factory=lambda: os.getenv("AEROGUARD_DETECTOR_BACKEND", "auto"))
    yolo_model: str = field(default_factory=lambda: os.getenv("AEROGUARD_YOLO_MODEL", "yolov8n.pt"))
    yolo_confidence: float = field(default_factory=lambda: float(os.getenv("AEROGUARD_YOLO_CONFIDENCE", "0.35")))
    enable_vlm_captioning: bool = field(default_factory=lambda: _env_bool("AEROGUARD_ENABLE_VLM_CAPTIONING", False))
    vlm_model: str = field(default_factory=lambda: os.getenv("AEROGUARD_VLM_MODEL", "Salesforce/blip-image-captioning-base"))

    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.0-flash"))

    @property
    def sample_dir(self) -> Path:
        return self.data_dir / "sample"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def frames_dir(self) -> Path:
        return self.processed_dir / "frames"

    @property
    def exports_dir(self) -> Path:
        return self.processed_dir / "exports"

    @property
    def has_openai_key(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY", "").strip())

    @property
    def has_google_key(self) -> bool:
        return bool(os.getenv("GOOGLE_API_KEY", "").strip())

    @property
    def active_llm_provider(self) -> str:
        if self.has_openai_key:
            return "openai"
        if self.has_google_key:
            return "google"
        return "sqlite_fallback"

    def ensure_directories(self) -> None:
        """Create required runtime directories if they do not exist."""
        for directory in (
            self.data_dir,
            self.sample_dir,
            self.processed_dir,
            self.frames_dir,
            self.exports_dir,
            self.db_path.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def get_config() -> AppConfig:
    """Return an initialized AppConfig with directories ensured."""
    cfg = AppConfig()
    cfg.ensure_directories()
    return cfg
