/* ── TripWise 4.0 planning guardrails (deterministic, quiet, no mutation) ── */
(function () {
  const PHASE_STEP = { 3: "destinations", 4: "flights", 5: "hotels", 6: "car", 7: "attractions" };
  const STEP_PHASE = { destinations: 3, flights: 4, hotels: 5, car: 6, attractions: 7 };
  const DISMISS_KEY = "tw_planning_dismissed_v1";
  let timer = null;
  let seq = 0;
  let current = { step: "", data: null };
  const dismissed = new Set();
  try {
    const saved = JSON.parse(sessionStorage.getItem(DISMISS_KEY) || "[]");
    if (Array.isArray(saved)) saved.slice(0, 200).forEach((k) => { if (typeof k === "string") dismissed.add(k); });
  } catch (_) {}

  function _at(key, fallback) {
    try {
      if (typeof i18nT === "function") {
        const val = i18nT(key, fallback);
        if (val && val !== key) return val;
      }
    } catch (_) {}
    return fallback;
  }

  function _saveDismissed() {
    try { sessionStorage.setItem(DISMISS_KEY, JSON.stringify(Array.from(dismissed).slice(-200))); } catch (_) {}
  }

  function _stepForPhase() {
    if (typeof S === "undefined" || !S || S.loading) return null;
    return PHASE_STEP[S.phase] || null;
  }

  function _pick(sel, key, arr) {
    const list = Array.isArray(arr) ? arr : [];
    let val = sel ? sel[key] : null;
    if (key === "attractions") {
      const picks = Array.isArray(val) ? val : [];
      return picks.map((idx) => (typeof idx === "number" ? list[idx] : idx)).filter((x) => x && typeof x === "object");
    }
    if (typeof val === "number") return list[val] && typeof list[val] === "object" ? list[val] : null;
    if (val && typeof val === "object") return val;
    const legacyKey = key === "destination" ? "selectedDest" : key === "flight" ? "selectedFlight" : key === "hotel" ? "selectedHotel" : key === "car" ? "selectedCar" : null;
    const legacy = legacyKey && typeof S !== "undefined" && S ? S[legacyKey] : null;
    if (typeof legacy === "number") return list[legacy] && typeof list[legacy] === "object" ? list[legacy] : null;
    return legacy && typeof legacy === "object" ? legacy : null;
  }

  function _draftFromState() {
    const sel = (window.TripStore && typeof TripStore.getSelections === "function")
      ? TripStore.getSelections()
      : { destination: S.selectedDest, flight: S.selectedFlight, hotel: S.selectedHotel, car: S.selectedCar, attractions: S.selectedAttractions };
    const dest = _pick(sel, "destination", S.destinations) || {};
    let currency = "";
    try { if (typeof _ccyCode === "function") currency = _ccyCode(); } catch (_) {}
    if (!currency) {
      const m = String(S.budget && S.budget.currency || "USD").match(/[A-Za-z]{3}/);
      currency = m ? m[0].toUpperCase() : "USD";
    }
    const total = parseFloat(String(S.budget && S.budget.total || "").replace(/[^0-9.\-]/g, ""));
    return {
      origin: S.profile && S.profile.origin || "",
      destination: dest.name || "",
      dateFrom: S.budget && S.budget.dateFrom || "",
      dateTo: S.budget && S.budget.dateTo || "",
      travelers: { adults: Number(S.profile && S.profile.adults) || 1, children: Number(S.profile && S.profile.children) || 0 },
      budget: { total: Number.isFinite(total) ? total : 0, currency: currency },
      selections: {
        destination: dest,
        flight: _pick(sel, "flight", S.flights),
        hotel: _pick(sel, "hotel", S.hotels),
        car: _pick(sel, "car", S.carRentals),
        attractions: _pick(sel, "attractions", S.attractions),
      },
      itinerary: S.itinerary || null,
    };
  }

  function _strip() {
    let el = document.getElementById("planningAdvisoryStrip");
    if (el) return el;
    const app = document.getElementById("app");
    if (!app) return null;
    const head = app.querySelector(".step-head");
    const html = '<div id="planningAdvisoryStrip" class="planning-advisory-strip" aria-live="polite" aria-atomic="false" hidden></div>';
    if (head) head.insertAdjacentHTML("afterend", html);
    else {
      const col = app.querySelector(".plan-stage-content .column, .column") || app;
      col.insertAdjacentHTML("afterbegin", html);
    }
    return document.getElementById("planningAdvisoryStrip");
  }

  function _render() {
    const strip = _strip();
    if (!strip) return;
    const step = _stepForPhase();
    if (!step || !current.data || current.step !== step) {
      strip.innerHTML = "";
      strip.hidden = true;
      return;
    }
    // Budget status lives in the right-rail Budget & costs card, so skip the
    // duplicate "Selections go over budget" advisory banner in the wizard.
    const list = (current.data.advisories || []).filter((a) => a && a.ruleId !== "budget_over" && !dismissed.has(a.dismissKey));
    if (!list.length) {
      strip.innerHTML = "";
      strip.hidden = true;
      return;
    }
    strip.hidden = false;
    strip.innerHTML = list.map((a) => {
      const warning = a.severity === "warning";
      const badge = warning ? _at("agent.guard.check", "Check") : _at("agent.guard.tip", "Tip");
      const action = a.action && a.action.step
        ? `<button type="button" class="agent-adv-action" data-adv-step="${esc(a.action.step)}">${esc(a.action.label || _at("agent.guard.review", "Review"))}</button>`
        : "";
      return `<div class="agent-advisory ${warning ? "is-warning" : "is-tip"}" role="status" data-rule="${esc(a.ruleId || "")}">
        <span class="agent-adv-dot" aria-hidden="true"></span>
        <div class="agent-adv-body">
          <div class="agent-adv-head"><span class="agent-adv-badge">${esc(badge)}</span><strong>${esc(a.title || "")}</strong><span class="agent-adv-src">${esc(a.evidenceLabel || "")}</span></div>
          <p>${esc(a.message || "")}</p>${action}
        </div>
        <button type="button" class="agent-adv-dismiss" data-dismiss="${esc(a.dismissKey || "")}" aria-label="${esc(_at("agent.guard.dismiss", "Dismiss"))}" title="${esc(_at("agent.guard.dismiss", "Dismiss"))}">&times;</button>
      </div>`;
    }).join("");
    strip.querySelectorAll("[data-dismiss]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-dismiss");
        if (key) { dismissed.add(key); _saveDismissed(); }
        _render();
      });
    });
    strip.querySelectorAll("[data-adv-step]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const phase = STEP_PHASE[btn.getAttribute("data-adv-step")];
        if (phase != null && typeof setPhase === "function") setPhase(phase);
      });
    });
  }

  async function _load() {
    const step = _stepForPhase();
    if (!step) { current = { step: "", data: null }; _render(); return; }
    const my = ++seq;
    let res;
    try {
      res = await fetch("/api/travel/planning-advisories", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ step: step, draft: _draftFromState(), dismissed: Array.from(dismissed) }),
      });
    } catch (_) { return; }
    if (!res || !res.ok) return;
    let data;
    try { data = await res.json(); } catch (_) { return; }
    if (my !== seq) return;
    if (_stepForPhase() !== step) return;
    current = { step: step, data: data };
    _render();
  }

  function schedulePlanningAdvisories() {
    if (typeof S === "undefined" || !S) return;
    if (timer) { clearTimeout(timer); timer = null; }
    if (!_stepForPhase()) { current = { step: "", data: null }; _render(); return; }
    timer = setTimeout(() => { timer = null; _load(); }, 420);
  }

  window.schedulePlanningAdvisories = schedulePlanningAdvisories;
  window.agentAdvisoriesRefresh = function () { if (_stepForPhase()) _load(); else _render(); };
})();
