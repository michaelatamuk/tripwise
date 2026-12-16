"""UX critique fixes: first-run mode readiness, recovery actions, welcome note, menu clickability."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    return tmp_path


def test_config_reports_mode_availability_and_smart_default(env, monkeypatch):
    from main import app
    from services import jiuwenswarm_service, openjiuwen_service

    async def no_gateway(force=False):
        return False

    async def yes_gateway(force=False):
        return True

    monkeypatch.setattr(jiuwenswarm_service, "is_available", no_gateway)
    monkeypatch.setattr(openjiuwen_service, "model_key_configured", lambda: False)
    with TestClient(app) as client:
        cfg = client.get("/api/config").json()
        assert cfg["modes"] == {"jiuwenswarm": {"available": False},
                                "openjiuwen": {"available": False},
                                "sample": {"available": True}}
        assert cfg["default_server_mode"] == "sample"

    monkeypatch.setattr(openjiuwen_service, "model_key_configured", lambda: True)
    with TestClient(app) as client:
        cfg2 = client.get("/api/config").json()
        assert cfg2["modes"]["openjiuwen"]["available"] is True
        assert cfg2["default_server_mode"] == "openjiuwen"

    monkeypatch.setattr(jiuwenswarm_service, "is_available", yes_gateway)
    with TestClient(app) as client:
        cfg3 = client.get("/api/config").json()
        assert cfg3["modes"]["jiuwenswarm"]["available"] is True
        assert cfg3["default_server_mode"] == "jiuwenswarm"


def test_first_run_recovery_ui_and_more_menu_assets():
    root = Path(__file__).resolve().parent.parent
    main = (root / "static" / "js" / "main_renderer.js").read_text(encoding="utf-8")
    assert "_applySmartDefaultMode" in main and "/api/config" in main
    helpers = (root / "static" / "js" / "render_helpers.js").read_text(encoding="utf-8")
    assert "continueWithInstantPreview()" in helpers and "openPlanningModeSettings()" in helpers
    assert "notice-actions" in helpers
    profile = (root / "static" / "js" / "phase_renderer_profile.js").read_text(encoding="utf-8")
    assert 'data-testid="welcome-note"' in profile and "previewFinishedTrip()" in profile
    nav = (root / "static" / "js" / "navigation.js").read_text(encoding="utf-8")
    assert "function continueWithInstantPreview" in nav and "function openPlanningModeSettings" in nav
    weather = (root / "static" / "js" / "weather_fetch.js").read_text(encoding="utf-8")
    assert "_positionMoreMenu" in weather and "position='fixed'" in weather
    workspace = (root / "static" / "css" / "workspace.css").read_text(encoding="utf-8")
    assert ".trip-more-menu{\n  position:fixed;z-index:3000" in workspace
    css = (root / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ".welcome-note" in css and ".notice-actions" in css
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("error.useInstantPreview", "error.openPlanningSettings",
                "profile.welcomeTitle", "profile.sampleBtn"):
        assert i18n.count(f'"{key}":') == 3, key
