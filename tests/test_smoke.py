from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
TEST_DB = str(ROOT / "data" / "test_glassdraw.db")

os.environ["GLASSDRAW_DB"] = TEST_DB

if TEST_DB and Path(TEST_DB).exists():
    Path(TEST_DB).unlink()

from backend.db.connection import init_database  # noqa: E402
from backend.main import app  # noqa: E402
from backend.stubs.registry import all_cut_names

init_database(force_seed=True)

client = TestClient(app)


def _login() -> str:
    r = client.post("/api/v1/auth/login", json={"username": "op01", "password": "op01"})
    assert r.status_code == 200
    return r.json()["token"]


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["service"] == "glassdraw"


def test_login_fail():
    r = client.post("/api/v1/auth/login", json={"username": "op01", "password": "wrong"})
    assert r.status_code == 401


def test_furnace_runs_authed():
    token = _login()
    r = client.get("/api/v1/furnace/runs", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()["items"]) >= 1


def test_wizard_validate_low_temp():
    token = _login()
    r = client.post(
        "/api/v1/furnace/wizard/validate",
        headers={"Authorization": f"Bearer {token}"},
        json={"step": 2, "payload": {"target_celsius": 1100}},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False


def test_anneal_curves():
    token = _login()
    r = client.get("/api/v1/anneal/runs/1/curves", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()["items"]) >= 1


def test_gauges_list():
    token = _login()
    r = client.get("/api/v1/gauges/wall", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert any(row.get("status_label") for row in r.json()["items"])


def test_shipping_slots():
    token = _login()
    r = client.get("/api/v1/shipping/slots", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()["items"]) >= 2


def test_mutex_slot_acquire():
    token = _login()
    r = client.post(
        "/api/v1/mutex/slot/acquire",
        headers={"Authorization": f"Bearer {token}"},
        json={"slot_code": "K-A01", "ttl_seconds": 60},
    )
    assert r.status_code == 200
    assert r.json().get("token")


def test_cut_stubs_count():
    assert len(all_cut_names()) == 15


def test_index_html():
    r = client.get("/")
    assert r.status_code == 200
    assert "玻璃拉管退火台" in r.text