"""TW 4.0 evidence, verifier and proposal lifecycle tests (M1.3/M1.6/M1.7 start)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import auth_service, clock, sample_v2, store
from services.agent import evidence as evidence_service, proposals as proposal_service
from services.errors import TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _sample_trip(trip_id="t_prop"):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    return trip_id


def _hotel_patch():
    return {
        "label": "Swap hotel to Casa Fuster",
        "summary": "Swap Hotel Arts for Casa Fuster and save money.",
        "ops": [{"op": "swap_hotel", "fields": {
            "name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360,
        }}],
    }


def _weather_evidence(tid, *, source_type="live", source_url="https://api.open-meteo.com/v1/forecast?x=1",
                      method="provider_fetch", freshness=3600):
    return evidence_service.mint_evidence(
        tid, provider="open-meteo", source_type=source_type, source_url=source_url,
        label="Forecast — Barcelona", value="70% rain, 14°C",
        raw={"rainProb": 70, "tempC": 14}, method=method, freshness_seconds=freshness,
    )


def test_evidence_honesty_rules(env):
    tid = _sample_trip("t_evd")
    ev = _weather_evidence(tid)
    assert ev["id"].startswith("evd_") and ev["sourceType"] == "live"
    assert ev["expiresAt"] is not None
    assert evidence_service.get_evidence(tid, ev["id"])["value"].startswith("70%")
    # live needs URL proof
    with pytest.raises(TripWiseError) as exc:
        _weather_evidence(tid, source_url=None)
    assert exc.value.code == "invalid_evidence"
    # manual entry cannot claim live
    with pytest.raises(TripWiseError) as exc:
        _weather_evidence(tid, method="manual_entry")
    assert exc.value.code == "invalid_evidence"
    # manual flight status is official, not live
    manual = evidence_service.mint_evidence(
        tid, provider="manual_user", source_type="official", label="Flight status", value="Delayed 45 min",
        method="manual_entry", source_url=None,
    )
    assert manual["sourceType"] == "official" and manual["sourceUrl"] is None
    # cross-trip evidence reference fails
    other = _sample_trip("t_evd_other")
    with pytest.raises(TripWiseError):
        evidence_service.get_evidence_many(other, [ev["id"]])


def test_create_proposal_verifies_and_keeps_trip_unchanged(env):
    tid = _sample_trip("t_prp")
    ev = _weather_evidence(tid)
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), evidence_ids=[ev["id"]], kind="plan_edit")
    assert prop["id"].startswith("prp_") and prop["status"] == "pending"
    assert prop["confidence"] == "high"
    assert prop["impact"]["requiresApproval"] is True
    assert prop["impact"]["moneyDelta"] == -320
    assert prop["previewHash"].startswith("sha256:")
    assert ev["id"] in prop["evidenceIds"]
    assert "Forecast" in prop["why"]
    # no mutation before approval
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    # identical pending proposal is deduped
    again = proposal_service.create_proposal(tid, patch=_hotel_patch(), evidence_ids=[ev["id"]], kind="plan_edit")
    assert again["id"] == prop["id"] and again["deduped"] is True
    # invalid patch rejected deterministically
    with pytest.raises(TripWiseError):
        proposal_service.create_proposal(tid, patch={"label": "Empty", "ops": []}, kind="plan_edit")


def test_locked_patch_rejected(env):
    tid = _sample_trip("t_locked")
    st = store.get_trip_state(tid)
    st.pop("revisionSeq", None)
    st["locks"]["hotel"] = True
    store.save_trip(tid, st, label="Lock hotel", source="manual")
    with pytest.raises(TripWiseError) as exc:
        proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    assert exc.value.code == "locked_conflict"


def test_approve_requires_binding_and_applies_once(env, client):
    tid = _sample_trip("t_approve")
    ev = _weather_evidence(tid)
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), evidence_ids=[ev["id"]], kind="plan_edit")

    # list API
    lst = client.get(f"/api/trips/{tid}/agent/proposals")
    assert lst.status_code == 200 and lst.json()["counts"]["pending"] == 1

    r = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": "sha256:wrong", "baseRevisionSeq": 1,
    })
    assert r.status_code == 409 and r.json()["error"]["code"] == "preview_mismatch"

    r = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": 2,
    })
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_proposal"

    r = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": 1, "idempotencyKey": "k1",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "approved" and body["alreadyApplied"] is False
    assert body["revisionSeq"] == 2
    st = store.get_trip_state(tid)
    assert st["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    assert st["revisionSeq"] == 2

    # duplicate approval is idempotent and doesn't add a revision
    r2 = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": 1, "idempotencyKey": "k1",
    })
    assert r2.status_code == 200 and r2.json()["alreadyApplied"] is True
    assert store.get_trip_state(tid)["revisionSeq"] == 2

    # undo when current revision matches restores previous state via new revision
    ru = client.post(f"/api/agent/proposals/{prop['id']}/undo", json={"idempotencyKey": "u1"})
    assert ru.status_code == 200 and ru.json()["status"] == "undone"
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    assert store.get_trip_state(tid)["revisionSeq"] == 3


def test_concurrent_double_approve_applies_once_and_returns_idempotent(env):
    from concurrent.futures import ThreadPoolExecutor
    tid = _sample_trip("t_concurrent_approve")
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")

    def call(_i):
        return proposal_service.approve_proposal(
            prop["id"], preview_hash=prop["previewHash"],
            base_revision_seq=prop["baseRevisionSeq"], idempotency_key="same",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(call, range(4)))
    assert all(r["status"] == "approved" for r in results)
    assert sum(1 for r in results if r.get("alreadyApplied") is False) == 1
    assert all(r.get("revisionId") for r in results)
    state = store.get_trip_state(tid)
    assert state["revisionSeq"] == 2
    assert state["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    assert proposal_service.get_proposal(prop["id"])["status"] == "approved"


def test_approve_vs_edit_race_maps_stale_and_releases_claim(env, monkeypatch):
    from services.agent import verifier
    tid = _sample_trip("t_approve_race")
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    original = verifier.verify_patch

    def racing_verify(trip_id, patch, **kwargs):
        result = original(trip_id, patch, **kwargs)
        st = store.get_trip_state(tid)
        st.pop("revisionSeq", None)
        st["title"] = "Race edit by user"
        store.save_trip(tid, st, label="Race edit", source="manual")
        return result

    monkeypatch.setattr(verifier, "verify_patch", racing_verify)
    with pytest.raises(TripWiseError) as exc:
        proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                          base_revision_seq=prop["baseRevisionSeq"])
    assert exc.value.code == "stale_proposal" and exc.value.status_code == 409
    assert proposal_service.get_proposal(prop["id"])["status"] == "stale"
    st = store.get_trip_state(tid)
    assert st["revisionSeq"] == 2 and st["title"] == "Race edit by user"
    assert st["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"


def test_apply_validation_failure_returns_proposal_to_pending(env, monkeypatch):
    from services import patch_engine
    tid = _sample_trip("t_apply_fail_reset")
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    original = patch_engine.apply_patch

    def locked_fail(trip_id, patch, **kwargs):
        raise TripWiseError("Locked during apply", code="locked_conflict", status_code=409)

    monkeypatch.setattr(patch_engine, "apply_patch", locked_fail)
    with pytest.raises(TripWiseError) as exc:
        proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                          base_revision_seq=prop["baseRevisionSeq"])
    assert exc.value.code == "locked_conflict"
    assert proposal_service.get_proposal(prop["id"])["status"] == "pending"
    monkeypatch.setattr(patch_engine, "apply_patch", original)
    retried = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                                base_revision_seq=prop["baseRevisionSeq"])
    assert retried["status"] == "approved" and retried["alreadyApplied"] is False


def test_stale_proposal_and_undo_conflict(env):
    tid = _sample_trip("t_stale")
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    # apply the same hotel change manually -> trip revision moves on
    from services import patch_engine
    patch_engine.apply_patch(tid, _hotel_patch())
    with pytest.raises(TripWiseError) as exc:
        proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"], base_revision_seq=1)
    assert exc.value.code == "stale_proposal"
    assert proposal_service.get_proposal(prop["id"])["status"] == "stale"

    # undo conflict: apply proposal, then make a later user edit
    tid2 = _sample_trip("t_undo_conflict")
    prop2 = proposal_service.create_proposal(tid2, patch=_hotel_patch(), kind="plan_edit")
    proposal_service.approve_proposal(prop2["id"], preview_hash=prop2["previewHash"], base_revision_seq=1)
    st = store.get_trip_state(tid2)
    st.pop("revisionSeq", None)
    st["title"] = "Edited after apply"
    store.save_trip(tid2, st, label="Later user edit", source="manual")
    with pytest.raises(TripWiseError) as exc:
        proposal_service.undo_proposal(prop2["id"])
    assert exc.value.code == "undo_conflict"
    assert store.get_trip_state(tid2)["title"] == "Edited after apply"


def test_daily_proposal_quota_is_per_trip_and_resets_next_day(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_PROPOSALS_PER_DAY", "1")
    tid = _sample_trip("t_prop_quota")
    tid2 = _sample_trip("t_prop_quota_other")
    first = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    with pytest.raises(TripWiseError) as exc:
        proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    assert exc.value.code == "quota_exceeded" and exc.value.status_code == 429
    assert exc.value.details["limit"] == 1 and exc.value.details["used"] == 1
    # Other trips keep their own quota.
    proposal_service.create_proposal(tid2, patch=_hotel_patch(), kind="plan_edit")
    # Next UTC day resets.
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-06T00:01:00Z")
    p2 = _hotel_patch()
    p2["ops"][0]["fields"]["name"] = "Casa Fuster Hotel 2"
    prop = proposal_service.create_proposal(tid, patch=p2, kind="plan_edit")
    assert prop["status"] == "pending" and prop["id"] != first["id"]


def test_reject_proposal_and_viewer_forbidden(env, client):
    tid = _sample_trip("t_reject")
    prop = proposal_service.create_proposal(tid, patch=_hotel_patch(), kind="plan_edit")
    r = client.post(f"/api/agent/proposals/{prop['id']}/reject", json={"reason": "Keep Hotel Arts"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert proposal_service.get_proposal(prop["id"])["rejectReason"] == "Keep Hotel Arts"
    with pytest.raises(TripWiseError) as exc:
        proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"], base_revision_seq=1)
    assert exc.value.status_code == 409

    # Viewer cannot approve/ reject/ undo.
    tid2 = _sample_trip("t_viewer_prop")
    prop2 = proposal_service.create_proposal(tid2, patch=_hotel_patch(), kind="plan_edit")
    owner = auth_service.verify_magic_link(auth_service.request_magic_link("own2@example.com")["devToken"])["sessionToken"]
    viewer = auth_service.verify_magic_link(auth_service.request_magic_link("view2@example.com")["devToken"])["sessionToken"]
    viewer_user = auth_service.get_user_by_session(viewer)
    # owner claims via GET
    client.cookies.set("tw_session", owner)
    assert client.get(f"/api/trips/{tid2}/agent/proposals").status_code == 200
    with store.tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?)",
            (tid2, viewer_user["id"], "viewer", clock.iso()),
        )
    client.cookies.set("tw_session", viewer)
    r = client.post(f"/api/agent/proposals/{prop2['id']}/approve", json={
        "previewHash": prop2["previewHash"], "baseRevisionSeq": 1,
    })
    assert r.status_code == 403
