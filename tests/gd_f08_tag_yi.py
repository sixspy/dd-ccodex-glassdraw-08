"""glassdraw-08 乙写法：出窑合格页与总览看板不得把试拉批画成可售。

失败口径分属：出窑合格页上的试拉角、总览看板的可售数。
"""
from __future__ import annotations

from contextlib import contextmanager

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

DB_NAME = "f08_tag_yi.db"


@contextmanager
def env():
    with isolated_database(DB_NAME):
        with client() as cli:
            yield cli


@pytest.fixture()
def cli():
    with env() as c:
        yield c


def _lots_by_code(cli, token):
    r = cli.get("/api/v1/shipping/lots", headers=auth(token))
    assert r.status_code == 200, r.text
    return {x["lot_code"]: x for x in r.json()["items"]}


def test_shipping_page_shows_trial_angle_not_retail(cli):
    """出窑合格页：试拉批 T-08 的零售角必须停在试拉。"""
    token = login(cli)
    rows = _lots_by_code(cli, token)
    row = rows["T-08"]

    assert row["trial_batch"] == 1
    assert row["retail_display"] == "trial"
    assert row["retail_display_label"] == "试拉·待放行"
    assert row["retail_tag"] != "retail"


def test_shipping_page_trial_angle_after_shadow_intent(cli):
    token = login(cli, "qc02", "qc02")
    r = cli.patch(
        f"/api/v1/shipping/lots/{lot_id()}/retail",
        json={"retail_tag": "retail"},
        headers=auth(token),
    )
    assert r.status_code == 200, r.text

    row = _lots_by_code(cli, token)["T-08"]
    assert row["retail_tag"] != "retail"
    assert row["retail_display"] == "trial"
    assert row["pending_release"] is True


def test_shipping_page_trial_angle_flips_only_on_release(cli):
    token = login(cli, "qc02", "qc02")
    cli.patch(
        f"/api/v1/shipping/lots/{lot_id()}/retail",
        json={"retail_tag": "retail"},
        headers=auth(token),
    )
    make_slot_gauges_release_ready(cli, token, "K-A01")
    op_token = login(cli)
    r = cli.post("/api/v1/gauges/releases", json={"lot_id": lot_id()}, headers=auth(op_token))
    assert r.status_code == 200, r.text

    row = _lots_by_code(cli, token)["T-08"]
    assert row["retail_tag"] == "retail"
    assert row["retail_display"] == "retail"
    assert row["retail_display_label"] == "量产可售"
    assert row["pending_release"] is False


def test_overview_retail_count_excludes_trial_until_released(cli):
    """总览看板：试拉批不得计入可售数，直到放行核准。"""
    token = login(cli)
    r = cli.get("/api/v1/shipping/stats", headers=auth(token))
    assert r.status_code == 200, r.text
    body = r.json()

    # Fixture seeds T-08 with retail_tag=retail but no release: not sellable.
    assert body["sellable_lots"] == 0
    assert body["trial_sellable_lots"] == 0
    assert any(
        x["lot_code"] == "T-08" and x["retail_tag"] != "retail" for x in body.get("lots", [])
    )


def test_overview_retail_count_includes_lot_after_release(cli):
    token = login(cli, "qc02", "qc02")
    cli.patch(
        f"/api/v1/shipping/lots/{lot_id()}/retail",
        json={"retail_tag": "retail"},
        headers=auth(token),
    )
    make_slot_gauges_release_ready(cli, token, "K-A01")
    op_token = login(cli)
    cli.post("/api/v1/gauges/releases", json={"lot_id": lot_id()}, headers=auth(op_token))

    r = cli.get("/api/v1/shipping/stats", headers=auth(op_token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sellable_lots"] >= 1
    assert any(
        x["lot_code"] == "T-08" and x["retail_tag"] == "retail" for x in body.get("lots", [])
    )
    # 试拉身份保留，但不再出现“可售 + 影子待放行”的混用状态。
    assert fetch_all(
        "SELECT * FROM ship_lots WHERE retail_tag = 'retail' AND retail_tag_shadow IS NOT NULL"
    ) == []

    assert lot()["retail_tag"] == "retail"
