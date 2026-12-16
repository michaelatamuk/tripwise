"""TW 4.0 on-demand translation proposal for already-saved trip text."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
from services.agent import evidence as evidence_service, proposals as proposal_service, translation
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_tr"), label="Created", source="manual")
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def test_translation_proposal_requires_approval_and_undo_restores(client, monkeypatch):
    monkeypatch.setattr(translation, "_model_available", lambda: True)
    seen = {}

    async def fake_translate(texts, language):
        seen["language"] = language
        seen["keys"] = set(texts.keys())
        return {k: f"[{language}] {v[:120]}" for k, v in texts.items()}

    monkeypatch.setattr(translation, "_translate_via_model", fake_translate)
    original = store.get_trip_state("t_tr")
    orig_title = original["itinerary"]["days"][0]["title"]
    orig_activity = original["itinerary"]["days"][0]["items"][0]["activity"]

    r = client.post("/api/trips/t_tr/translate", json={"language": "ru"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "plan_edit" and prop["status"] == "pending"
    assert prop["patch"]["ops"][0]["op"] == "translate_content"
    assert seen["language"] == "ru"
    assert "itinerary.days.0.title" in seen["keys"]
    assert "itinerary.days.0.items.0.activity" in seen["keys"]
    ev = evidence_service.get_evidence("t_tr", prop["evidenceIds"][0])
    assert ev["provider"] == "translator" and ev["method"] == "model_translation"
    # No mutation before explicit approval
    assert store.get_trip_state("t_tr")["itinerary"]["days"][0]["title"] == orig_title
    assert store.get_trip_state("t_tr")["revisionSeq"] == 1

    ap = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": prop["baseRevisionSeq"],
    })
    assert ap.status_code == 200, ap.text
    after = store.get_trip_state("t_tr")
    assert after["itinerary"]["days"][0]["title"] == f"[ru] {orig_title[:120]}"
    assert after["itinerary"]["days"][0]["items"][0]["activity"] == f"[ru] {orig_activity[:120]}"
    # Structured fields stay untouched
    assert after["itinerary"]["days"][0]["date"] == original["itinerary"]["days"][0]["date"]
    assert after["itinerary"]["days"][0]["items"][0]["time"] == original["itinerary"]["days"][0]["items"][0]["time"]
    assert after["selections"]["hotel"]["name"] == original["selections"]["hotel"]["name"]

    un = client.post(f"/api/agent/proposals/{prop['id']}/undo", json={})
    assert un.status_code == 200 and un.json()["status"] == "undone"
    restored = store.get_trip_state("t_tr")
    assert restored["itinerary"]["days"][0]["title"] == orig_title


def test_translation_unavailable_without_model_key_is_honest(client, monkeypatch):
    monkeypatch.setattr(translation, "_model_available", lambda: False)
    before = store.get_trip_state("t_tr")
    r = client.post("/api/trips/t_tr/translate", json={"language": "ru"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "translation_unavailable"
    assert store.get_trip_state("t_tr")["revisionSeq"] == before["revisionSeq"]


def test_translation_noop_and_bad_language(client, monkeypatch):
    monkeypatch.setattr(translation, "_model_available", lambda: True)
    r = client.post("/api/trips/t_tr/translate", json={"language": "de"})
    assert r.status_code == 422

    async def same_text(texts, language):
        return dict(texts)

    monkeypatch.setattr(translation, "_translate_via_model", same_text)
    r2 = client.post("/api/trips/t_tr/translate", json={"language": "en"})
    assert r2.status_code == 409 and r2.json()["error"]["code"] == "no_translation_needed"


def test_translation_ui_wired_and_localized():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    js = (root / "static" / "js" / "agent_panel.js").read_text(encoding="utf-8")
    assert "agentTranslateBtn" in js and "/translate`" in js
    assert "translation_unavailable" in js
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("agent.translateTitle", "agent.translateHint", "agent.translateBtn",
                "agent.translating", "agent.translationReady", "agent.translationUnavailable"):
        assert i18n.count(f'"{key}":') == 3, key
    svc = (root / "services" / "travel_info_service.py").read_text(encoding="utf-8")
    assert "official tourism board" in svc and "tourism_suffix" in svc
