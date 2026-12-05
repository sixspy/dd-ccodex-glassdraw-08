from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.db.connection import UTC_FMT, fetch_one, get_connection

UTC_FMT_LOCAL = UTC_FMT


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime(UTC_FMT_LOCAL)


def try_acquire_slot_lock(slot_code: str, owner: str, ttl_seconds: int = 120) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = fetch_one(conn, "SELECT * FROM kiln_slots WHERE slot_code = ?", (slot_code,))
        if not row:
            return {"ok": False, "reason": "窑位不存在"}
        expires = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).strftime(UTC_FMT_LOCAL)
        if row.get("lock_token") and row.get("lock_expires_at", "") > _utc_now():
            if row.get("lock_owner") == owner:
                return {"ok": True, "token": row["lock_token"], "renewed": True}
            conn.execute(
                "INSERT INTO mutex_events (resource_key, winner, loser, event_type, payload_json, created_at)"
                " VALUES (?,?,?,?,?,?)",
                (
                    f"slot:{slot_code}",
                    row["lock_owner"],
                    owner,
                    "slot_denied",
                    json.dumps({"slot": slot_code}, ensure_ascii=False),
                    _utc_now(),
                ),
            )
            conn.commit()
            return {"ok": False, "reason": "窑位占用牌已被他人持有", "holder": row["lock_owner"]}
        token = f"LK-{slot_code}-{owner}"
        conn.execute(
            "UPDATE kiln_slots SET lock_token = ?, lock_owner = ?, lock_expires_at = ? WHERE slot_code = ?",
            (token, owner, expires, slot_code),
        )
        conn.execute(
            "INSERT INTO mutex_events (resource_key, winner, loser, event_type, payload_json, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (
                f"slot:{slot_code}",
                owner,
                "",
                "slot_acquired",
                json.dumps({"token": token}, ensure_ascii=False),
                _utc_now(),
            ),
        )
        conn.commit()
        return {"ok": True, "token": token, "expires_at": expires}
    finally:
        conn.close()


def release_slot_lock(slot_code: str, owner: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = fetch_one(conn, "SELECT * FROM kiln_slots WHERE slot_code = ?", (slot_code,))
        if not row:
            return {"ok": False, "reason": "窑位不存在"}
        if row.get("lock_owner") not in (owner, None, ""):
            return {"ok": False, "reason": "无权释放他人占用牌"}
        conn.execute(
            "UPDATE kiln_slots SET lock_token = NULL, lock_owner = NULL, lock_expires_at = NULL WHERE slot_code = ?",
            (slot_code,),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def record_race(resource_key: str, winner: str, loser: str, event_type: str, payload: dict[str, Any]) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO mutex_events (resource_key, winner, loser, event_type, payload_json, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (resource_key, winner, loser, event_type, json.dumps(payload, ensure_ascii=False), _utc_now()),
        )
        conn.commit()
    finally:
        conn.close()