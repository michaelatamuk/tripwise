"""TW 4.0 memory_proposal workflow and consent lifecycle tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import memory_service, sample_v2, store
from services.agent import evidence as evidence_service, proposals as proposal_service
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "test-key")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_memory"), label="Created", source="manual")
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def test_memory_proposal_requires_approval_dedupes_and_undoes(client):
    r = client.post("/api/trips/t_memory/agent/missions", json={
        "kind": "memory_proposal",
        "goal": {"key": "window_seat", "value": "Prefer window seats"},
    })
    assert r.status_code == 200, r.text
    mission = r.json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "memory_proposal" and prop["status"] == "pending"
    assert prop["confidence"] == "high"
    assert prop["evidenceIds"]
    ev = evidence_service.get_evidence("t_memory", prop["evidenceIds"][0])
    assert ev["provider"] == "local_profile" and ev["method"] == "explicit_user_request"
    assert any(c.get("kind") == "memory" for c in prop["diff"]["changes"])
    # No memory saved before explicit approval; trip revision unchanged.
    assert not any(m["key"] == "window_seat" for m in memory_service.list_memories())
    assert store.get_trip_state("t_memory")["revisionSeq"] == 1

    # Repeat run returns same pending proposal (dedupe by memory key/value).
    again = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert again.status_code == 200 and again.json()["proposal"]["id"] == prop["id"]

    ap = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": prop["baseRevisionSeq"],
    })
    assert ap.status_code == 200, ap.text
    approved = ap.json()
    assert approved["status"] == "approved" and approved["alreadyApplied"] is False
    saved = next(m for m in memory_service.list_memories() if m["key"] == "window_seat")
    assert saved["value"] == "Prefer window seats" and saved["enabled"]
    assert store.get_trip_state("t_memory")["revisionSeq"] == 1
    # Duplicate approve is idempotent.
    ap2 = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                            base_revision_seq=prop["baseRevisionSeq"])
    assert ap2["alreadyApplied"] is True
    # Undo removes the consent memory.
    undone = client.post(f"/api/agent/proposals/{prop['id']}/undo", json={})
    assert undone.status_code == 200 and undone.json()["status"] == "undone"
    assert not any(m["key"] == "window_seat" for m in memory_service.list_memories())


def test_memory_proposal_derives_from_keywords_and_reports_noop(client):
    r = client.post("/api/trips/t_memory/agent/missions", json={
        "kind": "memory_proposal", "goal": {"text": "Remember vegetarian-friendly dining"},
    })
    mission = r.json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200 and rr.json()["status"] == "proposal_created"
    prop = rr.json()["proposal"]
    assert "vegetarian_friendly_dining" in prop["patch"]["memory"]["key"]
    assert prop["confidence"] == "high"
    # After approval, same suggestion is an honest no_proposal.
    proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                      base_revision_seq=prop["baseRevisionSeq"])
    rr2 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr2.status_code == 200 and rr2.json()["status"] == "no_proposal"
    assert "already saved" in rr2.json()["reason"].lower()
    # Unparseable text gives no proposal and does not mutate memory.
    m2 = client.post("/api/trips/t_memory/agent/missions", json={
        "kind": "memory_proposal", "goal": {"text": "blah"},
    }).json()["mission"]
    rr3 = client.post(f"/api/agent/missions/{m2['id']}/run", json={})
    assert rr3.status_code == 200 and rr3.json()["status"] == "no_proposal"
    assert "tell me what preference" in rr3.json()["reason"].lower()


def test_memory_proposal_capability_disabled_without_model_key(env, monkeypatch, client):
    from services.agent import config as agent_config
    monkeypatch.delenv("OPENJIUWEN_API_KEY", raising=False)
    monkeypatch.setattr(agent_config.settings, "openjiuwen_api_key", "")
    caps = client.get("/api/agent/capabilities").json()["capabilities"]
    assert caps["memory_proposal"]["state"] == "disabled"
    r = client.post("/api/trips/t_memory/agent/missions", json={
        "kind": "memory_proposal", "goal": {"key": "k", "value": "v"},
    })
    assert r.status_code == 409 and r.json()["error"]["code"] == "capability_unavailable"
