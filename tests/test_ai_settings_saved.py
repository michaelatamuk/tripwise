"""Settings UI model key/model/base URL saved to app_settings must be used by openJiuwen Native planning."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import openjiuwen_service, sample_v2, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.delenv("OPENJIUWEN_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    store.init_db()
    return tmp_path


def test_saved_settings_key_model_and_base_url_drive_native_planning(env, monkeypatch):
    # clear any config-level key so only saved Settings can provide it
    monkeypatch.setattr(openjiuwen_service.settings, "openjiuwen_api_key", "", raising=False)
    monkeypatch.setattr(openjiuwen_service.settings, "anthropic_api_key", "", raising=False)
    assert openjiuwen_service._resolve_api_key() == ""
    # emulate PUT /api/settings from the Settings UI
    store.set_setting("openjiuwen_api_key", "sk-test-saved-key")
    store.set_setting("openjiuwen_model", "deepseek-chat")
    store.set_setting("openjiuwen_base_url", "https://api.deepseek.com/anthropic")
    assert openjiuwen_service._resolve_api_key() == "sk-test-saved-key"
    model, base = openjiuwen_service._resolve_model_config()
    assert model == "deepseek-chat" and base == "https://api.deepseek.com/anthropic"
    # saved model/base override defaults; env key still works when no saved key is present
    store.set_setting("openjiuwen_model", "custom-model")
    store.set_setting("openjiuwen_base_url", "https://api.example.com/v1")
    model2, base2 = openjiuwen_service._resolve_model_config()
    assert model2 == "custom-model" and base2 == "https://api.example.com/v1"
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "env-key")
    assert openjiuwen_service._resolve_api_key() == "sk-test-saved-key"  # explicit UI key wins
    store.set_setting("openjiuwen_api_key", "")
    assert openjiuwen_service._resolve_api_key() == "env-key"  # blank saved key falls back to Render env


def test_settings_ui_hints_save_and_backend_uses_saved_key_end_to_end(env, monkeypatch):
    from main import app
    from fastapi.testclient import TestClient
    monkeypatch.setattr(openjiuwen_service.settings, "openjiuwen_api_key", "", raising=False)
    monkeypatch.setattr(openjiuwen_service.settings, "anthropic_api_key", "", raising=False)
    with TestClient(app) as client:
        # save via the same endpoint the Settings modal uses
        r = client.put("/api/settings", json={"settings": {
            "openjiuwen_api_key": "sk-render-saved",
            "openjiuwen_model": "deepseek-chat",
            "openjiuwen_base_url": "https://api.deepseek.com/anthropic",
        }})
        assert r.status_code == 200
        # masked response must not leak the key
        masked = r.json()["settings"]["openjiuwen_api_key"]
        assert isinstance(masked, dict) and masked.get("set") is True and "sk-render-saved" not in str(masked)
        # test-connection with no body key now works from saved settings (mocked probe)
        import routers.trips as rt
        seen = {}
        def fake_probe(base, key, model):
            seen.update({"base": base, "key": key, "model": model})
            return True, 42, "Connection OK"
        monkeypatch.setattr(rt, "_probe_quick_connection", fake_probe)
        tr = client.post("/api/settings/test-connection", json={"mode": "quick"})
        assert tr.status_code == 200 and tr.json()["ok"] is True
        assert seen["key"] == "sk-render-saved" and seen["model"] == "deepseek-chat"
        # native planning resolves the saved key too
        assert openjiuwen_service._resolve_api_key() == "sk-render-saved"
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ui = (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "click Save connections so planning uses it" in ui
