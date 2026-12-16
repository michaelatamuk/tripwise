"""P5-3 translation coverage invariants for the core Manage/Today/Tools/Planner flows."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_core_i18n_keys_exist_in_all_three_translated_catalogs():
    js = _read("static/js/i18n.js")
    keys = [
        "tools.title", "tools.offlinePack", "tools.calendarSync", "tools.spend", "tools.optimize", "tools.multicity",
        "today.cardTitle", "today.open", "today.modalTitle", "today.somethingChanged", "today.rain", "today.flightDelay",
        "today.applyDay", "today.discard", "today.undo", "today.gettingAround", "today.estimatesOnly", "today.estimate",
        "today.transitNoteTitle", "today.saveNote", "today.flightStatusTitle", "today.saveFlightStatus",
        "optimizer.heading", "optimizer.intro", "optimizer.checkRoute", "optimizer.checkBudget", "optimizer.apply",
        "mc.heading", "mc.intro", "mc.origin", "mc.tripType", "mc.round", "mc.openJaw", "mc.oneWay", "mc.returnCity",
        "mc.city", "mc.from", "mc.to", "mc.addStay", "mc.check", "mc.save", "mc.feasible", "mc.season", "mc.crowds", "mc.carbon",
        "handoff.title", "handoff.cta", "quotes.title", "quotes.refresh",
        "settings.tripGroup", "settings.units", "settings.affiliate",
        "budget.eyebrow", "budget.title", "budget.fxNote", "budget.back", "budget.continue",
        "prefs.eyebrow", "prefs.title", "prefs.discover", "prefs.showSample",
    ]
    for key in keys:
        assert f'"{key}"' in js, f"missing key {key}"
    for phrase in ("Инструменты поездки", "כלי הטיול", "旅行工具",
                   "Оптимизировать план", "אופטימיזציית תוכנית", "优化计划",
                   "Мульти-город", "תכנון רב-עירוני", "多城市计划",
                   "Сегодня и наблюдение", "פתיחת היום", "打开今日"):
        assert phrase in js, f"missing translation: {phrase}"
    # all referenced keys exist in exactly 3 translated catalogs (ru/he/zh)
    for key in ("tools.title", "today.cardTitle", "optimizer.heading", "mc.heading", "handoff.title", "quotes.title"):
        assert js.count(f'"{key}"') >= 3, f"key not in all catalogs: {key}"


def test_core_ui_files_use_translation_helper():
    tools = _read("static/js/trip_tools.js")
    assert 'T("tools.title","Trip Tools")' in tools and 'T("tools.offlinePack"' in tools and 'T("tools.multicity"' in tools
    live = _read("static/js/live_trip.js")
    assert '_t("today.cardTitle"' in live
    assert '_t("today.somethingChanged"' in live and '_t("today.gettingAround"' in live
    assert '_t("today.transitNoteTitle"' in live and '_t("today.saveFlightStatus"' in live
    opt = _read("static/js/optimizer.js")
    assert '_t("optimizer.intro"' in opt and '_t("optimizer.checkRoute"' in opt and '_t("optimizer.apply"' in opt
    mc = _read("static/js/multicity.js")
    assert '_t("mc.scopeNote"' in mc and '_t("mc.feasible"' in mc and '_t("mc.season"' in mc and '_t("mc.checkHint"' in mc
    booking = _read("static/js/booking_links.js")
    assert '_t("handoff.title"' in booking and '_t("handoff.cta"' in booking
    quotes = _read("static/js/price_quotes.js")
    assert '_t("quotes.title"' in quotes and '_t("quotes.refresh"' in quotes
    idx = _read("static/index.html")
    assert 'data-i18n="today.modalTitle"' in idx and 'data-i18n="optimizer.heading"' in idx and 'data-i18n="mc.heading"' in idx
    settings = _read("static/js/settings_modal.js")
    assert '_t("settings.tripGroup"' in settings and '_t("settings.units"' in settings


def test_wizard_budget_preferences_translated_and_ai_language_supported():
    from utils.prompts import build_system_prompt
    js = _read("static/js/i18n.js")
    for key in ("budget.eyebrow", "budget.title", "budget.fxNote", "budget.back", "budget.continue",
                "prefs.eyebrow", "prefs.title", "prefs.discover", "prefs.showSample"):
        assert js.count(f'"{key}"') >= 3, f"wizard key missing from translations: {key}"
    for phrase in ("Даты и бюджет", "Кто и откуда", "Настройка поездки"):
        assert phrase in js, f"missing wizard translation: {phrase}"
    for key in ("budget.when", "budget.howMuch", "stage.brief", "stage.plan", "stage.trip"):
        assert js.count(f'"{key}"') >= 3, f"stage/budget key missing translations: {key}"
    budget = _read("static/js/phase_renderer_budget.js")
    prefs = _read("static/js/phase_renderer_preferences.js")
    helpers = _read("static/js/render_helpers.js")
    assert 'T("budget.title"' in budget and 'T("budget.fxNote"' in budget
    assert 'T("prefs.title"' in prefs and 'T("prefs.style"' in prefs
    assert 'function renderWizardActions' in helpers and 'wizard.next' in helpers and 'wizard.back' in helpers
    ru = build_system_prompt("destinations", language="ru")
    he = build_system_prompt("hotels", language="he")
    zh = build_system_prompt("itinerary", language="zh")
    en = build_system_prompt("destinations")
    assert "Russian" in ru and "Hebrew" in he and "Simplified Chinese" in zh
    assert "Write all user-facing text" not in en
    assert "Keep JSON keys" in ru


def test_toast_translations_and_stream_error_messages_are_localized():
    toasts = _read("static/js/i18n_toasts.js")
    assert "window.translateToast" in toasts
    for key in ("Trip saved to My Trips", "Booking confirmed ·",
                "Could not save flight status", "Live prices updated"):
        assert key in toasts, f"toast dictionary missing {key}"
    ui = _read("static/js/ui.js")
    assert "translateToast(msg)" in ui
    idx = _read("static/index.html")
    assert "i18n_toasts.js?v=" in idx and idx.index("i18n_toasts.js") > idx.index("i18n.js")
    assert "/static/js/i18n_toasts.js" in _read("static/sw.js")
    api = _read("static/js/api_call.js")
    assert "_streamErrorText" in api and 'code==="gateway_unavailable"' in api
    assert 'code==="missing_key"' in api and 'code==="planning_timeout"' in api
    i18n = _read("static/js/i18n.js")
    for key in ("err.gatewayUnavailable", "err.missingKey", "err.sdkMissing",
                "err.timeout", "err.badKey", "err.stream"):
        assert i18n.count(f'"{key}"') >= 3, f"missing stream error translations: {key}"
    assert "gateway_unavailable" in _read("services/jiuwenswarm_service.py")
    assert 'code = "missing_key"' in _read("services/openjiuwen_service.py")


def test_settings_modal_visible_strings_and_dom_localizer():
    toasts = _read("static/js/i18n_toasts.js")
    assert "window.translateDom" in toasts and "translateDom(root, loc)" in toasts
    for key in ("Chat mode", "Save connections", "Sign out", "Sync between devices",
                "Enable browser push", "Download backup", "All trips, revisions, documents and memories stay local on this machine ("):
        assert key in toasts, f"settings dictionary missing {key}"
    sm = _read("static/js/settings_modal.js")
    assert "translateDom(el)" in sm and "function _st(msg)" in sm
    assert "_st(acct.message" in sm and "_st(grp.message" in sm and "_st(syncUI.message" in sm
    assert "_st('Checking connection…')" in sm and "_st('Checking exchange rate feed…')" in sm


def test_main_ui_chrome_uses_ui_text_and_dom_localizer():
    toasts = _read("static/js/i18n_toasts.js")
    assert "window.uiText = uiText" in toasts
    for key in ("Save Trip", "Share Link", "Daily itinerary", "Exchange rate",
                "Prefilled from Travel Memory", "No activity yet",
                "Prices are estimates · Photos via Wikimedia · Map © OpenStreetMap",
                "More than 2 weeks out — based on the same dates last year, not a day-by-day forecast."):
        assert key in toasts, f"chrome dictionary missing {key}"
    assert "localizeStaticChrome" in _read("static/js/main_renderer.js")
    assert "translateDom(modal)" in _read("static/js/ui.js")
    wf = _read("static/js/weather_fetch.js")
    assert "renderTripActions" in wf and "_wu(\"Save Trip\")" in wf and "_wu(\"Typical weather\")" in wf
    assert "uiText" in _read("static/js/currency_convert.js")
    tm = _read("static/js/trip_map.js")
    assert "_mapCaption" in tm and "mapped stops" in tm
    assert "_u(\"Daily itinerary\")" in _read("static/js/phase_renderer_summary.js")
    tools = _read("static/js/trip_tools.js")
    assert "openMemoryModal" in tools and "uiText" in tools
    main_renderer = _read("static/js/main_renderer.js")
    assert "renderWizardMemoryHint" not in main_renderer


def test_summary_sections_and_before_you_go_translated():
    js = _read("static/js/i18n.js")
    for key in ("summary.map", "summary.itinerary", "summary.budget", "summary.goodToKnow", "summary.bookings",
                "summary.tripMap", "summary.budgetBreakdown", "summary.tripHealth", "summary.tools",
                "summary.changeTrip", "summary.checkTrip", "summary.yourBookings"):
        assert js.count(f'"{key}"') >= 3, f"summary key missing translations: {key}"
    summary = _read("static/js/phase_renderer_summary.js")
    assert 't("summary.changeTrip"' in summary and 't("summary.goodToKnow"' in summary and 't("summary.bookings"' in summary
    assert 't("summary.yourBookings"' in summary and 't("summary.calendarSync"' in summary and 't("summary.spending"' in summary
    assert 't("summary.tripMap"' in _read("static/js/trip_map.js")
    assert 't("summary.budgetBreakdown"' in _read("static/js/budget_donut_chart.js")
    assert 't("summary.tripHealth"' in _read("static/js/trip_health_score.js")
    byg = _read("static/js/before_you_go.js")
    assert "const TXT = {" in byg
    for code in ("en: {", "ru: {", "he: {", "zh: {"):
        assert code in byg, f"missing before-you-go locale block {code}"
    for key in ("title:", "intro:", "passportTxt:", "advisoryTxt:", "healthTxt:", "insuranceTxt:", "sourcesFor:", "offline:"):
        assert byg.count(key) >= 4, f"before-you-go key missing translations: {key}"
    assert "emergency112" in byg and "sourcesFor" in byg
