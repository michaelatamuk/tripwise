/* TripWise 4.0 — Step-aware Trip Ledger right rail + Assistant drawer mode.
   Draft mode is the default: phase-aware setup checklist / decisions & cost
   breakdown / Day-1 preview. The floating Assistant chip expands the same rail
   into Assistant mode (existing activity pane); Back to trip draft returns.
   No hidden saves, no model calls, no duplication of the context bar. */
(function () {
  function T(key, fallback) {
    try {
      if (typeof i18nT === "function") {
        const v = i18nT(key, fallback);
        if (v && v !== key) return v;
      }
    } catch (_) {}
    return fallback;
  }
  function _e(v) {
    return typeof esc === "function" ? esc(String(v == null ? "" : v))
      : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function money(v) {
    try { if (typeof fmtMoney === "function") return fmtMoney(Number(v) || 0); } catch (_) {}
    return `$${Math.round(Number(v) || 0)}`;
  }
  function input() {
    if (window.TripStore && typeof TripStore.getInput === "function") return TripStore.getInput();
    return { travelers: { adults: S.profile.adults, children: S.profile.children }, budget: S.budget, preferences: S.prefs, origin: S.profile.origin };
  }
  function selections() {
    if (window.TripStore && typeof TripStore.getSelections === "function") return TripStore.getSelections();
    return { destination: S.selectedDest, flight: S.selectedFlight, hotel: S.selectedHotel, car: S.selectedCar, attractions: S.selectedAttractions || [] };
  }
  function results() {
    if (window.TripStore && typeof TripStore.getResults === "function") return TripStore.getResults();
    return { destinations: S.destinations, flights: S.flights, hotels: S.hotels, carRentals: S.carRentals, attractions: S.attractions, itinerary: S.itinerary, skipped: {} };
  }
  function skipped(res, key) {
    const sk = (res && res.skipped) || {};
    if (key === "flights") return !!(sk.flights || S.flightsSkipped);
    if (key === "hotels") return !!(sk.hotels || S.hotelsSkipped);
    if (key === "car") return !!(sk.car || S.carSkipped);
    if (key === "attractions") return !!(sk.attractions || S.attractionsSkipped);
    return false;
  }
  function railMode() { return (S && S._railMode === "assistant") ? "assistant" : "draft"; }
  function setRailMode(mode, rerender) {
    if (!S) return;
    S._railMode = mode === "assistant" ? "assistant" : "draft";
    S._railFocusMode = S._railMode;
    if (mode === "assistant") { S.agentLogOpen = true; S._eventsCollapsed = false; }
    else { S.agentLogOpen = false; }
    if (rerender !== false && typeof render === "function") render();
  }

  function budgetModel() {
    const inp = input(); const sel = selections(); const res = results();
    let b;
    try { b = computeBudget(); } catch (_) {
      b = { nights: 0, days: 1, travelers: 1, flights: 0, hotels: 0, car: 0, attractions: 0, onSite: 0, total: 0, budget: Number((inp.budget && inp.budget.total) || 0) };
    }
    const itineraryReady = !!(res.itinerary && Array.isArray(res.itinerary.days) && res.itinerary.days.length);
    const cats = [
      { key: "flights", label: T("rail.flights", "Flights"), priced: sel.flight != null || skipped(res, "flights"), amount: Number(b.flights || 0) },
      { key: "hotels", label: T("rail.hotels", "Hotels"), priced: sel.hotel != null || skipped(res, "hotels"), amount: Number(b.hotels || 0) },
      { key: "car", label: T("rail.car", "Car"), priced: sel.car != null || skipped(res, "car"), amount: Number(b.car || 0) },
      { key: "attractions", label: T("rail.attractions", "Attractions"), priced: skipped(res, "attractions") || (Array.isArray(sel.attractions) && sel.attractions.length > 0), amount: Number(b.attractions || 0) },
      { key: "onsite", label: T("rail.onsite", "Food & local"), priced: itineraryReady, amount: Number(b.onSite || 0) },
    ];
    const priced = cats.filter((c) => c.priced);
    const unpriced = cats.filter((c) => !c.priced);
    const planned = priced.reduce((sum, c) => sum + Number(c.amount || 0), 0);
    const totalBudget = Number((inp.budget && inp.budget.total) || 0);
    return { inp, sel, res, sk: (res && res.skipped) || {}, b, cats, priced, unpriced, planned, totalBudget, itineraryReady };
  }

  function targetMath(m) {
    const total = m.totalBudget;
    const travelers = Math.max(1, Number(m.b.travelers || 1));
    const days = Math.max(1, Number(m.b.days || 1));
    if (!(total > 0)) return `<div class="rail-card" data-testid="rail-budget-target"><div class="rail-card-title">${_e(T("rail.budgetMath", "Budget math"))}</div><div class="rail-muted">${_e(T("rail.checkBudget", "Set a trip budget."))}</div></div>`;
    const perPerson = total / travelers;
    const perDay = total / (travelers * days);
    return `<div class="rail-card" data-testid="rail-budget-target">
      <div class="rail-card-title">${_e(T("rail.budgetMath", "Budget math"))}</div>
      <div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.perPerson", "per person"))}</span><strong>${_e(money(perPerson))}</strong></div>
      <div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.perDay", "per person / day"))}</span><strong>${_e(money(perDay))}</strong></div>
      <div class="rail-muted">${_e(T("rail.targetNote", "Target for {days} day(s) and {travelers} traveler(s).").replace("{days}", String(days)).replace("{travelers}", String(travelers)))}</div>
    </div>`;
  }

  function budgetCard(m) {
    // The context bar above owns the total/progress summary. This card owns
    // only the cost breakdown and unpriced completeness.
    const priced = m.cats.filter((c) => c.priced);
    const rows = priced.map((c) => `<div class="rail-break-row"><span>${_e(c.label)}</span><span>${_e(money(c.amount))}</span></div>`).join("");
    const unpriced = m.unpriced.length ? `<div class="rail-budget-status is-partial">${_e(T("rail.unpriced", "{n} cost(s) unpriced").replace("{n}", String(m.unpriced.length)))}</div>` : "";
    if (!priced.length) {
      const hint = currentPhaseCard() || T("rail.costsLater", "Costs will appear here as you choose options.");
      return `<div class="rail-card rail-budget" data-testid="rail-budget">
        <div class="rail-card-title">${_e(T("rail.costBreakdown", "Cost breakdown"))}</div>
        <div class="rail-muted">${_e(hint)}</div>
      </div>`;
    }
    return `<div class="rail-card rail-budget" data-testid="rail-budget">
      <div class="rail-card-title">${_e(T("rail.costBreakdown", "Cost breakdown"))}</div>
      ${rows}${unpriced}
    </div>`;
  }

  function checksFor(m) {
    const checks = [];
    const phase = Number(S.phase || 0);
    const datesOk = m.inp.budget && m.inp.budget.dateFrom && m.inp.budget.dateTo && m.inp.budget.dateTo >= m.inp.budget.dateFrom;
    if (!datesOk) checks.push({ level: "warn", text: T("rail.checkDates", "Check your trip dates."), phase: 1 });
    if (!(m.totalBudget > 0)) checks.push({ level: "warn", text: T("rail.checkBudget", "Set a trip budget."), phase: 1 });
    if (phase >= 3) {
      if (m.totalBudget > 0 && m.priced.length > 0 && m.planned > m.totalBudget) {
        checks.push({ level: "warn", text: T("rail.checkOver", "Over budget by {amount}.").replace("{amount}", money(m.planned - m.totalBudget)), phase: 1 });
      } else if (m.totalBudget > 0 && m.unpriced.length === 0 && m.planned <= m.totalBudget) {
        checks.push({ level: "ok", text: T("rail.checkFits", "Everything fits your budget so far."), phase: 0 });
      }
      if (phase > 4 && m.sel.flight == null && !skipped(m.res, "flights")) checks.push({ level: "warn", text: T("rail.checkFlightMissing", "Flights are not chosen yet."), phase: 4 });
      const nights = Number(m.b.nights || 0);
      if (phase > 5 && m.sel.hotel == null && !skipped(m.res, "hotels")) checks.push({ level: "warn", text: T("rail.checkHotelMissing", "Hotel is not chosen yet."), phase: 5 });
      else if (phase >= 5 && m.sel.hotel != null) {
        const h = (m.res.hotels || [])[m.sel.hotel];
        const have = h ? Number(h.nights || 0) : 0;
        if (have > 0 && nights > 0 && have !== nights) checks.push({ level: "warn", text: T("rail.checkHotelNights", "Hotel covers {have} of {need} nights.").replace("{have}", String(have)).replace("{need}", String(nights)), phase: 5 });
      }
      if (phase > 7 && (!Array.isArray(m.sel.attractions) || !m.sel.attractions.length) && !skipped(m.res, "attractions")) {
        checks.push({ level: "warn", text: T("rail.checkAttractionsMissing", "No attractions selected (or skip this step)."), phase: 7 });
      }
      if (phase >= 8 && m.itineraryReady) {
        const idx = (m.res.itinerary.days || []).findIndex((d) => !(d.items || []).length);
        if (idx >= 0) checks.push({ level: "warn", text: T("rail.checkDayEmpty", "Day {day} has no activities yet.").replace("{day}", String(idx + 1)), phase: 8 });
      }
    }
    return checks.slice(0, 2);
  }
  function checksHtml(m) {
    const checks = checksFor(m);
    if (!checks.length) return "";
    return `<div class="rail-checks" data-testid="rail-checks">${checks.map((c) => `<div class="rail-check is-${_e(c.level)}"><span class="rail-check-icon" aria-hidden="true">${c.level === "ok" ? "✓" : "!"}</span><span>${_e(c.text)}</span>${c.phase ? `<button type="button" class="rail-link" data-rail-jump="${c.phase}">${_e(T("rail.fix", "Open"))}</button>` : ""}</div>`).join("")}</div>`;
  }

  function frameHtml() {
    const m = budgetModel();
    const inp = m.inp;
    const progress = Math.max(Number(S.maxPhase || 0), Number(S.phase || 0));
    const datesOk = !!(inp.budget && inp.budget.dateFrom && inp.budget.dateTo && inp.budget.dateTo >= inp.budget.dateFrom);
    const items = [
      { ok: progress >= 1, label: T("rail.setupOrigin", "Travelers & departure") },
      { ok: progress >= 2 && datesOk && m.totalBudget > 0, label: T("rail.setupDates", "Dates & budget") },
      { ok: progress >= 3, label: T("rail.setupPrefs", "Travel preferences") },
    ];
    const checklist = `<div class="rail-card" data-testid="rail-frame"><div class="rail-card-title">${_e(T("rail.setupTitle", "Before options"))}</div>
      ${items.map((it) => `<div class="rail-setup-row${it.ok ? " is-done" : ""}"><span class="rail-check-icon" aria-hidden="true">${it.ok ? "✓" : "○"}</span><span>${_e(it.label)}</span></div>`).join("")}
      <div class="rail-muted">${_e(T("rail.setupNote", "The context bar tracks the facts above; your draft fills with decisions and prices once you start choosing options."))}</div>
    </div>`;
    return checklist + targetMath(m) + checksHtml(m);
  }

  function ledgerHtml() {
    // The context bar already lists the chosen trip facts and the running
    // total, so the rail owns only the cost breakdown, completeness and checks.
    const m = budgetModel();
    return budgetCard(m) + checksHtml(m);
  }

  function currentPhaseCard() {
    // A quiet "what this step decides" reminder; no duplicate values from the
    // context bar. Only shown when there is no cost breakdown yet.
    const phase = Number(S.phase || 0);
    const map = {
      3: T("rail.stepDest", "Pick one destination from the list. Nothing is booked."),
      4: T("rail.stepFlights", "Pick a flight or skip it if you book on your own."),
      5: T("rail.stepHotels", "Pick a stay or skip it and arrange your own."),
      6: T("rail.stepCar", "A car is optional — skip it if you don't need one."),
      7: T("rail.stepAttractions", "Choose the attractions you want in the plan."),
    };
    return map[phase] || "";
  }

  function day1Html() {
    const m = budgetModel();
    const itin = m.res.itinerary || {};
    const days = Array.isArray(itin.days) ? itin.days : [];
    const day1 = days[0] || null;
    const first = day1 && Array.isArray(day1.items) && day1.items.length ? day1.items.slice().sort((a, b) => String(a.time || "").localeCompare(String(b.time || "")))[0] : null;
    const today = new Date(); today.setHours(12, 0, 0, 0);
    let daysUntil = null;
    try {
      const start = new Date(String(m.inp.budget.dateFrom || "") + "T12:00:00");
      if (!isNaN(start.getTime())) daysUntil = Math.round((start - today) / 86400000);
    } catch (_) {}
    const summary = (typeof S.weather === "string" ? S.weather : (S.weather && (S.weather.summary || S.weather.label)) || "");
    let forecastLine = "";
    if (summary) forecastLine = String(summary).slice(0, 140);
    else if (daysUntil != null && daysUntil > 15) forecastLine = T("rail.forecastUnavailable", "Forecast available within 15 days of departure.");
    else forecastLine = T("rail.forecastNone", "No forecast saved yet.");
    const bookings = [];
    const fl = m.sel.flight != null && m.res.flights ? m.res.flights[m.sel.flight] : null;
    const ht = m.sel.hotel != null && m.res.hotels ? m.res.hotels[m.sel.hotel] : null;
    const cr = m.sel.car != null && m.res.carRentals ? m.res.carRentals[m.sel.car] : null;
    if (fl && fl.confirmation) bookings.push(`${T("rail.flights", "Flights")}: ${fl.confirmation}`);
    if (ht && ht.confirmation) bookings.push(`${T("rail.hotels", "Hotels")}: ${ht.confirmation}`);
    if (cr && cr.confirmation) bookings.push(`${T("rail.car", "Car")}: ${cr.confirmation}`);
    const preview = `<div class="rail-card" data-testid="rail-day1"><div class="rail-card-title">${_e(T("rail.day1Title", "Day 1 preview"))}</div>
      ${day1 ? `<div class="rail-day-head">${_e(T("rail.day", "Day"))} 1 · ${_e(day1.title || "")}</div>` : `<div class="rail-muted">${_e(T("rail.noStops", "No activities planned yet"))}</div>`}
      ${first ? `<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.firstStop", "First stop"))}</span><strong>${_e([first.time, first.activity].filter(Boolean).join(" · "))}</strong></div>${first.location ? `<div class="rail-muted rail-day-loc">${_e(first.location)}</div>` : ""}` : ""}
      ${days.length ? `<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.daysCount", "Itinerary"))}</span><span>${_e(String(days.length))} ${_e(T("rail.daysUnit", "days"))}${itin.totalEstimatedCost != null ? ` · ${_e(T("rail.estimatedCost", "estimated"))} ${_e(money(itin.totalEstimatedCost))}` : ""}</span></div>` : ""}
      <div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.forecast", "Forecast"))}</span><span>${_e(forecastLine)}</span></div>
      ${bookings.length ? `<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.bookings", "Confirmed bookings"))}</span><span>${_e(bookings.join(" · "))}</span></div>` : ""}
      <button type="button" class="rail-assistant-link" data-rail-mode-link="assistant">${_e(T("rail.askAssistant", "Ask Assistant about weather & events"))}</button>
    </div>`;
    return budgetCard(m) + preview + checksHtml(m);
  }

  function draftHtml() {
    const phase = Number(S.phase || 0);
    if (phase <= 2) return frameHtml();
    if (phase >= 8) return day1Html();
    return ledgerHtml();
  }

  function ensureStructure() {
    const side = document.getElementById("sideCol");
    if (!side) return null;
    const inner = side.querySelector(".side-col-inner") || side;
    let head = document.getElementById("tripRailTabs");
    let draft = document.getElementById("tripDraftRail");
    let assistant = document.getElementById("tripAssistantRail");
    if (!head || !draft || !assistant || !inner.contains(head) || !inner.contains(assistant)) {
      ["tripRailTabs", "tripDraftRail", "tripAssistantRail"].forEach((id) => {
        const old = document.getElementById(id);
        if (old) old.remove();
      });
      inner.insertAdjacentHTML("afterbegin",
        `<div class="trip-rail-tabs" id="tripRailTabs" role="tablist" aria-label="${_e(T("rail.title", "Trip draft"))}"></div>
        <section class="trip-draft-rail" id="tripDraftRail" role="tabpanel" aria-labelledby="tripDraftTab"></section>
        <section class="trip-assistant-rail" id="tripAssistantRail" role="tabpanel" aria-labelledby="tripAssistantTab" hidden></section>`);
      head = document.getElementById("tripRailTabs");
      draft = document.getElementById("tripDraftRail");
      assistant = document.getElementById("tripAssistantRail");
    }
    return { side, inner, head, draft, assistant };
  }

  function ensureChip() {
    let chip = document.getElementById("railAssistantChip");
    if (!chip) {
      chip = document.createElement("button");
      chip.type = "button";
      chip.id = "railAssistantChip";
      chip.className = "rail-assistant-chip";
      chip.setAttribute("aria-controls", "tripAssistantRail");
      chip.addEventListener("click", () => setRailMode("assistant"));
      document.body.appendChild(chip);
    }
    chip.setAttribute("aria-label", T("rail.openAssistant", "Open Assistant"));
    chip.setAttribute("aria-expanded", railMode() === "assistant" ? "true" : "false");
    chip.innerHTML = `<span class="rail-chip-dot" aria-hidden="true">✦</span><span>${_e(T("rail.assistant", "Assistant"))}</span>`;
    return chip;
  }

  function humanEventText(e) {
    const raw = String((e && e.text) || "").trim();
    if (!raw) return "";
    if (typeof window.humanizeEventText === "function") return window.humanizeEventText(raw);
    return raw;
  }

  function assistantModel() {
    const log = Array.isArray(S.agentEventLog) ? S.agentEventLog : [];
    const items = log.map(humanEventText).map((t) => String(t || "").trim()).filter(Boolean);
    const recent = [];
    items.forEach((t) => { if (!recent.length || recent[recent.length - 1] !== t) recent.push(t); });
    let kind = "idle", label = T("rail.assistIdle", "No activity yet"), hint = T("rail.assistIdleHint", "Ask Assistant to plan, check weather or prepare changes.");
    if (S.loading) {
      kind = "working";
      label = T("rail.assistWorking", "Assistant is working…");
      hint = recent.length ? recent[recent.length - 1] : "";
    } else if (S.error) {
      kind = "error";
      label = T("rail.assistError", "Stopped with an issue");
      hint = String(S.error).slice(0, 160);
    } else if (recent.length) {
      kind = "ready";
      label = recent[recent.length - 1];
      hint = T("rail.assistCount", "{n} update(s) recorded").replace("{n}", String(items.length));
    }
    return { log, items, recent, kind, label, hint };
  }

  function bindAssistantOpen(root, closeMobileSheet) {
    root.querySelectorAll("[data-rail-open-assistant]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          if (closeMobileSheet && typeof window !== "undefined" && window.innerWidth <= 820) {
            S.agentLogOpen = false;
            if (typeof applyEventsOpenState === "function") applyEventsOpenState();
          }
          if (typeof window.openAssistantFromPlanning === "function") await window.openAssistantFromPlanning();
          else if (typeof window.openAgentSheet === "function") await window.openAgentSheet();
        } catch (_) {}
      });
    });
  }

  function assistantHtml() {
    const m = assistantModel();
    const persisted = !!S._serverTripId;
    const openLabel = persisted ? T("rail.assistOpenReady", "Open Assistant") : T("rail.assistOpenSaved", "Save draft & open Assistant");
    const openHint = persisted
      ? T("rail.assistOpenReadyHint", "Review proposals, missions, trip brief and preferences.")
      : T("rail.assistOpenSavedHint", "Assistant works on a saved trip — the current draft will be saved first.");
    const updates = m.recent.slice(-3).reverse();
    return `<div class="rail-assistant" data-testid="rail-assistant">
      <div class="rail-card rail-assistant-card">
        <div class="rail-card-title">${_e(T("rail.assistant", "Assistant"))}</div>
        <div class="rail-assistant-state is-${_e(m.kind)}" role="status">
          <span class="rail-assistant-dot" aria-hidden="true"></span>
          <div class="rail-assistant-copy">
            <strong>${_e(m.label)}</strong>
            ${m.hint ? `<div class="rail-muted">${_e(m.hint)}</div>` : ""}
          </div>
        </div>
        <button type="button" class="rail-assistant-open" data-rail-open-assistant="1">${_e(openLabel)}</button>
        <div class="rail-muted">${_e(openHint)}</div>
      </div>
      ${updates.length ? `<div class="rail-card rail-assistant-recent" data-testid="rail-assistant-recent">
        <div class="rail-card-title">${_e(T("rail.recentUpdates", "Recent updates"))}</div>
        ${updates.map((t) => `<div class="rail-update-row">${_e(t)}</div>`).join("")}
      </div>` : ""}
      <div class="rail-muted rail-assistant-hint">${_e(T("rail.assistantOpenHint", "Proposals, missions, trip brief and preferences are in Assistant."))}</div>
    </div>`;
  }

  function renderMobileAssistant(html) {
    const body = document.getElementById("eventsBody");
    if (!body) return;
    let host = document.getElementById("tripAssistantMobile");
    if (!host) {
      host = document.createElement("div");
      host.id = "tripAssistantMobile";
      host.className = "rail-assistant-mobile";
      body.insertBefore(host, body.children[1] || null);
    }
    host.innerHTML = html;
    bindAssistantOpen(host, true);
  }

  function renderTripRail() {
    if (typeof S === "undefined" || !S) return;
    const chip = ensureChip();
    if (Number(S.phase) > 8) {
      chip.hidden = true;
      return;
    }
    const st = ensureStructure();
    if (!st) return;
    const { inner, head, draft, assistant } = st;
    if (chip.parentElement !== inner) inner.appendChild(chip);
    const mode = railMode();
    inner.classList.toggle("rail-mode-draft", mode === "draft");
    inner.classList.toggle("rail-mode-assistant", mode === "assistant");
    head.innerHTML = `
      <button type="button" class="trip-rail-tab" role="tab" id="tripDraftTab" data-rail-mode="draft" aria-controls="tripDraftRail" aria-selected="${mode === "draft" ? "true" : "false"}">${_e(T("rail.title", "Trip draft"))}</button>
      <button type="button" class="trip-rail-tab" role="tab" id="tripAssistantTab" data-rail-mode="assistant" aria-controls="tripAssistantRail" aria-selected="${mode === "assistant" ? "true" : "false"}">${_e(T("rail.assistant", "Assistant"))}</button>`;
    head.querySelectorAll("[data-rail-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.getAttribute("data-rail-mode") === "assistant" ? "assistant" : "draft";
        if (next !== railMode()) setRailMode(next);
      });
    });
    if (S._railFocusMode) {
      const want = S._railFocusMode;
      S._railFocusMode = null;
      const activeTab = head.querySelector(`[data-rail-mode="${want}"]`);
      if (activeTab && typeof activeTab.focus === "function") { try { activeTab.focus({ preventScroll: true }); } catch (_) {} }
    }
    draft.hidden = mode !== "draft";
    assistant.hidden = mode !== "assistant";
    if (mode === "draft") {
      assistant.innerHTML = "";
      draft.innerHTML = draftHtml();
      draft.querySelectorAll("[data-rail-jump]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const p = Number(btn.getAttribute("data-rail-jump"));
          if (Number.isFinite(p) && typeof setPhase === "function") setPhase(p);
        });
      });
      draft.querySelectorAll("[data-rail-mode-link]").forEach((btn) => {
        btn.addEventListener("click", () => setRailMode(btn.getAttribute("data-rail-mode-link") || "assistant"));
      });
    } else {
      draft.innerHTML = "";
      assistant.innerHTML = assistantHtml();
      bindAssistantOpen(assistant, false);
    }
    renderMobileAssistant(assistantHtml());
    chip.hidden = !(mode === "draft");
    chip.setAttribute("aria-expanded", mode === "assistant" ? "true" : "false");
  }

  function injectTripRailMobile(app) {
    if (typeof S === "undefined" || !S || S.phase > 8 || !app) return;
    const col = app.querySelector(".column");
    if (!col) return;
    const old = col.querySelector("#tripDraftMobile");
    if (old) old.remove();
    const m = budgetModel();
    let summary = "";
    if (Number(S.phase) <= 2) {
      const total = m.totalBudget;
      summary = total > 0 ? `${T("rail.budgetTarget", "Budget target")}: ${money(total)}` : T("rail.setupTitle", "Before options");
    } else if (Number(S.phase) >= 8) {
      summary = T("rail.day1Title", "Day 1 preview");
    } else if (m.priced.length) {
      summary = `${T("rail.planned", "Planned so far")}: ${money(m.planned)} / ${money(m.totalBudget)}`;
    } else {
      summary = T("rail.draftTitle", "Trip draft");
    }
    const checks = checksFor(m).length;
    const html = `<details class="trip-draft-mobile" id="tripDraftMobile" data-testid="trip-draft-mobile">
      <summary><span class="rail-mobile-title">${_e(T("rail.draftTitle", "Trip draft"))}</span><span class="rail-mobile-sum">${_e(summary)}</span>${checks ? `<span class="rail-mobile-check">${_e(String(checks))} !</span>` : ""}</summary>
      <div class="trip-draft-mobile-body">${draftHtml()}</div>
    </details>`;
    col.insertAdjacentHTML("afterbegin", html);
    const det = col.querySelector("#tripDraftMobile");
    if (det) {
      det.open = !!S._railMobileOpen;
      det.addEventListener("toggle", () => { S._railMobileOpen = !!det.open; });
      det.querySelectorAll("[data-rail-jump]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const p = Number(btn.getAttribute("data-rail-jump"));
          if (Number.isFinite(p) && typeof setPhase === "function") setPhase(p);
        });
      });
    }
  }

  window.renderTripRail = renderTripRail;
  window.injectTripRailMobile = injectTripRailMobile;
  window.setRailMode = setRailMode;
})();
