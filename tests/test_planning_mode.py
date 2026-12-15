"""Saved trips keep their planning mode (Deep / Quick / Instant Preview)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from services import sample_v2, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    store.init_db()
    return tmp_path


def test_planning_mode_is_persisted_and_listed(env):
    from main import app
    state = sample_v2.build_sample_state("t_quick_mode")
    state["planningMode"] = "openjiuwen"
    with TestClient(app) as client:
        r = client.post("/api/trips", json={"state": state})
        assert r.status_code == 201
        body = r.json()["trip"]
        assert body["planningMode"] == "openjiuwen"
        trips = client.get("/api/trips").json()["trips"]
        row = next(t for t in trips if t["id"] == body["id"])
        assert row["planningMode"] == "openjiuwen"


def test_sample_trip_is_marked_instant_preview(env):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/trips/sample", json={})
        assert r.status_code == 201
        trips = client.get("/api/trips").json()["trips"]
        row = next(t for t in trips if t["id"] == "sample_bca_5d")
        assert row["planningMode"] == "sample"
