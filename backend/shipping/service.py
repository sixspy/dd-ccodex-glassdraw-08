from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.db.connection import UTC_FMT, fetch_all, fetch_one, get_connection
from backend.stubs.registry import run_cut_checks

def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime(UTC_FMT)


def list_lots(status: str | None = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        sql = """
        SELECT l.*, s.slot_code, r.run_code
        FROM ship_lots l
        LEFT JOIN kiln_slots s ON s.id = l.slot_id
        LEFT JOIN furnace_runs r ON r.id = l.run_id
        """
        if status:
            return [_enrich_lot(r) for r in fetch_all(conn, sql + " WHERE l.ship_status = ? ORDER BY l.id DESC", (status,))]
        return [_enrich_lot(r) for r in fetch_all(conn, sql + " ORDER BY l.id DESC LIMIT 200")]
    finally:
        conn.close()


def list_slots() -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        return fetch_all(conn, "SELECT * FROM kiln_slots ORDER BY slot_code")
    finally:
        conn.close()


def occupy_slot(slot_id: int, delta: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = fetch_one(conn, "SELECT * FROM kiln_slots WHERE id = ?", (slot_id,))
        if not row:
            return {"ok": False, "reason": "窑位不存在"}
        new_count = int(row["occupied_count"]) + delta
        if new_count < 0 or new_count > int(row["capacity_tubes"]):
            return {"ok": False, "reason": "占用超出容量"}
        conn.execute("UPDATE kiln_slots SET occupied_count = ? WHERE id = ?", (new_count, slot_id))
        conn.commit()
        return {"ok": True, "occupied_count": new_count}
    finally:
        conn.close()


def create_ship_lot(payload: dict[str, Any]) -> dict[str, Any]:
    conn = get_connection()
    try:
        code = payload.get("lot_code") or _next_lot_code(conn)
        trial = int(payload.get("trial_batch", 0))
        requested_tag = payload.get("retail_tag", "hold")
        # 试拉批次不得以量产可售建档：可售只能经联检放行后升正。
        if trial and requested_tag == "retail":
            requested_tag = "hold"
        conn.execute(
            "INSERT INTO ship_lots (lot_code, run_id, slot_id, in_tube_count, out_tube_count,"
            " stress_checked, stamp_applied, trial_batch, retail_tag, ship_status, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                code,
                payload.get("run_id"),
                payload.get("slot_id"),
                int(payload["in_tube_count"]),
                payload.get("out_tube_count"),
                0,
                0,
                int(payload.get("trial_batch", 0)),
                requested_tag,
                "in_kiln",
                _utc_now(),
            ),
        )
        conn.commit()
        return {"ok": True, "lot": fetch_one(conn, "SELECT * FROM ship_lots WHERE lot_code = ?", (code,))}
    finally:
        conn.close()


def align_out_count(lot_id: int, out_count: int) -> dict[str, Any]:
    lot = _get_lot(lot_id)
    if not lot:
        return {"ok": False, "reason": "批次不存在"}
    ctx = {"count_mismatch": 1 if int(lot["in_tube_count"]) != out_count else 0}
    cuts = run_cut_checks("ship_lot", {**ctx, "wrong_ship_flag": lot.get("wrong_ship_flag", 0)})
    if any(c.get("block") for c in cuts if c.get("cut") == "入窑支数与出窑支数须同笔对齐"):
        return {"ok": False, "reason": "入窑支数与出窑支数须同笔对齐", "cuts": cuts}
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE ship_lots SET out_tube_count = ?, updated_at = ? WHERE id = ?",
            (out_count, _utc_now(), lot_id),
        )
        conn.commit()
        return {"ok": True, "lot": _get_lot(lot_id)}
    finally:
        conn.close()


def apply_pass_stamp(lot_id: int, stress_mpa: float, stamper_id: int) -> dict[str, Any]:
    lot = _get_lot(lot_id)
    if not lot:
        return {"ok": False, "reason": "批次不存在"}
    gauge_pending = fetch_one(
        get_connection(),
        "SELECT COUNT(*) AS c FROM wall_gauges WHERE sample_returned = 0",
    )
    ctx = {
        "sample_returned": 0 if gauge_pending and gauge_pending["c"] else 1,
        "stress_checked": lot.get("stress_checked", 0),
        "stamp_applied": lot.get("stamp_applied", 0),
    }
    cuts = run_cut_checks("ship_stamp", ctx)
    blocking = [c for c in cuts if c.get("block")]
    if blocking:
        return {"ok": False, "cuts": blocking}
    if not lot.get("stress_checked"):
        return {"ok": False, "reason": "出窑缺应力快测联检"}
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO stress_stamps (lot_id, stress_mpa, prefill_blocked, stamped_at, stamper_id)"
            " VALUES (?,?,?,?,?)",
            (lot_id, stress_mpa, 0, _utc_now(), stamper_id),
        )
        conn.execute(
            "UPDATE ship_lots SET stamp_applied = 1, ship_status = 'stamped', updated_at = ? WHERE id = ?",
            (_utc_now(), lot_id),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def record_stress_check(lot_id: int, stress_mpa: float) -> dict[str, Any]:
    lot = _get_lot(lot_id)
    if not lot:
        return {"ok": False, "reason": "批次不存在"}
    if not lot.get("stamp_applied") and stress_mpa > 0:
        cuts = run_cut_checks("ship_stamp", {"stamp_applied": 0})
        if any(c.get("block") for c in cuts):
            return {"ok": False, "reason": "合格章未盖前应力栏禁预填"}
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE ship_lots SET stress_checked = 1, updated_at = ? WHERE id = ?",
            (_utc_now(), lot_id),
        )
        existing = fetch_one(conn, "SELECT id FROM stress_stamps WHERE lot_id = ?", (lot_id,))
        if existing:
            conn.execute(
                "UPDATE stress_stamps SET stress_mpa = ?, prefill_blocked = ? WHERE lot_id = ?",
                (stress_mpa, 0 if lot.get("stamp_applied") else 1, lot_id),
            )
        else:
            conn.execute(
                "INSERT INTO stress_stamps (lot_id, stress_mpa, prefill_blocked, stamped_at)"
                " VALUES (?,?,?,?)",
                (lot_id, stress_mpa, 0 if lot.get("stamp_applied") else 1, _utc_now()),
            )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def wrong_ship_disposition(lot_id: int, mode: str) -> dict[str, Any]:
    if mode not in ("return_truck", "shadow_hold"):
        return {"ok": False, "reason": "须整车退回或影子扣留择一"}
    lot = _get_lot(lot_id)
    if not lot:
        return {"ok": False, "reason": "批次不存在"}
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE ship_lots SET wrong_ship_flag = 1, disposition = ?, ship_status = ?, updated_at = ?"
            " WHERE id = ?",
            (mode, "returned" if mode == "return_truck" else "shadow", _utc_now(), lot_id),
        )
        if mode == "shadow_hold":
            conn.execute(
                "INSERT INTO shadow_holds (lot_id, hold_reason, qty_tubes, active, created_at)"
                " VALUES (?,?,?,?,?)",
                (lot_id, "错发管影子扣留", lot.get("out_tube_count") or lot["in_tube_count"], 1, _utc_now()),
            )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def set_retail_tag(lot_id: int, tag: str, actor: dict[str, Any] | None = None) -> dict[str, Any]:
    """库页零售标签保存（甲写法，单事务）。

    - 试拉批次 + 可售：正式零售栏**不改**，只写影子意图，等联检放行核准后升正。
    - 同事务写 tag_audit 留痕；任一失败整体回滚，正式零售标记零改。
    """
    lot = _get_lot(lot_id)
    if not lot:
        return {"ok": False, "reason": "批次不存在"}
    trial = int(lot.get("trial_batch", 0))
    if trial and tag == "retail":
        cuts = run_cut_checks("ship_lot", {"trial_retail_mismatch": 1})
        if any(c.get("block") for c in cuts):
            # 试拉可售只能留在影子标签上，不得写正式零售栏。
            return _write_shadow_intent(lot, actor)
    return _write_official_tag(lot, tag, actor)


def _write_shadow_intent(lot: dict[str, Any], actor: dict[str, Any] | None) -> dict[str, Any]:
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            # 事务内重读：若放行核准已先落库，则本笔直接原子升正，避免
            # “已放行却仍挂影子待放行”的半截状态。
            release_id = _active_release_id(conn, lot["id"])
            if release_id is not None:
                # 放行已先落库：本笔直接升正为可售（无需再挂影子），
                # 仍同事务留痕，保证不出现半截状态。
                fresh = fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot["id"],))
                conn.execute(
                    "UPDATE ship_lots SET retail_tag = 'retail', retail_tag_shadow = NULL,"
                    " pending_release = 0, updated_at = ? WHERE id = ?",
                    (_utc_now(), lot["id"]),
                )
                _insert_tag_audit(
                    conn, lot["id"], "promote", fresh.get("retail_tag"), "retail", actor, release_id
                )
            else:
                conn.execute(
                    "UPDATE ship_lots SET retail_tag_shadow = ?, pending_release = 1, updated_at = ? WHERE id = ?",
                    ("retail", _utc_now(), lot["id"]),
                )
                _insert_tag_audit(conn, lot["id"], "intent", lot.get("retail_tag"), "retail", actor, None)
        except Exception:
            conn.rollback()
            raise
        conn.commit()
        row = fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot["id"],))
        return {"ok": True, "lot": row, "retail_tag": row["retail_tag"], "retail_tag_shadow": row["retail_tag_shadow"], "pending_release": bool(row["pending_release"])}
    finally:
        conn.close()


def _active_release_id(conn, lot_id: int) -> int | None:
    row = fetch_one(
        conn,
        "SELECT id FROM joint_releases WHERE lot_id = ? AND active = 1 ORDER BY id DESC LIMIT 1",
        (lot_id,),
    )
    return int(row["id"]) if row else None


def _write_official_tag(lot: dict[str, Any], tag: str, actor: dict[str, Any] | None) -> dict[str, Any]:
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            # 正式零售栏与影子意图不得并存：落正式标签即清空影子待放行。
            conn.execute(
                "UPDATE ship_lots SET retail_tag = ?, retail_tag_shadow = NULL, pending_release = 0,"
                " updated_at = ? WHERE id = ?",
                (tag, _utc_now(), lot["id"]),
            )
            _insert_tag_audit(conn, lot["id"], "set", lot.get("retail_tag"), tag, actor, None)
        except Exception:
            conn.rollback()
            raise
        conn.commit()
        row = fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot["id"],))
        return {"ok": True, "lot": row, "retail_tag": row["retail_tag"], "retail_tag_shadow": row["retail_tag_shadow"], "pending_release": bool(row["pending_release"])}
    finally:
        conn.close()


def _insert_tag_audit(conn, lot_id: int, action: str, from_tag: str | None, to_tag: str | None,
                      actor: dict[str, Any] | None, release_id: int | None) -> None:
    conn.execute(
        "INSERT INTO tag_audit (lot_id, action, from_tag, to_tag, actor_id, actor_name, release_id, created_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (
            lot_id,
            action,
            from_tag,
            to_tag,
            (actor or {}).get("user_id"),
            (actor or {}).get("display_name") or (actor or {}).get("username") or "",
            release_id,
            _utc_now(),
        ),
    )


def promote_released_tag(conn, lot: dict[str, Any], release_id: int, actor: dict[str, Any] | None) -> None:
    """放行核准后在同一事务内把影子标签原子升正为可售。

    调用方保证本函数运行在已开启的 release 事务里。
    """
    shadow = lot.get("retail_tag_shadow")
    if shadow != "retail":
        return
    conn.execute(
        "UPDATE ship_lots SET retail_tag = 'retail', retail_tag_shadow = NULL, pending_release = 0,"
        " updated_at = ? WHERE id = ?",
        (_utc_now(), lot["id"]),
    )
    _insert_tag_audit(conn, lot["id"], "promote", lot.get("retail_tag"), "retail", actor, release_id)


def _retail_display(lot: dict[str, Any]) -> tuple[str, str]:
    """页面零售角的口径：试拉未放行一律显示试拉。"""
    if int(lot.get("trial_batch", 0)) and lot.get("retail_tag") != "retail":
        return "trial", "试拉·待放行"
    if lot.get("retail_tag") == "retail":
        return "retail", "量产可售"
    if lot.get("pending_release"):
        return "trial", "试拉·待放行"
    return "hold", "待定"


def _enrich_lot(lot: dict[str, Any]) -> dict[str, Any]:
    display, label = _retail_display(lot)
    lot["retail_display"] = display
    lot["retail_display_label"] = label
    lot["pending_release"] = bool(lot.get("pending_release"))
    return lot


def shipping_dashboard() -> dict[str, Any]:
    conn = get_connection()
    try:
        stamped = fetch_one(conn, "SELECT COUNT(*) AS c FROM ship_lots WHERE stamp_applied = 1")
        in_kiln = fetch_one(conn, "SELECT COUNT(*) AS c FROM ship_lots WHERE ship_status = 'in_kiln'")
        slots = fetch_all(conn, "SELECT slot_code, occupied_count, capacity_tubes FROM kiln_slots")
        # 可售数只认正式零售栏 = retail 且无影子待放行的批次；试拉未放行不计。
        sellable = fetch_one(
            conn,
            "SELECT COUNT(*) AS c FROM ship_lots"
            " WHERE retail_tag = 'retail' AND retail_tag_shadow IS NULL AND pending_release = 0",
        )
        trial_sellable = fetch_one(
            conn,
            "SELECT COUNT(*) AS c FROM ship_lots"
            " WHERE trial_batch = 1 AND retail_tag = 'retail' AND retail_tag_shadow IS NULL"
            " AND pending_release = 0",
        )
        lots = [_enrich_lot(r) for r in fetch_all(conn, "SELECT * FROM ship_lots ORDER BY id DESC LIMIT 200")]
        return {
            "stamped_lots": stamped["c"] if stamped else 0,
            "in_kiln_lots": in_kiln["c"] if in_kiln else 0,
            "slots": slots,
            "sellable_lots": sellable["c"] if sellable else 0,
            "trial_sellable_lots": trial_sellable["c"] if trial_sellable else 0,
            "lots": lots,
        }
    finally:
        conn.close()


def _get_lot(lot_id: int) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        return fetch_one(conn, "SELECT * FROM ship_lots WHERE id = ?", (lot_id,))
    finally:
        conn.close()


def _next_lot_code(conn) -> str:
    cur = conn.execute("SELECT COUNT(*) AS c FROM ship_lots")
    n = int(cur.fetchone()["c"]) + 1
    return f"LOT-{datetime.now().strftime('%Y%m%d')}-{n:04d}"