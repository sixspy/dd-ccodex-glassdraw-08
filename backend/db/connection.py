from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Iterator

from backend.config import DB_PATH, SEED_PATH
from backend.db.schema import SCHEMA_SQL

UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime(UTC_FMT)


def _hash_password(raw: str) -> str:
    return hashlib.sha256(f"glassdraw::{raw}".encode("utf-8")).hexdigest()


def get_connection() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db_session() -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(force_seed: bool = False) -> None:
    with db_session() as conn:
        conn.executescript(SCHEMA_SQL)
        _migrate_ship_lots(conn)
        cur = conn.execute("SELECT COUNT(*) AS c FROM users")
        count = int(cur.fetchone()["c"])
        if count == 0 or force_seed:
            _load_seed(conn)
        _repair_trial_retail_mislabel(conn)


def _repair_trial_retail_mislabel(conn: sqlite3.Connection) -> None:
    """Enforce the glassdraw-08 invariant on persisted lots.

    试拉批次在联检放行之前不得停在零售栏“可售”上。历史误标（如 T-08）
    在这里被降回 'hold'；没有放行记录的可售标记不能留在库里继续被当成成品。
    """
    conn.execute(
        """
        UPDATE ship_lots
        SET retail_tag = 'hold',
            pending_release = CASE WHEN retail_tag_shadow = 'retail' THEN 1 ELSE 0 END,
            updated_at = ?
        WHERE trial_batch = 1
          AND retail_tag = 'retail'
          AND NOT EXISTS (
              SELECT 1 FROM joint_releases jr
              WHERE jr.lot_id = ship_lots.id AND jr.active = 1
          )
        """,
        (_utc_now(),),
    )


def _migrate_ship_lots(conn: sqlite3.Connection) -> None:
    """Add glassdraw-08 columns to databases created before this cut."""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(ship_lots)")}
    if "retail_tag_shadow" not in existing:
        conn.execute("ALTER TABLE ship_lots ADD COLUMN retail_tag_shadow TEXT")
    if "pending_release" not in existing:
        conn.execute("ALTER TABLE ship_lots ADD COLUMN pending_release INTEGER NOT NULL DEFAULT 0")
    runs_existing = {row["name"] for row in conn.execute("PRAGMA table_info(furnace_runs)")}
    if "batch_source" not in runs_existing:
        conn.execute("ALTER TABLE furnace_runs ADD COLUMN batch_source TEXT NOT NULL DEFAULT 'production'")


def _load_seed(conn: sqlite3.Connection) -> None:
    if not SEED_PATH.exists():
        _minimal_seed(conn)
        return
    payload = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for table in (
        "users",
        "maint_plates",
        "kiln_slots",
        "furnace_runs",
        "anneal_curves",
        "wall_gauges",
        "ship_lots",
        "stress_stamps",
        "joint_releases",
        "tag_audit",
        "shadow_holds",
        "mutex_events",
    ):
        rows = payload.get(table, [])
        if not rows:
            continue
        cols = list(rows[0].keys())
        if table == "users" and "password" in cols:
            cols = [c for c in cols if c != "password"] + ["password_hash"]
        placeholders = ",".join("?" for _ in cols)
        sql = f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({placeholders})"
        for row in rows:
            item = dict(row)
            if table == "users" and "password" in row:
                item["password_hash"] = _hash_password(item.pop("password", ""))
            conn.execute(sql, [item[c] for c in cols])


def _minimal_seed(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    conn.execute(
        "INSERT INTO users (username, password_hash, display_name, role, active, created_at)"
        " VALUES (?,?,?,?,?,?)",
        ("op01", _hash_password("op01"), "一线操作员", "operator", 1, now),
    )
    conn.execute(
        "INSERT INTO kiln_slots (slot_code, zone, capacity_tubes, occupied_count, cooling_lane)"
        " VALUES (?,?,?,?,?)",
        ("K-A01", "退火段", 120, 0, 0),
    )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    cur = conn.execute(sql, params)
    return [row_to_dict(r) for r in cur.fetchall()]  # type: ignore[misc]


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    cur = conn.execute(sql, params)
    return row_to_dict(cur.fetchone())