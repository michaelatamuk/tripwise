"""P6-4 route-order + budget optimizer tests: deterministic proposals, feasibility, explainability, undo."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, optimizer_service, patch_engine, sample_v2, store
from services.errors import PatchError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_opt"), label="Created")
    return tmp_path


def _day(state, di):
    return (state["itinerary"]["days"][di].get("items") or [])


def test_route_optimizer_is_deterministic_explainable_and_preserves_time_windows(env):
    state = store.get_trip_state("t_opt")
    r1 = optimizer_service.build_day_route_proposal(state, 1)
    r2 = optimizer_service.build_day_route_proposal(state, 1)
    assert r1["status"] == "proposal" and r1["proposal"]["source"] == "optimizer"
    assert [op["op"] for op in r1["proposal"]["ops"]].count("reorder_items") == 1
    assert [op for op in r1["proposal"]["ops"] if op["op"] == "reorder_items"] == [op for op in r2["proposal"]["ops"] if op["op"] == "reorder_items"]
    assert r1["changes"] == r2["changes"] and r1["savedKm"] == r2["savedKm"] > 0
    assert r1["proposal"]["changes"] == r1["changes"] and "km" in r1["proposal"]["why"]
    assert any("estimate" in w.lower() for w in r1["proposal"]["warnings"])
    # preview via engine validates; apply changes order but keeps same items and time windows
    before = store.get_trip_state("t_opt")
    before_ids = [it["id"] for it in _day(before, 1)]
    before_windows = sorted((it.get("time"), it.get("endTime"), it.get("durationMin")) for it in _day(before, 1))
    prev = patch_engine.preview_patch("t_opt", r1["proposal"])
    assert prev["status"] == "preview"
    res = patch_engine.apply_patch("t_opt", r1["proposal"], base_revision_seq=1)
    after = res["trip"]
    after_items = _day(after, 1)
    after_ids = [it["id"] for it in after_items]
    assert sorted(after_ids) == sorted(before_ids) and after_ids != before_ids
    assert sorted((it.get("time"), it.get("endTime"), it.get("durationMin")) for it in after_items) == before_windows
    assert optimizer_service._path_km(after_items) <= optimizer_service._path_km(_day(before, 1)) + 1e-6
    # locked/booked positions elsewhere untouched (day 0 arrival stays first)
    assert _day(after, 0)[0]["id"] == _day(before, 0)[0]["id"] == "d1-arr"
    # undo restores the original order
    with TestClient(__import__("main").app) as client:
        undo = client.post("/api/trips/t_opt/undo", json={})
        assert undo.status_code == 200
        restored = store.get_trip_state("t_opt")
        assert [it["id"] for it in _day(restored, 1)] == before_ids


def test_route_optimizer_respects_locked_day_and_no_change_plan(env):
    state = store.get_trip_state("t_opt")
    state.pop("revisionSeq", None)
    state.setdefault("locks", {})["days"] = [1]
    store.save_trip("t_opt", state, label="Lock day 2", source="manual")
    st2 = store.get_trip_state("t_opt")
    res = optimizer_service.build_day_route_proposal(st2, 1)
    assert res["status"] == "no_change" and "locked" in res["summary"].lower()
    # locked/booked stops are never moved by reorder_items
    bad = {"id": "bad", "tripId": "t_opt", "label": "move locked", "source": "optimizer",
           "ops": [{"op": "reorder_items", "dayIndex": 0, "value": [it["id"] for it in reversed(_day(st2, 0))]}]}
    with pytest.raises(PatchError):
        patch_engine.preview_patch("t_opt", bad)


def test_budget_optimizer_trims_optional_attractions_and_fits_budget(env):
    state = store.get_trip_state("t_opt")
    s0 = checker.compute_budget_summary(state)
    assert s0["over"] == 180.0
    r1 = optimizer_service.build_budget_proposal(state)
    r2 = optimizer_service.build_budget_proposal(state)
    assert r1["status"] == "proposal" and r1["over"] == 180.0
    names = [op["value"]["name"] for op in r1["proposal"]["ops"]]
    assert names == [op["value"]["name"] for op in r2["proposal"]["ops"]]
    assert names == ["Sagrada Família", "Camp Nou Experience"]  # 104 + 92 >= 180, deterministic order
    assert r1["savings"] == 196.0 and r1["newRemaining"] == 16.0
    assert r1["proposal"]["deltas"]["money"] == -196.0
    assert all(c["kind"] == "attraction" and c["deltaMoney"] < 0 for c in r1["proposal"]["changes"])
    with TestClient(__import__("main").app) as client:
        prev = client.post("/api/trips/t_opt/optimize/budget/preview", json={})
        assert prev.status_code == 200 and prev.json()["status"] == "proposal"
        res = client.post("/api/trips/t_opt/patches/apply", json={"patch": r1["proposal"], "baseRevisionSeq": 1})
        assert res.status_code == 200
        after = store.get_trip_state("t_opt")
        assert [a["name"] for a in after["selections"]["attractions"]] == ["Park Güell Monumental Zone", "Girona Cathedral & Jewish Quarter"]
        s_after = checker.compute_budget_summary(after)
        assert s_after["allIn"] == 3384.0 and s_after["over"] == 0 and s_after["remaining"] == 16.0
        # undo brings back the attractions and overage
        undo = client.post("/api/trips/t_opt/undo", json={})
        assert undo.status_code == 200
        restored = store.get_trip_state("t_opt")
        assert len(restored["selections"]["attractions"]) == 4
        assert checker.compute_budget_summary(restored)["over"] == 180.0


def test_budget_optimizer_no_change_when_within_budget_or_all_optional_locked(env):
    state = store.get_trip_state("t_opt")
    st = {**state, "budget": {**(state.get("budget") or {}), "total": 5000}}
    res = optimizer_service.build_budget_proposal(st)
    assert res["status"] == "no_change" and "within budget" in res["summary"].lower()
    # Lock the flagship attraction: remaining optional attractions cannot cover $180
    st2 = store.get_trip_state("t_opt")
    st2.pop("revisionSeq", None)
    for it in _day(st2, 1):
        if it["id"] == "d2-sagrada":
            it["locked"] = True
    res2 = optimizer_service.build_budget_proposal(st2)
    assert res2["status"] == "no_change" and "optional paid attractions" in res2["summary"].lower()
    # removing a missing attraction raises a clear patch error
    with pytest.raises(PatchError):
        patch_engine._apply_op({"selections": {"attractions": []}, "itinerary": {"days": []}},
                               {"op": "remove_attraction", "itemId": "nope", "value": {"name": "Nope"}})
