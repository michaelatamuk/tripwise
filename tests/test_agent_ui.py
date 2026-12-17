"""TW 4.0 Agent UI invariants: quiet advisory strip + Agent sheet wiring."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_agent_ui_assets_wired_and_cache_bumped():
    html = _read("static/index.html")
    assert "/static/js/agent.js?v=363" in html
    assert "/static/js/agent_panel.js?v=363" in html
    assert "/static/js/offline_queue_ui.js?v=363" in html
    assert "/static/css/style.css?v=363" in html
    style = _read("static/css/style.css")
    assert '@import "agent.css?v=363";' in style
    sw = _read("static/sw.js")
    assert "tripwise-shell-v336" in sw
    assert "'/static/css/agent.css'" in sw
    assert "'/static/js/agent.js'" in sw and "'/static/js/agent_panel.js'" in sw
    assert "'/static/js/offline_queue_ui.js'" in sw
    main = _read("static/js/main_renderer.js")
    assert "schedulePlanningAdvisories" in main and "refreshAgentShell" in main


def test_agent_ui_never_auto_applies_and_requires_preview_hash_and_base_revision():
    js = _read("static/js/agent_panel.js")
    assert "previewHash: p.previewHash" in js
    assert "baseRevisionSeq: p.baseRevisionSeq" in js
    assert "aria-modal=\"true\"" in js
    assert "data-prop-apply" in js
    # approval must be inside an explicit click handler, never a timer/poll/load path
    approve_idx = js.index("/approve`")
    click_idx = js.rfind('addEventListener("click"', 0, approve_idx)
    assert click_idx > js.index("function bindSheetActions")
    # the only timer is the mission cooldown countdown, never proposal approval
    assert js.count("setTimeout(") == 1
    timer_slice = js[js.find("setTimeout("):js.find("setTimeout(") + 300]
    assert "/approve" not in timer_slice and "approve" not in timer_slice.lower()
    # no auto-spend / booking calls in agent UI
    for forbidden in ("/book", "/checkout", "/pay"):
        assert forbidden not in js


def test_agent_ui_localized_all_languages_and_keyboard_accessible():
    i18n = _read("static/js/i18n.js")
    for key in ("agent.title", "agent.proposals", "agent.apply", "agent.dismiss",
                "agent.watchWeather", "agent.today", "agent.refresh", "agent.close",
                "agent.saveBrief", "agent.sections", "agent.kind.watch_weather",
                "agent.status.active", "agent.checksWhileOpen", "agent.checkNow",
                "agent.checkIn", "agent.manualRateLimited", "agent.nextStop", "agent.alerts", "agent.briefingForDay", "agent.gettingAround", "agent.requestFailed", "agent.dismissReason", "offlineQueue.modalTitle", "offlineQueue.status.pending", "offlineQueue.replay", "agent.shadowBadge", "agent.shadowBadgeHint", "agent.pause", "agent.resume", "today.openAlert", "agent.activity", "agent.event.proposal.created", "agent.status.pending", "agent.status.stale", "agent.resetBrief", "agent.briefReset", "agent.checkBooking", "agent.sampleOnlyBadge", "agent.checkCalendar", "agent.open", "agent.briefIntro", "agent.safetyNote", "agent.missionsIntro", "agent.dayPreview", "agent.previewBeforeTrip", "agent.removeTask", "agent.firstStop", "agent.pendingNeedYou"):
        assert i18n.count(f'"{key}":') == 3, f"{key} expected in ru/he/zh"
    js = _read("static/js/agent_panel.js")
    assert 'ev.key === "Escape"' in js
    assert "focusables" in js and "last.focus()" in js
    assert "agentOpenBtn" in js and "target.focus" in js
    # missions show last/next check + paused-while-asleep state and manual check cooldown
    assert "missionScheduleNote" in js and "manualCheck: true" in js
    assert "manual_check_rate_limited" in js and "data-mission-run" in js
    assert "renderBriefingCard" in js and "agent-today-card" in js
    assert "renderActivity" in js and "data-agent-tab=\"activity\"" in js
    assert "proposalDiffRows" in js and "agent-diff-list" in js
    assert "ArrowRight" in js and "role=\"tabpanel\"" in js and "aria-controls=\"agentSheetBody\"" in js
    assert "while_open" in js and "everySeconds: 3600" in js
    assert "agentBookingBtn" in js and "booking_mismatch" in js
    assert "agentCalendarBtn" in js and "calendar_update" in js
    assert "agentCapabilityBadge" in js and "sample_only" in js
    css = _read("static/css/agent.css")
    assert ".agent-masthead-divider{" in css and "border:1px solid #58667A" in css and "background:#171C27" in css
    assert "agent-masthead-label" in js and "aria-expanded" in js
    assert "agentShadowBadge" in js and "shadowWatches" in js
    assert "data-mission-toggle" in js and "agent.missionPaused" in js
    # SSE with polling fallback
    assert "EventSource" in js and "pollAgentEvents" in js
    assert "events/stream" in js and "setInterval(pollAgentEvents" in js
    css = _read("static/css/agent.css")
    for marker in (".planning-advisory-strip", ".agent-advisory", ".agent-sheet", ".agent-overlay", "max-width:640px"):
        assert marker in css
