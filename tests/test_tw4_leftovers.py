"""TW 4.0 leftover-closing checks: localization plumbing, Offline Pack text, shadow sign-off."""
import asyncio
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import offline_pack_service, sample_v2, store, travel_info_service
from services.agent import config as agent_config
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_leftovers"), label="Created", source="manual")
    return tmp_path


def test_offline_pack_chrome_localized_en_ru_he_zh(env):
    en = offline_pack_service.generate_offline_pack("t_leftovers")
    assert '<html lang="en" dir="ltr">' in en and "Trip wallet" in en and "Offline route schematic" in en
    ru = offline_pack_service.generate_offline_pack("t_leftovers", language="ru")
    assert '<html lang="ru" dir="ltr">' in ru
    assert "Кошелёк поездки" in ru and "Схема маршрута офлайн" in ru and "Приватность:" in ru
    assert "Trip wallet" not in ru and "Packing checklist" not in ru
    he = offline_pack_service.generate_offline_pack("t_leftovers", language="he")
    assert '<html lang="he" dir="rtl">' in he and "ארנק הטיול" in he and "פרטיות:" in he
    zh = offline_pack_service.generate_offline_pack("t_leftovers", language="zh")
    assert '<html lang="zh" dir="ltr">' in zh and "行程钱包" in zh and "离线路线示意图" in zh
    # phrases keep destination language but labels follow the UI language
    assert "Привет" in ru and "Hola / Bon dia" in ru
    assert "你好" in zh and "谢谢" in zh


def test_offline_pack_api_accepts_language_and_official_links_localize(env):
    ru_official = travel_info_service.official_links_html("Barcelona, Spain", language="ru")
    assert "Официальные источники: Испания" in ru_official
    assert "официальный туристический портал" in ru_official
    assert "Spain.info" in ru_official
    he_official = travel_info_service.official_links_html("Barcelona, Spain", language="he")
    assert "מקורות רשמיים: ספרד" in he_official and "אתר התיירות הרשמי" in he_official
    zh_official = travel_info_service.official_links_html("Barcelona, Spain", language="zh")
    assert "官方来源：西班牙" in zh_official and "官方旅游局" in zh_official
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/trips/t_leftovers/offline-pack", json={"language": "ru"})
        assert r.status_code == 200 and "Кошелёк поездки" in r.text
        r2 = client.post("/api/trips/t_leftovers/offline-pack", json={"language": "he"})
        assert r2.status_code == 200 and 'dir="rtl"' in r2.text
        r3 = client.post("/api/trips/t_leftovers/offline-pack")
        assert r3.status_code == 200 and "Trip wallet" in r3.text


def test_frontend_planner_and_ai_requests_send_active_language():
    api_call = (ROOT / "static" / "js" / "api_call.js").read_text(encoding="utf-8")
    assert "language:" in api_call and "getLocale" in api_call
    for rel in ("static/js/replan_copilot.js", "static/js/review_board.js", "static/js/insights.js"):
        js = (ROOT / rel).read_text(encoding="utf-8")
        assert "language:" in js and "getLocale" in js, rel
    trip_tools = (ROOT / "static" / "js" / "trip_tools.js").read_text(encoding="utf-8")
    assert "JSON.stringify({ language: lang })" in trip_tools


def test_llm_proposer_language_clause_and_malformed_json_repair(monkeypatch):
    from services import llm_proposer
    captured = {}

    async def fake_call(system_prompt, user_message):
        captured["system"] = system_prompt
        return '{"label":"Бюджетный отель","summary":"See the "Blue Mosque" and save","ops":[{"op":"update_budget","fields":{"onsite":0}}],"changes":[]}'

    monkeypatch.setattr(llm_proposer, "_call_model", fake_call)
    res = asyncio.run(llm_proposer.propose_replan_patch({"id": "t", "itinerary": {"days": []}}, "cheaper", language="ru"))
    assert res and res["label"] == "Бюджетный отель"
    assert "Russian" in captured["system"]
    assert "Blue Mosque" in res["summary"]
    assert "Simplified Chinese" in llm_proposer._lang_clause("zh")
    assert "Hebrew" in llm_proposer._lang_clause("he")
    assert llm_proposer._lang_clause("en") == ""


def test_planning_assistant_composer_assets_i18n_and_no_hidden_save():
    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "/static/js/planning_assistant.js?v=321" in index
    assert index.index("planning_assistant.js") < index.index("main_renderer.js")
    sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    assert "tripwise-shell-v294" in sw and "'/static/js/planning_assistant.js'" in sw
    main = (ROOT / "static" / "js" / "main_renderer.js").read_text(encoding="utf-8")
    assert "injectPlanningAssistant(app)" in main
    js = (ROOT / "static" / "js" / "planning_assistant.js").read_text(encoding="utf-8")
    for marker in ("runFullPlan", "pickCurrentStep", "acceptPlan",
                   "Ask Assistant to pick", "pa-hero", "pa-hero-composer", 'S.planEntry !== "assistant"'):
        assert marker in js, marker
    # After a successful build, go straight to the trip overview (and auto-save it);
    # the old verbose "draft ready for review" interstitial is gone.
    assert "_renderResult" not in js and "Draft plan ready for review" not in js and "reviewSteps" not in js
    assert "acceptPlan()" in js and "saveTrip()" in js
    # The planner is only the preliminary Assistant path before step 0; manual wizard never shows it.
    assert "openAssistantFromPlanning" not in js and "paOpenAssistantBtn" not in js and "pa-open-note" not in js
    assert 'host.innerHTML = html' in js and "entryAssistantHost" in js
    assert "_tripEnsureBackend" not in js
    phase_fn = js[js.index("function renderHtml()"):js.index("function injectPlanningAssistant")]
    assert 'if (Number(S.phase) !== 0 || S.planEntry !== "assistant") return "";' in phase_fn
    assert "phase < 3" not in phase_fn
    # Full planning calls no backend persistence directly; it lands on Your trip and autosaves.
    run_fn = js[js.index("async function _startFullPlan"):js.index("async function pickCurrentStep")]
    assert "_tripEnsureBackend" not in run_fn and "ensureBackend" not in run_fn
    ask_fn = js[js.index("function runFullPlan"):js.index("async function _startFullPlan")]
    assert "_startFullPlan()" in ask_fn and "questions" not in ask_fn and "ensureBackend" not in ask_fn
    # Orange primary fill stays reserved for Next; Assistant card actions are quiet/teal.
    assert "btn small primary" not in js
    i18n = (ROOT / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("pa.title", "pa.subtitle", "pa.planBtn", "pa.accept", "pa.review", "pa.pick",
                "pa.trigger", "pa.triggerHint", "pa.locked", "pa.resultNote", "pa.questionsTitle",
                "pa.q.origin", "pa.q.priority", "pa.q.pace", "pa.continue", "pa.skipQuestions",
                "entry.assistantTitle", "entry.manualTitle", "entry.switchHint", "entry.heading", "entry.tagline", "entry.lead",
                "entry.headingLead", "entry.headingAccent", "entry.trust", "entry.manualLink", "entry.kicker", "entry.sampleBtn",
                "pa.heroNote", "pa.suggestLabel", "pa.suggest1", "pa.suggest2", "pa.suggest3"):
        assert i18n.count(f'"{key}":') == 3, key
    for obsolete in ("pa.phase8Hint", "pa.openAssistant", "pa.openAssistantSaved", "pa.openFull", "pa.openFullHint"):
        assert f'"{obsolete}":' not in i18n, obsolete
    assert "TODOS" not in js
    assert "_buildQuestions" not in js and "_renderQuestions" not in js and "pa-questions" not in js and "A few quick questions" not in js
    notes = (ROOT / "docs" / "TW-4.0-RELEASE-NOTES.md").read_text(encoding="utf-8")
    assert "M2.1a" in notes and "planning composer" in notes.lower()


def test_trip_draft_rail_assets_phase_aware_and_mobile():
    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "/static/js/trip_rail.js?v=321" in index
    assert index.index("trip_rail.js") < index.index("main_renderer.js")
    sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    assert "tripwise-shell-v294" in sw and "'/static/js/trip_rail.js'" in sw
    js = (ROOT / "static" / "js" / "trip_rail.js").read_text(encoding="utf-8")
    for marker in ("rail-budget", "trip-draft-mobile", "data-rail-jump",
                   "costBreakdown", "unpriced", "rail-check",
                   "tripLogRail", "trip-rail-tab"):
        assert marker in js, marker
    assert "rail-day1" not in js and "day1Html" not in js and "Day 1 preview" not in js
    assert 'data-testid="rail-frame"' not in js and "rail-setup-row" not in js
    # Draft rail never saves to server and has no Assistant mode/chip: only draft + optional debug log.
    assert "ensureBackend" not in js and "/api/" not in js
    for gone in ("railAssistantChip", "tripAssistantRail", "rail-mode-assistant", "assistantHtml",
                 "bindAssistantOpen", "renderMobileAssistant", "assistant.appendChild", "rail-assistant-mobile"):
        assert gone not in js, gone
    assert "setRailMode" in js and "rail-mode-draft" in js and "rail-mode-log" in js
    # The rail must not repeat trip facts or budget totals already shown in the context bar.
    assert "rail-trip-head" not in js and "rail-budget-track" not in js
    assert "eventsScroll" not in js
    main = (ROOT / "static" / "js" / "main_renderer.js").read_text(encoding="utf-8")
    assert "injectTripRailMobile(app)" in main and "renderTripRail()" in main
    css = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ".trip-draft-mobile" in css and ".trip-rail-tabs" in css
    i18n = (ROOT / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("rail.title", "rail.planned", "rail.unpriced", "rail.assistantLog",
                "rail.logPayload", "rail.logClear", "rail.logEmpty",
                "events.preparing", "events.sampleReady", "events.searching",
                "events.contextOptimized"):
        assert i18n.count(f'"{key}":') == 3, key
    for gone_key in ("itin.pinNumbers", "itin.mapDay", "itin.mapColors",
                     "rail.openAssistant", "rail.assistant", "rail.assistIdle",
                     "rail.assistOpenSaved", "rail.assistOpenReady", "rail.recentUpdates",
                     "rail.askAssistant", "rail.assistantOpenHint"):
        assert f'"{gone_key}":' not in i18n, gone_key
    for obsolete in ("rail.frameTitle",):
        assert f'"{obsolete}":' not in i18n, obsolete
    for key in ("rail.assistantLog", "rail.logPayload", "rail.logClear", "rail.logEmpty",
                "settings.assistantLogger", "settings.assistantLoggerHint", "settings.assistantLoggerToggle",
                "rail.draftProgress", "rail.notPicked", "rail.selectedCount"):
        assert i18n.count(f'"{key}":') == 3, key
    # Agent panel keeps a sheet opened from planning alive across renders (not only phase 9).
    panel = (ROOT / "static" / "js" / "agent_panel.js").read_text(encoding="utf-8")
    assert "keepOpenFromPlanning" in panel and "<= 8" in panel
    status = (ROOT / "static" / "js" / "agent_status.js").read_text(encoding="utf-8")
    assert "function humanizeEventText" in status and "events.sampleReady" in status
    assert "Preparing example" in status and "_eventT" in status
    assert "sample_trip" not in js and "Asking specialist agent" not in js


def test_shadow_watch_default_and_signoff_recorded(monkeypatch):
    monkeypatch.delenv("TRIPWISE_AGENT_SHADOW_WATCHES", raising=False)
    assert agent_config.shadow_watches_for(True) is True
    monkeypatch.setenv("TRIPWISE_AGENT_SHADOW_WATCHES", "0")
    assert agent_config.shadow_watches_for(True) is False
    monkeypatch.setenv("TRIPWISE_AGENT_SHADOW_WATCHES", "1")
    assert agent_config.shadow_watches_for(True) is True
    assert agent_config.shadow_watches_for(False) is False
    notes = (ROOT / "docs" / "TW-4.0-RELEASE-NOTES.md").read_text(encoding="utf-8")
    assert "M3.6 shadow-mode sign-off" in notes and "TRIPWISE_AGENT_SHADOW_WATCHES=0" in notes
    sec = (ROOT / "docs" / "TW-4.0-SECURITY.md").read_text(encoding="utf-8")
    assert "test_access_route_audit.py" in sec and "without `Origin`/`Referer`" in sec
