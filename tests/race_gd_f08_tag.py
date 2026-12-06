"""glassdraw-08 争用驱动：库页保存零售标签 vs 联检放行核准 并发双请求。

用法（先见红阶段可单独运行）：
    python tests/race_gd_f08_tag.py

两个请求同时提交：
  甲：PATCH /api/v1/shipping/lots/{id}/retail  retail_tag=retail  （库页保存）
  乙：POST  /api/v1/gauges/releases            lot_id=...          （放行核准）

正确性口径：不得出现“零售栏已是可售 + 影子仍挂待放行”的混用落库；
并且两笔都不能在无放行记录时把正式零售栏改成可售。
"""
from __future__ import annotations

import json
import threading

from gd_f08_support import (
    ROOT,
    auth,
    client,
    isolated_database,
    latest_gauge_id,
    login,
    lot,
    lot_id,
    make_slot_gauges_release_ready,
)

DB_NAME = "f08_race.db"


def _reset_lot_to_hold():
    import backend.db.connection as db_conn

    c = db_conn.get_connection()
    try:
        c.execute(
            "UPDATE ship_lots SET retail_tag='hold', retail_tag_shadow=NULL, pending_release=0"
            " WHERE lot_code='T-08'"
        )
        c.execute("DELETE FROM tag_audit WHERE lot_id = (SELECT id FROM ship_lots WHERE lot_code='T-08')")
        c.execute("DELETE FROM joint_releases")
        c.commit()
    finally:
        c.close()


def run_race(rounds: int = 1, verbose: bool = True) -> list[dict]:
    outcomes: list[dict] = []
    with isolated_database(DB_NAME):
        with client() as cli:
            qc = login(cli, "qc02", "qc02")
            op = login(cli)
            target = lot_id()
            make_slot_gauges_release_ready(cli, qc, "K-A01")

            for i in range(rounds):
                _reset_lot_to_hold()
                barrier = threading.Barrier(2)
                results: dict[str, object] = {}

                def save_tag():
                    barrier.wait()
                    results["retail"] = cli.patch(
                        f"/api/v1/shipping/lots/{target}/retail",
                        json={"retail_tag": "retail"},
                        headers=auth(qc),
                    )

                def approve():
                    barrier.wait()
                    results["release"] = cli.post(
                        "/api/v1/gauges/releases",
                        json={"lot_id": target},
                        headers=auth(op),
                    )

                t1 = threading.Thread(target=save_tag)
                t2 = threading.Thread(target=approve)
                t1.start()
                t2.start()
                t1.join()
                t2.join()

                row = lot()
                outcome = {
                    "round": i,
                    "retail_status": getattr(results.get("retail"), "status_code", None),
                    "release_status": getattr(results.get("release"), "status_code", None),
                    "retail_tag": row["retail_tag"],
                    "retail_tag_shadow": row["retail_tag_shadow"],
                    "pending_release": row["pending_release"],
                }
                outcomes.append(outcome)
                if verbose:
                    print(json.dumps(outcome, ensure_ascii=False))

                # 不得混用：正式可售与影子待放行不得并存。
                assert not (
                    row["retail_tag"] == "retail" and row["retail_tag_shadow"] is not None
                ), outcome
                # 试拉未放行时正式零售栏不得为可售。
                import backend.db.connection as db_conn

                c = db_conn.get_connection()
                try:
                    rel = db_conn.fetch_one(
                        c, "SELECT COUNT(*) AS c FROM joint_releases WHERE lot_id = ?", (target,)
                    )
                finally:
                    c.close()
                if rel["c"] == 0:
                    assert row["retail_tag"] != "retail", outcome
    return outcomes


if __name__ == "__main__":
    run_race(rounds=10)
