from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.db.connection import UTC_FMT, fetch_all, fetch_one, get_connection
from backend.stubs.registry import run_cut_checks

MIN_FURNACE_CELSIUS = 1180.0


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime(UTC_FMT)


def list_runs(status: str | None = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        if status:
            return fetch_all(conn, "SELECT * FROM furnace_runs WHERE batch_status = ? ORDER BY id DESC", (status,))
        return fetch_all(conn, "SELECT * FROM furnace_runs ORDER BY id DESC LIMIT 200")
    finally:
        conn.close()


def get_run(run_id: int) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        return fetch_one(conn, "SELECT * FROM furnace_runs WHERE id = ?", (run_id,))
    finally:
        conn.close()


def wizard_validate_step(run_id: int | None, step: int, payload: dict[str, Any]) -> dict[str, Any]:
    """多步向导逐步校验：炉_lane → 目标温 → 拉速 → 开次确认。"""
    issues: list[str] = []
    if step == 1:
        lane = str(payload.get("furnace_lane", "")).strip()
        if not lane:
            issues.append("请选择炉 Lane")
        maint = _active_maint_for_lane(lane) if lane else None
        if maint:
            issues.append(f"检修牌未摘：{maint['plate_code']}")
    elif step == 2:
        target = float(payload.get("target_celsius", 0))
        if target < MIN_FURNACE_CELSIUS:
            issues.append(f"目标炉温不得低于 {MIN_FURNACE_CELSIUS}℃")
    elif step == 3:
        speed = float(payload.get("draw_speed_mm_min", 0))
        if speed <= 0 or speed > 40:
            issues.append("拉速须在 0～40 mm/min 合理区间")
        if run_id:
            run = get_run(run_id)
            if run and run.get("batch_status") == "closed":
                issues.append("机次已结批，禁止手改拉速")
    elif step == 4:
        peak = payload.get("actual_peak_celsius")
        if peak is not None and float(peak) < MIN_FURNACE_CELSIUS:
            issues.append("炉温未达线，禁止开拉管机次")
    return {"step": step, "ok": not issues, "issues": issues}


def create_run_draft(payload: dict[str, Any], operator_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        code = payload.get("run_code") or _next_run_code(conn)
        lane = payload["furnace_lane"]
        maint = _active_maint_for_lane(lane)
        if maint:
            return {"ok": False, "reason": "检修牌未摘禁开拉管机次", "plate": maint}
        cuts = run_cut_checks("open_draw_run", {"lane": lane, "target_celsius": payload.get("target_celsius", 0)})
        blocking = [c for c in cuts if c.get("block")]
        if blocking:
            return {"ok": False, "cuts": blocking}
        conn.execute(
            "INSERT INTO furnace_runs (run_code, furnace_lane, target_celsius, draw_speed_mm_min,"
            " batch_source, batch_status, maint_plate_on, operator_id, notes, opened_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                code,
                lane,
                float(payload["target_celsius"]),
                float(payload.get("draw_speed_mm_min", 12.0)),
                "trial" if str(payload.get("batch_source", "")).lower() in ("trial", "试拉") else "production",
                "active",
                0,
                operator_id,
                payload.get("notes", ""),
                _utc_now(),
            ),
        )
        conn.commit()
        row = fetch_one(conn, "SELECT * FROM furnace_runs WHERE run_code = ?", (code,))
        return {"ok": True, "run": row}
    finally:
        conn.close()


def update_run_speed(run_id: int, draw_speed: float) -> dict[str, Any]:
    run = get_run(run_id)
    if not run:
        return {"ok": False, "reason": "机次不存在"}
    if run["batch_status"] == "closed":
        return {"ok": False, "reason": "机次结批后禁手改拉速设定"}
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE furnace_runs SET draw_speed_mm_min = ? WHERE id = ?",
            (draw_speed, run_id),
        )
        conn.commit()
        return {"ok": True, "run": get_run(run_id)}
    finally:
        conn.close()


def close_run_batch(run_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE furnace_runs SET batch_status = 'closed', closed_at = ? WHERE id = ?",
            (_utc_now(), run_id),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def record_peak_temperature(run_id: int, peak: float) -> dict[str, Any]:
    if peak < MIN_FURNACE_CELSIUS:
        return {"ok": False, "reason": "炉温未达线禁开拉管机次", "peak": peak}
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE furnace_runs SET actual_peak_celsius = ? WHERE id = ?",
            (peak, run_id),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def _next_run_code(conn) -> str:
    cur = conn.execute("SELECT COUNT(*) AS c FROM furnace_runs")
    n = int(cur.fetchone()["c"]) + 1
    return f"FR-{datetime.now().strftime('%Y%m%d')}-{n:04d}"


def _active_maint_for_lane(lane: str) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        return fetch_one(
            conn,
            "SELECT * FROM maint_plates WHERE furnace_lane = ? AND active = 1 LIMIT 1",
            (lane,),
        )
    finally:
        conn.close()


def dashboard_furnace_stats() -> dict[str, Any]:
    conn = get_connection()
    try:
        active = fetch_one(conn, "SELECT COUNT(*) AS c FROM furnace_runs WHERE batch_status = 'active'")
        closed = fetch_one(conn, "SELECT COUNT(*) AS c FROM furnace_runs WHERE batch_status = 'closed'")
        below = fetch_one(
            conn,
            "SELECT COUNT(*) AS c FROM furnace_runs WHERE actual_peak_celsius IS NOT NULL "
            "AND actual_peak_celsius < ?",
            (MIN_FURNACE_CELSIUS,),
        )
        return {
            "active_runs": active["c"] if active else 0,
            "closed_runs": closed["c"] if closed else 0,
            "below_line_runs": below["c"] if below else 0,
            "min_line_celsius": MIN_FURNACE_CELSIUS,
        }
    finally:
        conn.close()