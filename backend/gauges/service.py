from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.db.connection import UTC_FMT, fetch_all, fetch_one, get_connection
from backend.stubs.registry import run_cut_checks

def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime(UTC_FMT)


def list_gauges(kiln_slot: str | None = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        if kiln_slot:
            return fetch_all(
                conn,
                "SELECT * FROM wall_gauges WHERE kiln_slot_code = ? ORDER BY id DESC",
                (kiln_slot,),
            )
        return fetch_all(conn, "SELECT * FROM wall_gauges ORDER BY id DESC LIMIT 200")
    finally:
        conn.close()


def record_gauge_reading(
    sample_tube_no: str,
    kiln_slot_code: str,
    measured_mm: float | None,
    gauge_ok: bool,
    inspector_id: int,
) -> dict[str, Any]:
    ctx = {
        "gauge_reading_ok": 1 if gauge_ok else 0,
        "kiln_mismatch": 0,
    }
    if not gauge_ok and measured_mm is not None:
        return {"ok": False, "reason": "测厚仪空读禁用估算壁厚顶替"}
    cuts = run_cut_checks("gauge_read", ctx)
    if any(c.get("block") for c in cuts):
        return {"ok": False, "cuts": cuts}
    conn = get_connection()
    try:
        slot = fetch_one(conn, "SELECT slot_code FROM kiln_slots WHERE slot_code = ?", (kiln_slot_code,))
        if not slot:
            ctx["kiln_mismatch"] = 1
            cuts2 = run_cut_checks("gauge_read", ctx)
            if any(c.get("block") for c in cuts2):
                return {"ok": False, "reason": "样管号跨窑错挂致错源检定"}
    finally:
        conn.close()
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO wall_gauges (sample_tube_no, kiln_slot_code, measured_mm, gauge_reading_ok,"
            " sample_returned, inspected_at, inspector_id, remark) VALUES (?,?,?,?,?,?,?,?)",
            (
                sample_tube_no,
                kiln_slot_code,
                measured_mm,
                1 if gauge_ok else 0,
                0,
                _utc_now(),
                inspector_id,
                "",
            ),
        )
        conn.commit()
        row = fetch_one(conn, "SELECT * FROM wall_gauges WHERE id = last_insert_rowid()")
        return {"ok": True, "gauge": row}
    finally:
        conn.close()


def mark_sample_returned(gauge_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        conn.execute("UPDATE wall_gauges SET sample_returned = 1 WHERE id = ?", (gauge_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def joint_inspection_summary() -> dict[str, Any]:
    conn = get_connection()
    try:
        pending = fetch_one(conn, "SELECT COUNT(*) AS c FROM wall_gauges WHERE sample_returned = 0")
        bad = fetch_one(conn, "SELECT COUNT(*) AS c FROM wall_gauges WHERE gauge_reading_ok = 0")
        avg = fetch_one(
            conn,
            "SELECT AVG(measured_mm) AS a FROM wall_gauges WHERE measured_mm IS NOT NULL",
        )
        releases = fetch_one(conn, "SELECT COUNT(*) AS c FROM joint_releases WHERE active = 1")
        return {
            "pending_samples": pending["c"] if pending else 0,
            "bad_reads": bad["c"] if bad else 0,
            "avg_wall_mm": round(avg["a"], 3) if avg and avg["a"] else None,
            "active_releases": releases["c"] if releases else 0,
        }
    finally:
        conn.close()


def list_releases() -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        return fetch_all(
            conn,
            "SELECT r.*, s.lot_code FROM joint_releases r"
            " LEFT JOIN ship_lots s ON s.id = r.lot_id"
            " ORDER BY r.id DESC LIMIT 200",
        )
    finally:
        conn.close()


def approve_joint_release(lot_id: int, approver: dict[str, Any]) -> dict[str, Any]:
    """测厚联检放行核准。

    放行记录落库 + 影子标签原子升正为可售，同一事务。无放行记录不得升正。
    """
    from backend.shipping import service as ship_svc

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        lot = fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot_id,))
        if not lot:
            conn.rollback()
            return {"ok": False, "reason": "批次不存在"}

        slot_code = _slot_code_for_lot(conn, lot)
        gate = _joint_release_gate(conn, slot_code)
        if not gate["ok"]:
            conn.rollback()
            return {"ok": False, "reason": gate["reason"]}

        now = _utc_now()
        conn.execute(
            "INSERT INTO joint_releases (lot_id, kiln_slot_code, released_by_id, released_by_name,"
            " released_at, remark, active) VALUES (?,?,?,?,?,?,1)",
            (lot_id, slot_code, approver.get("user_id"), approver.get("display_name") or approver.get("username") or "",
             now, "壁厚联检放行"),
        )
        release_id = int(conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])

        # 只有影子标签挂着可售意图时才升正；无意图则仅登记放行记录，不擅改正式零售栏。
        if lot.get("retail_tag_shadow") == "retail":
            ship_svc.promote_released_tag(conn, lot, release_id, approver)
        conn.commit()
        row = fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot_id,))
        return {
            "ok": True,
            "release_id": release_id,
            "promoted": row is not None and row.get("retail_tag") == "retail" and not row.get("retail_tag_shadow"),
            "retail_tag": row.get("retail_tag") if row else None,
            "lot": row,
        }
    finally:
        conn.close()


def _slot_code_for_lot(conn, lot: dict[str, Any]) -> str:
    if lot.get("slot_id") is not None:
        row = fetch_one(conn, "SELECT slot_code FROM kiln_slots WHERE id = ?", (lot["slot_id"],))
        if row:
            return row["slot_code"]
    return ""


def _joint_release_gate(conn, slot_code: str) -> dict[str, Any]:
    if not slot_code:
        return {"ok": False, "reason": "批次未挂窑位，无法放行联检"}
    # 每个样管以最新一次读数判定（复测会追加新行，旧空读被最新读数取代）。
    latest = fetch_all(
        conn,
        """
        SELECT sample_tube_no, sample_returned, gauge_reading_ok, measured_mm
        FROM wall_gauges g
        WHERE kiln_slot_code = ?
          AND id = (SELECT MAX(id) FROM wall_gauges x
                    WHERE x.kiln_slot_code = g.kiln_slot_code
                      AND x.sample_tube_no = g.sample_tube_no)
        """,
        (slot_code,),
    )
    if not latest:
        return {"ok": False, "reason": "无联检样管记录，禁止放行"}
    if any(not int(r["sample_returned"]) for r in latest):
        return {"ok": False, "reason": "壁厚样未回，联检无从放行"}
    if any(not int(r["gauge_reading_ok"]) or r["measured_mm"] is None for r in latest):
        return {"ok": False, "reason": "测厚联检空读未复测，禁止放行"}
    return {"ok": True}


def gauge_table_enriched() -> list[dict[str, Any]]:
    rows = list_gauges()
    for row in rows:
        row["status_label"] = _status_label(row)
    return rows


def _status_label(row: dict[str, Any]) -> str:
    if not row.get("gauge_reading_ok"):
        return "空读待复测"
    if not row.get("sample_returned"):
        return "样未回"
    if row.get("measured_mm") is None:
        return "缺壁厚"
    mm = float(row["measured_mm"])
    if mm < 0.8 or mm > 2.2:
        return "超差"
    return "联检合格"