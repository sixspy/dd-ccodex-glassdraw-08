"""glassdraw-08 甲写法：出窑合格服务不得把试拉批改成量产可售。

失败口径：出窑合格服务里的可售标。
"""
from __future__ import annotations

import json
from contextlib import contextmanager

import pytest

from gd_f08_support import (
    ROOT,
    auth,
    client,
    fetch_all,
    fetch_one,
    isolated_database,
    latest_gauge_id,
    login,
    lot,
    lot_id,
    make_slot_gauges_release_ready,
)

DB_NAME = "f08_trial_jia.db"


@contextmanager
def env():
    with isolated_database(DB_NAME):
        with client() as cli:
            yield cli


@pytest.fixture()
def cli():
    with env() as c:
        yield c


def test_fixture_reproduces_trial_retail_mislabel():
    """夹具：批次 T-08 仍是试拉，库页零售标签却写成可售。

    同时编年里留有“可售已生效”的改标留痕，但测厚联检没有放行记录。
    """
    seed = json.loads((ROOT / "fixtures" / "seed.json").read_text(encoding="utf-8"))
    row = next(x for x in seed["ship_lots"] if x["lot_code"] == "T-08")
    assert row["trial_batch"] == 1
    assert row["retail_tag"] == "retail"  # 误标本身
    assert seed.get("joint_releases", []) == []
    audit = seed.get("tag_audit", [])
    assert any(a["lot_id"] == row["id"] and a["to_tag"] == "retail" for a in audit)


def test_retail_save_on_trial_lot_only_writes_shadow_intent(cli):
    token = login(cli, "qc02", "qc02")
    target = lot_id()

    r = cli.patch(
        f"/api/v1/shipping/lots/{target}/retail",
        json={"retail_tag": "retail"},
        headers=auth(token),
    )
    assert r.status_code == 200, r.text
    body = r.json()

    # 正式零售栏不得变成可售；意图只能落在影子标签。
    assert body["retail_tag"] != "retail"
    assert body["retail_tag_shadow"] == "retail"
    assert body["pending_release"] is True

    row = lot()
    assert row["retail_tag"] != "retail"
    assert row["retail_tag_shadow"] == "retail"

    audit = fetch_all("SELECT * FROM tag_audit WHERE lot_id = ? ORDER BY id DESC LIMIT 1", (target,))
    assert audit and audit[0]["action"] == "intent"
    assert audit[0]["actor_name"] == "质检乙班"
    assert audit[0]["actor_id"] == 2


def test_release_without_joint_inspection_leaves_official_retail_untouched(cli):
    token = login(cli)

    before = lot()
    r = cli.post(
        "/api/v1/gauges/releases",
        json={"lot_id": lot_id()},
        headers=auth(token),
    )
    assert r.status_code == 400, r.text
    detail = r.json().get("detail") or ""
    assert "壁厚" in str(detail) or "联检" in str(detail) or "放行" in str(detail)

    after = lot()
    assert after["retail_tag"] == before["retail_tag"]
    assert after["retail_tag"] != "retail"
    assert after["retail_tag_shadow"] is None

    assert fetch_all("SELECT * FROM joint_releases WHERE lot_id = ?", (lot_id(),)) == []
    promote = fetch_all(
        "SELECT * FROM tag_audit WHERE lot_id = ? AND action = 'promote' AND release_id IS NOT NULL",
        (lot_id(),),
    )
    assert promote == []


def test_release_approval_promotes_shadow_atomically(cli):
    token = login(cli, "qc02", "qc02")
    target = lot_id()

    # 先登记试拉可售意图（影子标签）。
    r = cli.patch(
        f"/api/v1/shipping/lots/{target}/retail",
        json={"retail_tag": "retail"},
        headers=auth(token),
    )
    assert r.status_code == 200, r.text
    assert lot()["retail_tag"] != "retail"

    # 回到测量页把该批所在窑位的样管补回、补测，使联检放行条件成立。
    make_slot_gauges_release_ready(cli, token, "K-A01")

    op_token = login(cli)
    r = cli.post("/api/v1/gauges/releases", json={"lot_id": target}, headers=auth(op_token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["promoted"] is True
    assert body["retail_tag"] == "retail"

    row = lot()
    assert row["retail_tag"] == "retail"
    assert row["retail_tag_shadow"] is None
    # 试拉身份仍是试拉，只是已获放行、标签升正。
    assert row["trial_batch"] == 1

    release = fetch_one("SELECT * FROM joint_releases WHERE lot_id = ? AND active = 1", (target,))
    assert release["released_by_name"] == "拉管一线甲班"

    audit = fetch_all(
        "SELECT * FROM tag_audit WHERE lot_id = ? AND action = 'promote' AND release_id IS NOT NULL"
        " ORDER BY id DESC LIMIT 1",
        (target,),
    )
    assert audit and audit[0]["release_id"] == release["id"]
    assert audit[0]["actor_name"] == "拉管一线甲班"

    # 正确性口径：不得同时“零售栏可售 + 影子待放行”。
    assert fetch_all(
        "SELECT * FROM ship_lots WHERE retail_tag = 'retail' AND retail_tag_shadow IS NOT NULL"
    ) == []


def test_tag_write_and_audit_are_one_transaction(cli):
    """甲写法的原子性：审计落库失败时正式零售标记零改。"""
    token = login(cli, "qc02", "qc02")
    target = lot_id()

    import backend.db.connection as db_conn

    c = db_conn.get_connection()
    try:
        c.execute(
            "CREATE TRIGGER f08_fail_audit BEFORE INSERT ON tag_audit "
            "BEGIN SELECT RAISE(ABORT, 'audit down'); END"
        )
        c.commit()
    finally:
        c.close()

    try:
        r = cli.patch(
            f"/api/v1/shipping/lots/{target}/retail",
            json={"retail_tag": "retail"},
            headers=auth(token),
        )
        assert r.status_code >= 400
        row = lot()
        assert row["retail_tag"] != "retail"
        assert row["retail_tag_shadow"] is None
    finally:
        c = db_conn.get_connection()
        try:
            c.execute("DROP TRIGGER IF EXISTS f08_fail_audit")
            c.commit()
        finally:
            c.close()
