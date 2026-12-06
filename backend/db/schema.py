from __future__ import annotations

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'operator',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS furnace_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_code TEXT NOT NULL UNIQUE,
    furnace_lane TEXT NOT NULL,
    target_celsius REAL NOT NULL,
    actual_peak_celsius REAL,
    draw_speed_mm_min REAL NOT NULL DEFAULT 12.0,
    batch_source TEXT NOT NULL DEFAULT 'production',
    batch_status TEXT NOT NULL DEFAULT 'draft',
    maint_plate_on INTEGER NOT NULL DEFAULT 0,
    opened_at TEXT,
    closed_at TEXT,
    operator_id INTEGER,
    notes TEXT,
    FOREIGN KEY (operator_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS anneal_curves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    segment_no INTEGER NOT NULL,
    hold_minutes INTEGER NOT NULL,
    setpoint_celsius REAL NOT NULL,
    cool_rate_c_per_min REAL NOT NULL,
    segment_status TEXT NOT NULL DEFAULT 'pending',
  fan_feedback_ok INTEGER NOT NULL DEFAULT 1,
    logged_to_kiln INTEGER NOT NULL DEFAULT 0,
    UNIQUE(run_id, segment_no),
    FOREIGN KEY (run_id) REFERENCES furnace_runs(id)
);

CREATE TABLE IF NOT EXISTS wall_gauges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sample_tube_no TEXT NOT NULL,
    kiln_slot_code TEXT NOT NULL,
    measured_mm REAL,
    gauge_reading_ok INTEGER NOT NULL DEFAULT 1,
    sample_returned INTEGER NOT NULL DEFAULT 0,
    inspected_at TEXT,
    inspector_id INTEGER,
    remark TEXT,
    FOREIGN KEY (inspector_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS kiln_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_code TEXT NOT NULL UNIQUE,
    zone TEXT NOT NULL,
    capacity_tubes INTEGER NOT NULL DEFAULT 120,
    occupied_count INTEGER NOT NULL DEFAULT 0,
    cooling_lane INTEGER NOT NULL DEFAULT 0,
    lock_token TEXT,
    lock_owner TEXT,
    lock_expires_at TEXT
);

CREATE TABLE IF NOT EXISTS ship_lots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_code TEXT NOT NULL UNIQUE,
    run_id INTEGER,
    slot_id INTEGER,
    in_tube_count INTEGER NOT NULL,
    out_tube_count INTEGER,
    stress_checked INTEGER NOT NULL DEFAULT 0,
    stamp_applied INTEGER NOT NULL DEFAULT 0,
    trial_batch INTEGER NOT NULL DEFAULT 0,
    retail_tag TEXT NOT NULL DEFAULT 'hold',
    retail_tag_shadow TEXT,
    pending_release INTEGER NOT NULL DEFAULT 0,
    ship_status TEXT NOT NULL DEFAULT 'in_kiln',
    wrong_ship_flag INTEGER NOT NULL DEFAULT 0,
    disposition TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES furnace_runs(id),
    FOREIGN KEY (slot_id) REFERENCES kiln_slots(id)
);

CREATE TABLE IF NOT EXISTS joint_releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    kiln_slot_code TEXT NOT NULL,
    released_by_id INTEGER,
    released_by_name TEXT NOT NULL,
    released_at TEXT NOT NULL,
    remark TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (lot_id) REFERENCES ship_lots(id),
    FOREIGN KEY (released_by_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS tag_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    from_tag TEXT,
    to_tag TEXT,
    actor_id INTEGER,
    actor_name TEXT NOT NULL DEFAULT '',
    release_id INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (lot_id) REFERENCES ship_lots(id),
    FOREIGN KEY (release_id) REFERENCES joint_releases(id)
);

CREATE TABLE IF NOT EXISTS stress_stamps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    stress_mpa REAL,
    prefill_blocked INTEGER NOT NULL DEFAULT 1,
    stamped_at TEXT,
    stamper_id INTEGER,
    FOREIGN KEY (lot_id) REFERENCES ship_lots(id),
    FOREIGN KEY (stamper_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS maint_plates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_code TEXT NOT NULL UNIQUE,
    furnace_lane TEXT NOT NULL,
    reason TEXT NOT NULL,
    placed_at TEXT NOT NULL,
    lifted_at TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS mutex_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_key TEXT NOT NULL,
    winner TEXT NOT NULL,
    loser TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shadow_holds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    hold_reason TEXT NOT NULL,
    qty_tubes INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (lot_id) REFERENCES ship_lots(id)
);
"""

TABLE_NAMES = [
    "users",
    "furnace_runs",
    "anneal_curves",
    "wall_gauges",
    "kiln_slots",
    "ship_lots",
    "stress_stamps",
    "joint_releases",
    "tag_audit",
    "maint_plates",
    "mutex_events",
    "shadow_holds",
]