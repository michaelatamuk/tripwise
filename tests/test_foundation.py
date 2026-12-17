"""Phase A foundation tests: clock, sample v2, SQLite store, Patch Engine, Checker, API."""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, clock, evidence, patch_engine, sample_v2, store
from services.errors import LockedConflictError, PatchError, StaleRevisionError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db = tmp_path / "tripwise.db"
    monkeypatch.setenv("TRIPWISE_DB", str(db))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _sample(trip_id="t_sample"):
    return sample_v2.build_sample_state(trip_id)


def test_clock_and_sample_dates_and_budget(env):
    assert clock.iso() == "2027-06-05T10:00:00Z"
    st = _sample()
    assert st["dateFrom"] == "2027-06-12"
    assert st["dateTo"] == "2027-06-16"
    assert len(st["itinerary"]["days"]) == 5
    assert st["itinerary"]["days"][2]["date"] == "2027-06-14"  # Monday
    summary = checker.compute_budget_summary(st)
    assert summary["selected"] == 2820
    assert summary["booked"] == 2820
    assert summary["cityTax"] == 60
    assert summary["allIn"] == 3580
    assert summary["over"] == 180
    assert summary["remaining"] == -180
    assert summary["flights"] == 640
    assert summary["hotels"] == 1680
    assert summary["carRental"] == 240
    assert summary["attractions"] == 260
    assert summary["onsite"] == 700


def test_checker_finds_all_seeded_issues_with_evidence(env):
    st = _sample()
    findings = checker.run_checks(st)
    rules = {f["ruleId"] for f in findings}
    assert {"BUDGET-MATH", "SCHEDULE-OVERLAP", "OPENING-HOURS",
            "WEATHER-RISK", "FIT-CONSTRAINT", "EVIDENCE"} <= rules
    assert any(f["ruleId"] == "BUDGET-MATH" and f["severity"] == "blocker" for f in findings)
    assert any(f["ruleId"] == "OPENING-HOURS" and "d3-born" in f["affectedItemIds"] for f in findings)
    assert any(f["ruleId"] == "WEATHER-RISK" and "d2-park" in f["affectedItemIds"] for f in findings)
    assert any(f["ruleId"] == "FIT-CONSTRAINT" and "d3-dinner" in f["affectedItemIds"] for f in findings)
    assert any(f["ruleId"] == "FIT-CONSTRAINT" and "walking" in f["title"].lower() for f in findings)
    assert all(f["evidence"] for f in findings)
    assert checker.score_findings(findings) < 100
    # Each fix patch must be valid against Patch Engine
    for idx, f in enumerate(findings):
        if f.get("fixable") and f.get("fixPatch"):
            tid = store.create_trip(_sample(f"t_fix_{idx}"))["id"]
            res = patch_engine.preview_patch(tid, f["fixPatch"])
            assert res["status"] == "preview"


def test_clean_fixture_has_no_blockers(env):
    st = _sample()
    # remove seeded issues: enough budget, no closed/rainy/timed conflicts, veg dinners, no outdoor walking overload
    st["budget"]["total"] = 5000
    st["weatherSnapshot"] = {}
    st["itinerary"]["days"][1]["items"] = [i for i in st["itinerary"]["days"][1]["items"] if i["id"] not in ("d2-park", "d2-beach")]
    st["itinerary"]["days"][2]["items"] = [i for i in st["itinerary"]["days"][2]["items"] if i["id"] != "d3-born"]
    for it in st["itinerary"]["days"][2]["items"]:
        if it["id"] == "d3-dinner":
            it["notes"] = "Vegetarian menu available"
    findings = checker.run_checks(st)
    assert not any(f["severity"] == "blocker" for f in findings)
    assert not any(f["ruleId"] in ("SCHEDULE-OVERLAP", "OPENING-HOURS", "WEATHER-RISK") for f in findings)


def test_claims_guard_requires_url_and_timestamp(env):
    bad = {"field": "x", "value": "1", "sourceType": "official", "sourceUrl": "not-a-url", "checkedAt": "", "method": ""}
    assert evidence.validate_claim(bad)["sourceType"] == "estimate"
    ok = {"field": "x", "value": "1", "sourceType": "official",
          "sourceUrl": "https://example.com/x", "checkedAt": "2027-06-05T10:00:00Z", "method": "snapshot"}
    assert evidence.validate_claim(ok)["sourceType"] == "official"
    assert evidence.is_verified(ok)
    claims = evidence.build_claims(_sample())
    cov = evidence.coverage(claims)
    assert cov["total"] == 6
    assert cov["verified"] == 1
    assert cov["percent"] == 17


def test_store_crud_revisions_undo_export_import_backup(env):
    st = _sample()
    trip = store.create_trip(st, label="Sample loaded", source="sample")
    tid = trip["id"]
    assert store.get_trip_state(tid)["revisionSeq"] == 1
    assert len(store.list_trips()) == 1
    # save revision 2
    st2 = copy.deepcopy(store.get_trip_state(tid))
    st2.pop("revisionSeq")
    st2["title"] = "Renamed trip"
    res = store.save_trip(tid, st2, label="Rename", source="manual", base_revision_seq=1)
    assert res["revision"]["seq"] == 2
    # stale base rejected
    with pytest.raises(StaleRevisionError) as ei:
        store.save_trip(tid, st2, label="Stale", base_revision_seq=1)
    assert ei.value.status_code == 409
    # undo restores title but creates revision 3
    undone = store.undo_trip(tid)
    assert undone["trip"]["title"] == "Barcelona & Costa Brava"
    assert undone["revision"]["seq"] == 3
    # restore revision 2
    revs = store.list_revisions(tid)
    rev2 = next(r for r in revs if r["seq"] == 2)
    restored = store.restore_revision(tid, rev2["id"])
    assert restored["trip"]["title"] == "Renamed trip"
    # duplicate/delete
    dup = store.duplicate_trip(tid)
    assert dup["id"] != tid and "(copy)" in dup["title"]
    store.delete_trip(dup["id"])
    # export/import roundtrip
    exp = store.export_trip(tid)
    imp = store.import_trip(exp)
    assert imp["id"] != tid
    assert imp["title"] == exp["trip"]["title"]
    assert imp["budget"] == exp["trip"]["budget"]
    assert len(imp["itinerary"]["days"]) == 5
    # backup/restore
    backup = store.export_backup()
    assert len(backup["trips"]) >= 2
    restored_b = store.restore_backup(backup)
    assert restored_b["tripsRestored"] == len(backup["trips"])
    settings_before = store.get_settings()
    store.set_setting("homeCity", "Paris")
    store.upsert_memory({"key": "avoid_rental_car", "value": "prefer trains", "confidence": 0.9})
    backup2 = store.export_backup()
    assert any(m["key"] == "avoid_rental_car" for m in backup2["memories"])


def test_patch_engine_apply_locks_undo_and_validation(env):
    tid = store.create_trip(_sample())["id"]
    # hotel swap lowers budget
    patch = {
        "label": "Swap hotel to Casa Fuster", "source": "manual",
        "ops": [{"op": "swap_hotel", "fields": {
            "name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360,
        }}],
    }
    res = patch_engine.apply_patch(tid, patch)
    assert res["status"] == "applied"
    assert res["trip"]["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    assert checker.compute_budget_summary(res["trip"])["allIn"] == 3260
    assert res["diff"]["moneyDelta"] == -320
    assert res["revisionSeq"] == 2
    # locked hotel conflict
    st = store.get_trip_state(tid)
    st.pop("revisionSeq")
    st["locks"]["hotel"] = True
    store.save_trip(tid, st, label="Lock hotel", source="manual")
    with pytest.raises(LockedConflictError) as ei:
        patch_engine.apply_patch(tid, patch)
    assert ei.value.status_code == 409 and ei.value.code == "locked_conflict"
    # unlock and undo to previous applied state's revision? set lock false first
    st = store.get_trip_state(tid)
    st.pop("revisionSeq")
    st["locks"]["hotel"] = False
    store.save_trip(tid, st, label="Unlock hotel", source="manual")
    # schedule fix (Day 2)
    sched = {
        "label": "Fix Day 2 timing", "source": "review",
        "ops": [
            {"op": "update_item", "dayIndex": 1, "itemId": "d2-park", "fields": {"time": "12:00", "endTime": "13:30"}},
            {"op": "update_item", "dayIndex": 1, "itemId": "d2-lunch", "fields": {"time": "13:45", "endTime": "14:45"}},
        ],
    }
    r2 = patch_engine.apply_patch(tid, sched)
    assert r2["status"] == "applied"
    park = next(i for i in r2["trip"]["itinerary"]["days"][1]["items"] if i["id"] == "d2-park")
    assert park["time"] == "12:00" and park["endTime"] == "13:30" and park["durationMin"] == 90
    # weather swap fix (d2-park update)
    weather_patch = {
        "label": "Swap Park Guell to Casa Batllo", "source": "review",
        "ops": [{"op": "update_item", "dayIndex": 1, "itemId": "d2-park", "fields": {
            "activity": "Casa Batlló visit", "lat": 41.3917, "lng": 2.1649, "cost": 35,
            "tags": ["indoor", "kid-friendly", "paid"], "time": "11:15", "endTime": "12:30",
        }}],
    }
    r3 = patch_engine.apply_patch(tid, weather_patch)
    assert r3["trip"]["itinerary"]["days"][1]["items"][1]["activity"] == "Casa Batlló visit"
    # undo restores previous revision state (activity back to Park Güell)
    undone = store.undo_trip(tid)
    park_back = next(i for i in undone["trip"]["itinerary"]["days"][1]["items"] if i["id"] == "d2-park")
    assert "Park Güell" in park_back["activity"]
    # noop rejected
    cur = store.get_trip_state(tid)
    with pytest.raises(PatchError) as ei:
        patch_engine.apply_patch(tid, {"label": "Noop", "ops": [
            {"op": "update_dates", "fields": {"dateFrom": cur["dateFrom"], "dateTo": cur["dateTo"]}}
        ]})
    assert ei.value.code == "noop"
    # invalid unknown field rejected
    with pytest.raises(PatchError):
        patch_engine.apply_patch(tid, {"label": "Bad", "ops": [
            {"op": "update_item", "dayIndex": 0, "itemId": "d1-gothic", "fields": {"hack": "x"}}
        ]})
    # locked flight blocks flight op
    with pytest.raises(LockedConflictError):
        patch_engine.apply_patch(tid, {"label": "Flight", "ops": [
            {"op": "update_flight", "fields": {"price": 100}}
        ]})
    # budget cut 15% canonical patch
    cut = {
        "label": "Cut budget 15%", "source": "sample",
        "ops": [
            {"op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360}},
            {"op": "update_car", "fields": {"pricePerDay": 45, "days": 4}},
            {"op": "remove_item", "itemId": "d3-picasso"},
            {"op": "update_budget", "fields": {"onsite": 543}},
        ],
    }
    base = copy.deepcopy(_sample("t_sample2"))
    tid2 = store.create_trip(base)["id"]
    cut_res = patch_engine.apply_patch(tid2, cut)
    assert checker.compute_budget_summary(cut_res["trip"])["allIn"] == 3043
    # update dates validation
    with pytest.raises(PatchError):
        patch_engine.apply_patch(tid2, {"label": "Bad dates", "ops": [
            {"op": "update_dates", "fields": {"dateFrom": "2027-06-16", "dateTo": "2027-06-12"}}
        ]})
    # get checklist count etc
    with pytest.raises(PatchError):
        patch_engine.apply_patch(tid2, {"label": "Bad time", "ops": [
            {"op": "update_item", "itemId": "d1-dinner", "fields": {"time": "25:99"}}
        ]})


def test_api_trip_lifecycle_and_errors(client):
    r = client.post("/api/trips", json={"title": "My draft", "origin": "Paris", "destination": "Rome", "budget": 1200})
    assert r.status_code == 201
    trip = r.json()["trip"]
    tid = trip["id"]
    assert trip["title"] == "My draft"
    assert client.get("/api/trips").json()["trips"][0]["id"] == tid
    assert client.get(f"/api/trips/{tid}").status_code == 200
    # save revision via PUT
    st = client.get(f"/api/trips/{tid}").json()["trip"]
    st.pop("revisionSeq")
    st["title"] = "My Rome trip"
    r = client.put(f"/api/trips/{tid}", json={"state": st, "baseRevisionSeq": 1, "label": "Rename"})
    assert r.status_code == 200 and r.json()["revision"]["seq"] == 2
    # stale error shape
    r = client.put(f"/api/trips/{tid}", json={"state": st, "baseRevisionSeq": 1})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "stale_revision"
    # revisions, undo
    assert len(client.get(f"/api/trips/{tid}/revisions").json()["revisions"]) == 2
    r = client.post(f"/api/trips/{tid}/undo")
    assert r.status_code == 200 and r.json()["trip"]["title"] == "My draft"
    # export/import
    exp = client.get(f"/api/trips/{tid}/export").json()
    imp = client.post("/api/trips/import", json=exp)
    assert imp.status_code == 201 and imp.json()["trip"]["id"] != tid
    # invalid import
    assert client.post("/api/trips/import", json={"bad": 1}).status_code == 422
    # sample + checks + claims + patch API (seeded fixture for evidence claims)
    r = client.post("/api/trips/sample?clean=0")
    assert r.status_code == 201
    sid = r.json()["trip"]["id"]
    assert sid == "sample_bca_5d"
    checks = client.get(f"/api/trips/{sid}/checks").json()
    assert checks["score"] < 100 and checks["findings"]
    claims = client.get(f"/api/trips/{sid}/claims").json()
    assert claims["coverage"]["verified"] == 1
    patch = {"label": "Swap hotel", "ops": [{"op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360}}]}
    r = client.post(f"/api/trips/{sid}/patches/apply", json={"patch": patch, "baseRevisionSeq": 1})
    assert r.status_code == 200 and r.json()["status"] == "applied"
    assert r.json()["trip"]["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    # conflict error shape on lock
    st = client.get(f"/api/trips/{sid}").json()["trip"]
    st.pop("revisionSeq")
    st["locks"]["hotel"] = True
    client.put(f"/api/trips/{sid}", json={"state": st, "baseRevisionSeq": 2})
    r = client.post(f"/api/trips/{sid}/patches/apply", json={"patch": patch})
    assert r.status_code == 409 and r.json()["error"]["code"] == "locked_conflict"
    # claims recheck/get + settings masking
    r = client.put("/api/settings", json={"settings": {"homeCity": "Paris", "openjiuwen_api_key": "sk-secret-1234"}})
    assert r.status_code == 200
    assert "sk-secret" not in r.text
    assert r.json()["settings"]["openjiuwen_api_key"]["masked"].endswith("1234")
    g = client.get("/api/settings").json()["settings"]
    assert g["homeCity"] == "Paris" and g["openjiuwen_api_key"]["set"] is True
    # sample preview + duplicate + delete + backup
    assert client.get("/api/sample/v2").json()["trip"]["title"] == "Barcelona & Costa Brava"
    dup = client.post(f"/api/trips/{sid}/duplicate", json={})
    assert dup.status_code == 201
    backup = client.get("/api/backup").json()
    assert len(backup["trips"]) >= 2
    assert client.delete(f"/api/trips/{tid}").status_code == 204
    assert client.get(f"/api/trips/{tid}").status_code == 404


def test_import_memories_and_delete_cascade(env, client):
    r = client.post("/api/trips/sample")
    sid = r.json()["trip"]["id"]
    # memory helper via store
    m = store.upsert_memory({"key": "vegetarian", "value": "prefer vegetarian restaurants", "confidence": 0.9})
    assert store.list_memories()[0]["key"] == "vegetarian"
    with pytest.raises(Exception):
        store.upsert_memory({"key": ""})
    store.delete_memory(m["id"])
    assert store.list_memories() == []
    # cascade deletes revisions
    assert store.row_count("trip_revisions") >= 1
    store.delete_trip(sid)
    assert store.row_count("trips") == 0
    assert store.row_count("trip_revisions") == 0
