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
    assert 'data-testid="welcome-note"' not in profile and '"profile-more"' in profile and 'data-bind="profile.specialNeeds"' in profile
    rail_js = (root / "static" / "js" / "trip_rail.js").read_text(encoding="utf-8")
    assert 'data-testid="rail-frame"' not in rail_js and "rail-setup-row" not in rail_js
    assert 'data-testid="rail-empty-draft"' in rail_js and "tripFactsCard" in rail_js
    nav = (root / "static" / "js" / "navigation.js").read_text(encoding="utf-8")
    assert "function continueWithInstantPreview" in nav and "function openPlanningModeSettings" in nav
    weather = (root / "static" / "js" / "weather_fetch.js").read_text(encoding="utf-8")
    assert "_positionMoreMenu" in weather and "position='fixed'" in weather
    workspace = (root / "static" / "css" / "workspace.css").read_text(encoding="utf-8")
    assert ".trip-more-menu{\n  position:fixed;z-index:1900" in workspace
    assert "closest('#tripMoreMenu [role=\"menuitem\"]')" in weather
    css = (root / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ".unified-nav" in css and ".notice-actions" in css
    rh2 = (root / "static" / "js" / "render_helpers.js").read_text(encoding="utf-8")
    assert "function renderUnifiedNav" in rh2 and "navTopicBrief" in rh2 and "navYourTrip" in rh2
    assert "nav-topic-num" not in rh2 and "nav-trip-num" not in rh2
    assert "skipMap" in rh2 and "nav-skipped-tag" in rh2 and 'icon(skipped?"minus"' in rh2
    assert "is-skipped" in rail_js and "minus:" in (root / "static" / "js" / "icons.js").read_text(encoding="utf-8")
    assert "body.wizard-mode .stepper-bar{display:none" in css
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("error.useInstantPreview", "error.openPlanningSettings",
                "rail.tripSummary", "rail.emptyDraftHint", "rail.startsHere", "profile.moreOptions"):
        assert i18n.count(f'"{key}":') == 3, key


def test_review_json_endpoint_matches_checker_and_health_uses_it(env):
    from main import app
    from services import checker, review_service, sample_v2, store

    state = sample_v2.build_sample_state("p1_review_health")
    store.create_trip(state)
    expected = checker.score_findings(checker.run_checks(state))
    with TestClient(app) as client:
        r = client.post("/api/travel/review", json={"tripId": "p1_review_health", "mode": "sample"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["scoreBefore"] == expected
        assert set(data["lanes"].keys()) == {"budget", "logistics", "weather", "fit", "evidence"}
        assert client.post("/api/travel/review", json={}).status_code == 422
    root = Path(__file__).resolve().parent.parent
    health = (root / "static" / "js" / "trip_health_score.js").read_text(encoding="utf-8")
    assert "/api/travel/review" in health and "scoreBefore" in health
    assert "never save a draft just to render the health score" in health
    assert "_tripEnsureBackend" not in health
    summary = (root / "static" / "js" / "phase_renderer_summary.js").read_text(encoding="utf-8")
    assert "summaryHealthAlerts" in summary and "renderSummaryHealthAlerts" in summary


def test_p1_ux_static_guardrails_plural_money_layout_and_l10n():
    import re
    root = Path(__file__).resolve().parent.parent
    helpers = (root / "static" / "js" / "helpers.js").read_text(encoding="utf-8")
    assert "\\u2212" in helpers and "\\u2066" in helpers and "\\u2069" in helpers
    # No user-visible "(s)" plural placeholders remain in JS UI strings.
    pat = re.compile(r"(?:fix|item|match|quote|proposal|trip|decision|change|cost|day|night|member|address)\(s\)", re.I)
    offenders = []
    for f in (root / "static" / "js").glob("*.js"):
        if f.name in ("i18n.js", "i18n_toasts.js"):
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line) and not re.search(r"function\s+\w+\(s\)", line):
                offenders.append((f.name, i, line.strip()[:90]))
    assert not offenders, offenders

    phase = (root / "static" / "js" / "phase_renderer_summary.js").read_text(encoding="utf-8")
    assert "details class=\"edit-tool-group\"" in phase
    assert 'id="sm-extras"' in phase and "summary-grid" in phase
    assert phase.index('class="summary-extras"') > phase.index("</aside>")
    # Fit/finish actions no longer live as nine hero buttons; details start collapsed.
    weather = (root / "static" / "js" / "weather_fetch.js").read_text(encoding="utf-8")
    assert 'id="shareTripBtn" class="trip-btn action-secondary action-extra-mobile"' in weather
    assert weather.index('id="tripMoreMenu"') < weather.index('showPackingModal()')
    cards = (root / "static" / "js" / "expandable_cards.js").read_text(encoding="utf-8")
    assert "new Set()" in cards
    # Final wizard label and disabled hint come from one dock model.
    helpers_js = (root / "static" / "js" / "render_helpers.js").read_text(encoding="utf-8")
    assert 'labelKey:"wizard.viewTrip"' in helpers_js and "wizardNextHint" in helpers_js
    for fname, marker in (("destinations", "select-hint"), ("flights", "select-hint"), ("hotels", "price-top"), ("cars", "price-top"), ("attractions", "price-top")):
        text = (root / "static" / "js" / f"phase_renderer_{fname}.js").read_text(encoding="utf-8")
        assert marker in text, (fname, marker)
    # Effective local inputs use shared classes.
    live = (root / "static" / "js" / "live_trip.js").read_text(encoding="utf-8")
    assert 'id="todayTransitNote" class="textarea"' in live and 'id="flightStatusSelect" class="select"' in live
    assert 'id="todayTabToday"' not in live
    tools = (root / "static" / "js" / "trip_tools.js").read_text(encoding="utf-8")
    assert 'id="calPaste" class="textarea"' in tools and 'id="calConnName" class="input"' in tools
    assert "openTripGroupModal()" in tools and "Settings → Trip group" not in tools
    settings = (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "data/tripwise.db" not in settings and "settings.resultsHint" in settings and "settings.carsShort" in settings
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("wizard.viewTrip", "wizard.hintDest", "today.tripWatch", "today.liveForecastBadge",
                "settings.resultsHint", "settings.carsShort", "summary.healthSource",
                "summary.healthDraft", "health.lane.budget", "health.state.blockers",
                "pa.triggerHint", "pa.subtitle", "pa.resultNote"):
        assert i18n.count(f'"{key}":') == 3, key


def test_p2_ux_polish_debrief_editing_and_consistency(env):
    from main import app
    from services import post_trip_debrief, sample_v2, store

    state = sample_v2.build_sample_state("p2_debrief_preview")
    state["dateFrom"] = "2027-07-10"
    state["dateTo"] = "2027-07-14"
    state["preferences"] = {"pace": "relaxed", "dietary": ["vegetarian"]}
    store.create_trip(state)
    with TestClient(app) as client:
        r = client.get("/api/trips/p2_debrief_preview/debrief")
        assert r.status_code == 200, r.text
        d = r.json()["debrief"]
        assert d["isPast"] is False and d["suggestions"] == []
        highlights = " ".join(d["highlights"]).lower()
        assert "stayed within budget" not in highlights and "preview" in highlights and "planned" in highlights
        assert d["daysCount"] == 5 and d["itemsCount"] > 0

    root = Path(__file__).resolve().parent.parent
    index = (root / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="debriefText"' not in index and 'id="debriefSaveBtn"' not in index and 'id="debriefOpenMemoryBtn"' in index
    tools = (root / "static" / "js" / "trip_tools.js").read_text(encoding="utf-8")
    assert "debrief-preview-note" in tools and "debrief-preview-note" in tools and "openMemoryModal" not in tools.split("function loadDebriefSummary")[1].split("function openDebriefModal")[0]
    inbox = (root / "static" / "js" / "booking_inbox.js").read_text(encoding="utf-8")
    links = (root / "static" / "js" / "booking_links.js").read_text(encoding="utf-8")
    assert 'class="btn small primary" id="bookingInboxOpen"' not in inbox
    assert 'class="btn small primary" data-testid="handoff-link-' not in links
    mc = (root / "static" / "js" / "multicity.js").read_text(encoding="utf-8")
    assert 'u.tripType !== "open_jaw" ? "disabled" : ""' in mc and 'const ro = u.tripType !== "open_jaw"' in mc
    saves = (root / "static" / "js" / "save_load_trips.js").read_text(encoding="utf-8")
    assert "function _syncSaveTripButton" in saves and "_tripSaveState" in saves and "data-save-state" not in saves or "dataset.saveState" in saves
    assert "setTimeout(() => { if (btn) { btn.innerHTML" not in saves
    settings = (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "tg-sample-preview" in settings and "group.samplePreviewTitle" in settings
    helpjs = (root / "static" / "js" / "help.js").read_text(encoding="utf-8")
    assert "data/tripwise.db" not in helpjs
    agent = (root / "static" / "js" / "agent_panel.js").read_text(encoding="utf-8")
    assert "Shadow watches" not in agent and ("Alert previews" in agent or "Alerts are preview only" in agent)
    helpers = (root / "static" / "js" / "helpers.js").read_text(encoding="utf-8")
    assert "function tripDisplayTitle" in helpers
    rh = (root / "static" / "js" / "render_helpers.js").read_text(encoding="utf-8")
    assert "stage-title-short" in rh and "stage.short.plan" in rh
    profile = (root / "static" / "js" / "phase_renderer_profile.js").read_text(encoding="utf-8")
    assert "profile-defaults-hint" in profile and "profile.defaultsHint" in profile
    css = (root / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert "data:image/svg+xml" in css and "#helpOpenBtn" in css and "tg-sample-preview" in css
    comp = (root / "static" / "css" / "components.css").read_text(encoding="utf-8")
    ev = (root / "static" / "css" / "events.css").read_text(encoding="utf-8")
    assert "content:\"▸\"" not in comp and "content:\"▾\"" not in comp and "content:\"▸\"" not in ev and "content:\"▾\"" not in ev
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    rail = (root / "static" / "js" / "trip_rail.js").read_text(encoding="utf-8")
    assert "rail-assistant-log" not in rail and "rail-assistant-debug-log" in rail and "rail-trip-progress" in rail and "destinationEstimateRows" not in rail
    assert "function tripLogRailHtml" in rail and "tripLogRail" in rail and "rail-mode-log" in rail
    for gone in ("railAssistantChip", "tripAssistantRail", "rail-mode-assistant", "assistantHtml",
                 "bindAssistantOpen", "renderMobileAssistant", "assistant.appendChild"):
        assert gone not in rail, gone
    planner_js = (root / "static" / "js" / "planning_assistant.js").read_text(encoding="utf-8")
    assert "openAssistantFromPlanning" not in planner_js and "paOpenAssistantBtn" not in planner_js
    assert "pa-open-note" not in planner_js and 'host.innerHTML = html' in planner_js and "entryAssistantHost" in planner_js
    assert 'querySelector("#entryAssistantHost .pa-hero")' in planner_js
    assert "pa-hero" in planner_js and "pa-hero-composer" in planner_js
    mr_js = (root / "static" / "js" / "main_renderer.js").read_text(encoding="utf-8")
    assert "entry.headingLead" in mr_js and "entry.headingAccent" in mr_js and "entry.lead" in mr_js
    assert "entry-panel-head" not in mr_js and "entry-kicker" not in mr_js
    assert "entry-hero-art" not in mr_js and "entry-panel" in mr_js and "entry.tagline" not in mr_js
    assert "function renderAssistantEntry" in mr_js and "entryManualBtn" in mr_js and "entry-panel" in mr_js and "entry-alts" in mr_js
    assert "entry-hero-art" not in mr_js
    assert "entryScreen" in mr_js and "function choosePlanEntry" in mr_js
    assert "renderPlanEntry" not in mr_js and "entryAssistantBtn" not in mr_js
    assert 'planEntry: "assistant"' in (root / "static" / "js" / "state.js").read_text(encoding="utf-8")
    assert "pa.openFull" not in i18n and "window.openAssistantFromPlanning" not in planner_js
    assert "Budget & costs" in rail and "Your choices" in rail and "Total budget" in rail
    assert 'class="rail-break-row${pending ? " is-pending" : ""}"' in rail
    # Current-step prices (including Food & local from the current Itinerary step)
    # stay pending/highlighted until the user moves on; the fit status text is gone.
    assert "pricedCats.filter((c) => phase > c.stepPhase)" in rail
    assert "pricedCats.filter((c) => phase === c.stepPhase)" in rail
    assert 'class="rail-break-row is-over"' in rail and 'data-testid="rail-over-budget"' in rail and '"rail.overBudget"' in rail
    assert "rail.checkOver" not in rail and "rail.checkOver" not in i18n
    assert "day1Html" not in rail and "rail-day1" not in rail and "Day 1 preview" not in rail
    for gone in ("Confirmed so far", "No confirmed costs yet", "This step — not confirmed yet",
                 "Left after confirmed", "unpriced cost", "Press Next to compare", "Flight step done",
                 "Budget math", "per person / day", "Everything fits your budget so far", "rail.checkFits"):
        assert gone not in rail, gone
    assert 'T("rail.car", "Car Rental")' in rail and 'T("rail.onsite", "Food & local transport")' in rail
    # Loading screen keeps only the planning mode name (no engine brands, no old milestone hint).
    rh = (root / "static" / "js" / "render_helpers.js").read_text(encoding="utf-8")
    consts = (root / "static" / "js" / "constants.js").read_text(encoding="utf-8")
    assert "SERVER_ENGINES" not in rh and "SERVER_ENGINES" not in consts
    assert "openJiuwen Native" not in consts and "JiuwenSwarm" not in consts
    assert 'loader-hint' not in rh and "Watch planning progress" not in rh
    assert "function modeDisplay(mode)" in consts and "return SERVER_LABELS[mode]||mode;" in consts
    # The central advisory banner no longer repeats the right-rail budget overrun row.
    agent_js = (root / "static" / "js" / "agent.js").read_text(encoding="utf-8")
    assert 'a.ruleId !== "budget_over"' in agent_js
    assert "openJiuwen Native" not in (root / "static" / "js" / "api_call.js").read_text(encoding="utf-8")
    assert "JiuwenSwarm" not in (root / "static" / "js" / "arena_panel.js").read_text(encoding="utf-8")
    assert "JiuwenSwarm helper" not in (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "function draftHtml(includeProgress)" in rail and "draftHtml(true)" in rail and 'draftHtml()' in rail
    assert "const progress = includeProgress ? tripProgressCardHtml" in rail
    assert "railAssistantChip" not in rail and "tripAssistantRail" not in rail
    status = (root / "static" / "js" / "agent_status.js").read_text(encoding="utf-8")
    api = (root / "static" / "js" / "api_call.js").read_text(encoding="utf-8")
    assert "function recordTaskActivity" in status and "recordTaskActivity(task" in api
    # Opt-in debug logger: off by default, persisted in settings, adds a detailed log stream.
    state = (root / "static" / "js" / "state.js").read_text(encoding="utf-8")
    settings_js = (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "assistantDebugLog:false" in state and "agentDebugLog:[]" in state
    assert "assistantDebugLog" in settings_js and "setAssistantDebug" in settings_js and "settingsSetAssistantDebug" in settings_js
    assert "function _logDebugEvent" in status and "_logDebugEvent(iconName,text,evtType,raw)" in status
    assert "S.agentDebugLog=[]" in (root / "static" / "js" / "navigation.js").read_text(encoding="utf-8")
    for gone_key in ("rail.activityEmpty", "rail.activityForStep", "rail.assistantActivity",
                     "rail.checkFits", "rail.checkOver", "rail.day1Title", "rail.forecastUnavailable",
                     "itin.pinNumbers", "itin.mapColors"):
        assert f'"{gone_key}":' not in i18n, gone_key
    itin_step_js = (root / "static" / "js" / "phase_renderer_itinerary.js").read_text(encoding="utf-8")
    assert "_itinLegendHtml" not in itin_step_js and "itin.pinNumbers" not in itin_step_js and "Map colors" not in itin_step_js
    # List / Timeline is a quiet content control inside the itinerary card, not a title-row CTA rival.
    assert 'itinerary-card-head' in itin_step_js and 'itinerary-view-toggle' in itin_step_js
    head_part = itin_step_js.split('class="step-head"', 1)[1].split('itinerary-card', 1)[0]
    assert 'view-toggle' not in head_part
    itin_css = (root / "static" / "css" / "itinerary.css").read_text(encoding="utf-8")
    assert ".itinerary-view-toggle .trip-btn.active" in itin_css and "rgba(255,255,255,.10)" in itin_css
    assert "itinerary-view-toggle" in (root / "static" / "js" / "phase_renderer_summary.js").read_text(encoding="utf-8")
    assert "Assistant finished this step" in status
    assert "openAssistantFromPlanning" not in rail and "openAssistantFromPlanning" not in (root / "static" / "js" / "planning_assistant.js").read_text(encoding="utf-8")
    for key in ("trip.saved", "trip.saveChanges", "mc.returnRound", "stage.short.plan",
                "profile.defaultsHint", "group.samplePreviewTitle", "debrief.previewNote",
                "debrief.title", "settings.dataHelper", "rail.assistantLog",
                "rail.logPayload", "rail.logClear", "rail.logEmpty",
                "settings.assistantLogger", "settings.assistantLoggerHint", "settings.assistantLoggerToggle",
                "rail.draftProgress", "rail.estimated", "rail.stepDestPicked"):
        if key == "rail.estimated":
            assert i18n.count('"rail.estFlights":') == 3 and i18n.count('"rail.estHotel":') == 3
            continue
        assert i18n.count(f'"{key}":') == 3, key


def test_consistency_audit_gui_and_state_contracts():
    root = Path(__file__).resolve().parent.parent
    js = lambda name: (root / "static" / "js" / name).read_text(encoding="utf-8")
    css = lambda name: (root / "static" / "css" / name).read_text(encoding="utf-8")

    # HTML/landmarks + i18n aria typo + sheet overflow
    idx = (root / "static" / "index.html").read_text(encoding="utf-8")
    assert '<main class="main-content" id="mainContent"' in idx
    assert '<section class="help-main" id="helpContent"' in idx
    assert "data-i18n-aria=" not in idx and 'data-i18n-aria-label="offlineQueue.close"' in idx
    for name in ("components.css", "group.css", "help.css", "settings.css", "trips.css"):
        assert "width:100vw" not in css(name), name

    # One theme source of truth; no downstream :root override or dead duplicate header block
    style_css = css("style.css")
    assert ":root{--fg-dim" not in style_css
    assert "@media (min-width:641px){\n  .header-btn#helpOpenBtn" not in style_css
    assert "trip-actions.expanded .trip-btn{white-space:normal" in style_css
    # Every CSS @import uses the same asset stamp as index.html
    import re
    idx_versions = {int(v) for v in re.findall(r"\?v=(\d+)", idx)}
    style_versions = {int(v) for v in re.findall(r"\?v=(\d+)", style_css)}
    assert len(idx_versions) == 1 and style_versions == idx_versions

    # Right rail / context / masthead / saved-list consistency
    rail = js("trip_rail.js")
    assert "rail.mobilePickDest" in rail and 'T("rail.draftTitle", "Trip draft")' in rail
    assert "Available within 15 days of departure." not in rail and "Day 1 preview" not in rail
    assert 'data-testid="rail-empty-draft"' in rail and "tripFactsCard(m) + budgetCard(m)" in rail
    assert 'if (phase === 1) return tripFactsCard(m);' in rail and "if (phase >= 2) {" in rail
    assert "body.wizard-mode .stepper-bar{display:none!important}.main-content{padding-top:0}" in css("style.css")
    assert 'className = "wizard-step-body"' in js("main_renderer.js")
    assert ".wizard-step-body{display:flex;flex-direction:column;gap:18px;padding:20px 22px" in css("style.css")
    budget_js = js("phase_renderer_budget.js")
    prefs_js = js("phase_renderer_preferences.js")
    assert 'When would you like to go?' in budget_js and 'class="title"' in budget_js
    assert 'profile-defaults-hint' in budget_js and 'profile-defaults-hint' in prefs_js
    assert 'profile.defaultsHint' in budget_js and 'profile.defaultsHint' in prefs_js
    helpers_js = js("render_helpers.js")
    assert "wizard-step-hint" not in helpers_js and "wizard-step-hint" not in css("style.css")
    assert 'class="wizard-next-hint"' not in helpers_js and "btn.title=hint||" in helpers_js
    assert "wizard.hintReady" not in js("i18n.js")
    for step_file, key in (("phase_renderer_destinations.js", "step.destinations.title"),
                           ("phase_renderer_flights.js", "step.flights.title"),
                           ("phase_renderer_hotels.js", "step.hotels.title"),
                           ("phase_renderer_cars.js", "step.cars.title"),
                           ("phase_renderer_attractions.js", "step.attractions.title"),
                           ("phase_renderer_itinerary.js", "step.itinerary.title")):
        src = js(step_file)
        assert key in src and 'class="desc"' not in src.split("step-head", 1)[1][:220], step_file
    # Selected chips stay quiet (teal) so Next/Save is the only filled orange primary.
    comp_css = css("components.css")
    assert ".pill.selected {border-color:rgba(42,157,143,.6)" in comp_css
    assert ".pill.selected {border-color:var(--accent)" not in comp_css
    ctx = js("context_bar.js")
    assert 'el.style.display="none"' in ctx and "function renderContextBar" in ctx
    mainr = js("main_renderer.js")
    assert "wizard-mode" in mainr and "renderUnifiedNav" in mainr and "renderBriefSubtabs" not in mainr
    summary = js("phase_renderer_summary.js")
    assert "_ctxTravelers(tv,t)" in summary and "trip.people" not in summary
    saves = js("save_load_trips.js")
    assert "groupCount = visible.length + (heroTrip && g === 'upcoming' ? 1 : 0)" in saves
    profile = js("phase_renderer_profile.js")
    assert "Prefilled example" in profile and "profile-more" in profile
    weather = js("weather_fetch.js")
    assert "'Stop reading'" in weather
    assert "closest('#tripMoreMenu [role=\"menuitem\"]')" in weather

    # One escaping fallback everywhere (no raw-string fail-open copies)
    for path in (root / "static" / "js").glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert ': String(s == null ? "" : s); }' not in text, path.name
    assert "? esc(v) : v.replace" in js("trip_tools.js")

    # State/persistence consistency: reset, restore, rollback, destination change
    nav = js("navigation.js")
    assert "function resetPerTripSessionState" in nav and "function resetTripIdentity" in nav
    assert "TripStore.syncResultsFromLegacy" in nav
    assert "resetTripIdentity();" in nav and "resetPerTripSessionState();" in nav
    share = js("share_trip_url.js")
    assert "Always sync the store caches" in share
    assert "delete a.lat; delete a.lng" not in share
    store_js = js("trip_store.js")
    assert 'adults: p.adults == null ? "2"' in store_js and 'flexibility: b.flexibility || "±1 week"' in store_js
    replan = js("replan_copilot.js")
    assert "if (!proposal || !proposal.patch || u.applying) return;" in replan
    assert replan.index("await window.TripStore.applyPatch") < replan.index("// Only persist locally after the server accepted the patch.")
    assert "_syncStoreFromLegacy();" in replan and "s.revisionSeq = S._serverRevisionSeq" in replan
    live = js("live_trip.js")
    assert "if (!res.ok) {" in live and "} finally {\n      u.busy = false;" in live
    assert "if (!got) u.error = { message: 'Day re-plan stream ended early.' };" in live
    assistant = js("planning_assistant.js")
    assert "draftBackup = JSON.parse(JSON.stringify({" in assistant and "Object.assign(S, draftBackup);" in assistant
    assert 'if (Number(S.phase) !== 0 || S.planEntry !== "assistant") return "";' in assistant and "if (phase < 3 || phase > 7)" not in assistant

    # Missing catalog keys + dictionary collisions fixed
    i18n = js("i18n.js")
    for key in ("feedback.pickRating", "a11y.budgetUsed", "help.note", "profile.childAgesPh",
                "rail.itinerary", "settings.memoryLoading", "ctx.chooseHint",
                "rail.mobilePickDest", "rail.mobilePickFlights", "rail.mobilePickHotels",
                "rail.mobilePickCar", "rail.mobilePickAttractions",
                "rail.tripSummary", "rail.emptyDraftHint", "rail.startsHere", "profile.moreOptions",
                "rail.totalBudget",
                "step.destinations.title", "step.flights.title", "step.hotels.title", "step.cars.title",
                "step.attractions.title", "step.itinerary.title"):
        assert i18n.count(f'"{key}":') == 3, key
    toasts = js("i18n_toasts.js")
    assert '"Stop reading": ["Остановить чтение", "עצור הקראה", "停止朗读"]' in toasts

    # Backend guardrails from the audit
    trips_py = (root / "routers" / "trips.py").read_text(encoding="utf-8")
    assert "\nimport json\n" in trips_py and '"vapid_private_key"' in trips_py
    assert "def _local_dev_auth_allowed" in trips_py and "allow_dev_token=_local_dev_auth_allowed(request)" in trips_py
    main_py = (root / "main.py").read_text(encoding="utf-8")
    assert main_py.count('"code": "guard_unavailable"') == 2
    assert 'host: str = "127.0.0.1"' in (root / "config.py").read_text(encoding="utf-8")
    notify_py = (root / "services" / "notify_service.py").read_text(encoding="utf-8")
    assert "def _deliver_email_to" in notify_py and "except Exception:\n                    pass" not in notify_py


def test_local_dev_sign_in_requires_explicit_opt_in_outside_local_mode(env, monkeypatch):
    from services import auth_service
    from services.errors import TripWiseError
    monkeypatch.delenv("TRIPWISE_DEV_AUTH", raising=False)
    monkeypatch.delenv("TRIPWISE_SMTP_HOST", raising=False)
    monkeypatch.delenv("TRIPWISE_NOTIFY_EMAIL_TO", raising=False)
    with pytest.raises(TripWiseError) as exc:
        auth_service.request_magic_link("remote@example.com", allow_dev_token=False)
    assert exc.value.code == "delivery_unavailable"
    res = auth_service.request_magic_link("local@example.com", allow_dev_token=True)
    assert res["delivery"] == "dev" and res.get("devToken")


def test_settings_masks_vapid_private_key():
    from routers.trips import _mask_settings
    masked = _mask_settings({"vapid_private_key": "super-secret-vapid-key", "homeCity": "Paris"})
    assert masked["vapid_private_key"] == {"set": True, "masked": "••••-key"}
    assert masked["homeCity"] == "Paris"
