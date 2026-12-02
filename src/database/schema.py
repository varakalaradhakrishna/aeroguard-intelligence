"""SQLite schema, indexes, and default security rules for AeroGuard Intelligence."""

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS monitoring_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_uid TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'simulated',
    status TEXT NOT NULL DEFAULT 'active',
    drone_id TEXT NOT NULL DEFAULT 'AG-DRONE-01',
    started_at TEXT NOT NULL,
    ended_at TEXT,
    frames_processed INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS video_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_uid TEXT NOT NULL UNIQUE,
    session_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'simulated',
    duration_sec REAL DEFAULT 0.0,
    fps REAL DEFAULT 0.0,
    width INTEGER DEFAULT 0,
    height INTEGER DEFAULT 0,
    total_frames INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    drone_id TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    altitude_m REAL NOT NULL,
    speed_mps REAL NOT NULL,
    battery_pct REAL NOT NULL,
    gps_status TEXT NOT NULL DEFAULT 'OK',
    flight_status TEXT NOT NULL DEFAULT 'PATROL',
    camera_status TEXT NOT NULL DEFAULT 'ACTIVE',
    zone_name TEXT NOT NULL DEFAULT 'Unknown',
    is_simulated INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
    UNIQUE(session_id, drone_id, timestamp)
);

CREATE TABLE IF NOT EXISTS frames (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_uid TEXT NOT NULL UNIQUE,
    session_id INTEGER NOT NULL,
    video_source_id INTEGER,
    frame_index INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    image_path TEXT NOT NULL,
    annotated_path TEXT DEFAULT '',
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    checksum TEXT NOT NULL,
    processing_ms REAL NOT NULL DEFAULT 0.0,
    ai_caption TEXT DEFAULT '',
    caption_model TEXT DEFAULT 'not_loaded',
    zone_name TEXT DEFAULT 'Unknown',
    telemetry_id INTEGER,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (video_source_id) REFERENCES video_sources(id) ON DELETE SET NULL,
    FOREIGN KEY (telemetry_id) REFERENCES telemetry(id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_frames_source_index_unique
ON frames(session_id, video_source_id, frame_index)
WHERE video_source_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS detected_objects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    detection_uid TEXT NOT NULL UNIQUE,
    frame_id INTEGER NOT NULL,
    session_id INTEGER NOT NULL,
    label TEXT NOT NULL,
    category TEXT NOT NULL,
    color_hint TEXT DEFAULT 'unknown',
    confidence REAL,
    bbox_x1 INTEGER NOT NULL,
    bbox_y1 INTEGER NOT NULL,
    bbox_x2 INTEGER NOT NULL,
    bbox_y2 INTEGER NOT NULL,
    zone_name TEXT NOT NULL DEFAULT 'Unknown',
    detector_model TEXT NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 0,
    timestamp TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (frame_id) REFERENCES frames(id) ON DELETE CASCADE,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS security_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    target_category TEXT NOT NULL DEFAULT 'any',
    zone_name TEXT NOT NULL DEFAULT 'any',
    start_hour INTEGER DEFAULT 22,
    end_hour INTEGER DEFAULT 5,
    min_duration_sec INTEGER DEFAULT 60,
    min_repeat_count INTEGER DEFAULT 3,
    battery_threshold REAL DEFAULT 20.0,
    severity TEXT NOT NULL DEFAULT 'warning',
    enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS restricted_zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_name TEXT NOT NULL UNIQUE,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    is_restricted INTEGER NOT NULL DEFAULT 0,
    enforce_restricted_hours INTEGER NOT NULL DEFAULT 1,
    description TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_uid TEXT NOT NULL UNIQUE,
    session_id INTEGER NOT NULL,
    frame_id INTEGER NOT NULL,
    telemetry_id INTEGER,
    timestamp TEXT NOT NULL,
    event_category TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'info',
    zone_name TEXT NOT NULL DEFAULT 'Unknown',
    summary TEXT NOT NULL,
    context_details TEXT NOT NULL,
    unknowns TEXT NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (frame_id) REFERENCES frames(id) ON DELETE CASCADE,
    FOREIGN KEY (telemetry_id) REFERENCES telemetry(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_uid TEXT NOT NULL UNIQUE,
    session_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,
    frame_id INTEGER NOT NULL,
    telemetry_id INTEGER,
    rule_id INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    severity TEXT NOT NULL,
    event_category TEXT NOT NULL,
    zone_name TEXT NOT NULL,
    title TEXT NOT NULL,
    reason TEXT NOT NULL,
    detection_evidence TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    acknowledged_by TEXT DEFAULT '',
    acknowledged_at TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES security_events(id) ON DELETE CASCADE,
    FOREIGN KEY (frame_id) REFERENCES frames(id) ON DELETE CASCADE,
    FOREIGN KEY (telemetry_id) REFERENCES telemetry(id) ON DELETE SET NULL,
    FOREIGN KEY (rule_id) REFERENCES security_rules(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS investigations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id INTEGER NOT NULL UNIQUE,
    incident_summary TEXT NOT NULL,
    timeline_json TEXT NOT NULL DEFAULT '[]',
    triggered_rules_json TEXT NOT NULL DEFAULT '[]',
    ai_explanation TEXT NOT NULL,
    missing_information TEXT NOT NULL,
    recommended_steps TEXT NOT NULL,
    analyst_notes TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (alert_id) REFERENCES alerts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    action_type TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'system',
    message TEXT NOT NULL,
    related_uid TEXT DEFAULT ''
);

-- Required Search & Filtering Indexes
CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp);
CREATE INDEX IF NOT EXISTS idx_frames_session ON frames(session_id);
CREATE INDEX IF NOT EXISTS idx_detections_category ON detected_objects(category);
CREATE INDEX IF NOT EXISTS idx_detections_session ON detected_objects(session_id);
CREATE INDEX IF NOT EXISTS idx_detections_timestamp ON detected_objects(timestamp);
CREATE INDEX IF NOT EXISTS idx_detections_frame ON detected_objects(frame_id);
CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry(timestamp);
CREATE INDEX IF NOT EXISTS idx_telemetry_session ON telemetry(session_id);
CREATE INDEX IF NOT EXISTS idx_events_category ON security_events(event_category);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON security_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);
CREATE INDEX IF NOT EXISTS idx_alerts_category ON alerts(event_category);
CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
"""

DEFAULT_RULES = [
    {
        "rule_code": "RULE_RESTRICTED_HOURS_PERSON",
        "name": "Person Near Gate / Monitored Zone During Restricted Hours",
        "description": "Triggers when a person is observed in a monitored zone (e.g., Main Gate) during configured night/restricted hours.",
        "rule_type": "restricted_hours_person",
        "target_category": "person",
        "zone_name": "any",
        "start_hour": 22,
        "end_hour": 5,
        "min_duration_sec": 0,
        "min_repeat_count": 1,
        "battery_threshold": 20.0,
        "severity": "critical",
        "enabled": 1,
    },
    {
        "rule_code": "RULE_LOITERING_DURATION",
        "name": "Extended Presence / Loitering Beyond Threshold",
        "description": "Triggers when a person remains detected within the same monitored zone across observations exceeding the configured duration threshold.",
        "rule_type": "loitering_duration",
        "target_category": "person",
        "zone_name": "any",
        "start_hour": 0,
        "end_hour": 24,
        "min_duration_sec": 60,
        "min_repeat_count": 2,
        "battery_threshold": 20.0,
        "severity": "warning",
        "enabled": 1,
    },
    {
        "rule_code": "RULE_RESTRICTED_ZONE_VEHICLE",
        "name": "Vehicle Entry Inside Restricted Zone",
        "description": "Triggers when a vehicle (car, truck, motorcycle, bus) is detected inside a zone configured as restricted.",
        "rule_type": "restricted_zone_vehicle",
        "target_category": "vehicle",
        "zone_name": "restricted",
        "start_hour": 0,
        "end_hour": 24,
        "min_duration_sec": 0,
        "min_repeat_count": 1,
        "battery_threshold": 20.0,
        "severity": "critical",
        "enabled": 1,
    },
    {
        "rule_code": "RULE_REPEATED_OBSERVATION",
        "name": "Repeated Object Category Observation",
        "description": "Triggers when the same object category is repeatedly observed in the same zone within a monitoring session.",
        "rule_type": "repeated_observation",
        "target_category": "any",
        "zone_name": "any",
        "start_hour": 0,
        "end_hour": 24,
        "min_duration_sec": 300,
        "min_repeat_count": 3,
        "battery_threshold": 20.0,
        "severity": "info",
        "enabled": 1,
    },
    {
        "rule_code": "RULE_ABNORMAL_TELEMETRY",
        "name": "Abnormal Drone Telemetry Condition",
        "description": "Triggers when drone telemetry reports low battery, degraded/lost GPS, or emergency flight status.",
        "rule_type": "abnormal_telemetry",
        "target_category": "telemetry",
        "zone_name": "any",
        "start_hour": 0,
        "end_hour": 24,
        "min_duration_sec": 0,
        "min_repeat_count": 1,
        "battery_threshold": 20.0,
        "severity": "warning",
        "enabled": 1,
    },
]
