"""SQLite connection and initialization manager."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from src.database.schema import DEFAULT_RULES, SCHEMA_SQL
from src.utilities.config import PROPERTY_ZONES
from src.utilities.logger import get_logger

logger = get_logger(__name__)


def utc_now_iso() -> str:
    """Return current UTC ISO timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class DatabaseManager:
    """Manages SQLite connections, schema initialization, and seed defaults."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Provide a transactional SQLite connection with foreign keys and Row mapping."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create tables, indexes, default security rules, and default property zones."""
        now = utc_now_iso()
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)

            for rule in DEFAULT_RULES:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO security_rules (
                        rule_code, name, description, rule_type, target_category,
                        zone_name, start_hour, end_hour, min_duration_sec,
                        min_repeat_count, battery_threshold, severity, enabled, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rule["rule_code"],
                        rule["name"],
                        rule["description"],
                        rule["rule_type"],
                        rule["target_category"],
                        rule["zone_name"],
                        rule["start_hour"],
                        rule["end_hour"],
                        rule["min_duration_sec"],
                        rule["min_repeat_count"],
                        rule["battery_threshold"],
                        rule["severity"],
                        rule["enabled"],
                        now,
                    ),
                )

            for zone_name, meta in PROPERTY_ZONES.items():
                conn.execute(
                    """
                    INSERT OR IGNORE INTO restricted_zones (
                        zone_name, latitude, longitude, is_restricted,
                        enforce_restricted_hours, description, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        zone_name,
                        float(meta["lat"]),
                        float(meta["lon"]),
                        1 if meta["restricted"] else 0,
                        1 if meta["restricted_hours"] else 0,
                        meta["description"],
                        now,
                    ),
                )
        logger.debug("Database initialized at %s", self.db_path)
