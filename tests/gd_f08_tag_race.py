"""glassdraw-08 争用失败测：库页保存与放行核准同时提交。

失败口径：两笔是否都把零售标签改成可售（或留下“可售 + 影子待放行”的混用态）。
"""
from __future__ import annotations

import threading

import pytest

from gd_f08_support import (
    auth,
    client,
    fetch_all,
    isolated_database,
    login,
    lot,
    lot_id,
    make_slot_gauges_release_ready,
)
from race_gd_f08_tag import _reset_lot_to_hold, DB_NAME


@pytest.fixture()
def env():
    with isolated_database(DB_NAME):
        with client() as cli:
            yield cli


def test_concurrent_save_and_release_never_mixed_state(env):
    cli = env
    qc = login(cli, "qc02", "qc02")
    op = login(cli)
    target = lot_id()
    make_slot_gauges_release_ready(cli, qc, "K-A01")

    for _ in range(5):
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
        # 正确性口径只承认一种落库：正式可售与影子待放行不得并存。
        assert not (
            row["retail_tag"] == "retail" and row["retail_tag_shadow"] is not None
        ), (results, row)
        assert not (
            row["retail_tag"] != "retail" and row["pending_release"] and row["retail_tag_shadow"] == "retail"
        ) or _has_active_release(target), (results, row)


def test_concurrent_save_and_release_leave_no_sellable_without_release(env):
    cli = env
    qc = login(cli, "qc02", "qc02")
    op = login(cli)
    target = lot_id()
    make_slot_gauges_release_ready(cli, qc, "K-A01")

    for _ in range(5):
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
        if _has_active_release(target):
            # 已放行：必须一致升正，不得残留影子待放行。
            assert row["retail_tag"] == "retail"
            assert row["retail_tag_shadow"] is None
        else:
            # 未放行：正式零售栏不得为可售。
            assert row["retail_tag"] != "retail"


def _has_active_release(lot_identifier: int) -> bool:
    return bool(fetch_all("SELECT id FROM joint_releases WHERE lot_id = ? AND active = 1", (lot_identifier,)))
