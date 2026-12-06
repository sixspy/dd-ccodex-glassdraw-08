"""Shared helpers for glassdraw-08 (T-08 试拉误标) tests.

Each test module points the db layer at its own sqlite file so the T-08
fixture is reproducible independently of the other test modules.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@contextmanager
def isolated_database(name: str):
    """Bind backend.db.connection to a fresh, force-seeded database.

    Restores the previous binding on exit so sibling test modules (for
    example tests/test_smoke.py) keep their own database.
    """
    import backend.db.connection as db_conn

    db_path = str(ROOT / "data" / name)
    if Path(db_path).exists():
        Path(db_path).unlink()

    prev_path = db_conn.DB_PATH
    prev_env = os.environ.get("GLASSDRAW_DB")

    os.environ["GLASSDRAW_DB"] = db_path
    db_conn.DB_PATH = db_path
    db_conn.init_database(force_seed=True)
    try:
        yield db_path
    finally:
        db_conn.DB_PATH = prev_path
        if prev_env is None:
            os.environ.pop("GLASSDRAW_DB", None)
        else:
            os.environ["GLASSDRAW_DB"] = prev_env


def client():
    from fastapi.testclient import TestClient

    from backend.main import app

    return TestClient(app)


def login(cli, username: str = "op01", password: str = "op01") -> str:
    r = cli.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def conn():
    import backend.db.connection as db_conn

    return db_conn.get_connection()


def fetch_one(sql: str, params: tuple = ()) -> dict:
    import backend.db.connection as db_conn

    c = conn()
    try:
        row = db_conn.fetch_one(c, sql, params)
        assert row is not None, f"no row for {sql} {params}"
        return row
    finally:
        c.close()


def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    import backend.db.connection as db_conn

    c = conn()
    try:
        return db_conn.fetch_all(c, sql, params)
    finally:
        c.close()


def lot(lot_code: str = "T-08") -> dict:
    return fetch_one("SELECT * FROM ship_lots WHERE lot_code = ?", (lot_code,))


def lot_id(lot_code: str = "T-08") -> int:
    return int(lot(lot_code)["id"])


def latest_gauge_id(cli, token: str, sample_tube_no: str, slot_code: str = "K-A01") -> int:
    r = cli.get(
        "/api/v1/gauges/wall",
        params={"kiln_slot": slot_code},
        headers=auth(token),
    )
    assert r.status_code == 200, r.text
    rows = [x for x in r.json()["items"] if x["sample_tube_no"] == sample_tube_no]
    assert rows, f"no gauge row for {sample_tube_no}"
    return int(rows[0]["id"])


def make_slot_gauges_release_ready(cli, token: str, slot_code: str = "K-A01") -> None:
    """Return/re-measure every sample so the slot has no pending bad read."""
    # Re-read ST-4408, which the fixture seeds as an empty (bad) read.
    r = cli.post(
        "/api/v1/gauges/wall",
        headers=auth(token),
        json={
            "sample_tube_no": "ST-4408",
            "kiln_slot_code": slot_code,
            "measured_mm": 1.46,
            "gauge_reading_ok": True,
        },
    )
    assert r.status_code == 200, r.text
    new_id = int(r.json()["gauge"]["id"])
    assert cli.post(f"/api/v1/gauges/wall/{new_id}/return", headers=auth(token)).status_code == 200

    # Mark the remaining pending samples returned.
    r = cli.get("/api/v1/gauges/wall", params={"kiln_slot": slot_code}, headers=auth(token))
    rows = r.json()["items"]
    seen: set[str] = set()
    for row in rows:
        if row["sample_tube_no"] in seen:
            continue
        seen.add(row["sample_tube_no"])
        if not row["sample_returned"]:
            assert (
                cli.post(f"/api/v1/gauges/wall/{row['id']}/return", headers=auth(token)).status_code
                == 200
            )
