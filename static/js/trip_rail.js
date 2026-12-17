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
  function railMode() {
    if (!S) return "draft";
    if (S._railMode === "log" && S.assistantDebugLog) return "log";
    return "draft";
  }
  function setRailMode(mode, rerender) {
    if (!S) return;
    S._railMode = (mode === "log" && S.assistantDebugLog) ? "log" : "draft";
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
      { key: "flights", stepPhase: 4, label: T("rail.flights", "Flights"), priced: sel.flight != null || skipped(res, "flights"), amount: Number(b.flights || 0) },
      { key: "hotels", stepPhase: 5, label: T("rail.hotels", "Hotels"), priced: sel.hotel != null || skipped(res, "hotels"), amount: Number(b.hotels || 0) },
      { key: "car", stepPhase: 6, label: T("rail.car", "Car Rental"), priced: sel.car != null || skipped(res, "car"), amount: Number(b.car || 0) },
      { key: "attractions", stepPhase: 7, label: T("rail.attractions", "Attractions"), priced: skipped(res, "attractions") || (Array.isArray(sel.attractions) && sel.attractions.length > 0), amount: Number(b.attractions || 0) },
      { key: "onsite", stepPhase: 8, label: T("rail.onsite", "Food & local transport"), priced: itineraryReady, amount: Number(b.onSite || 0) },
    ];
    const priced = cats.filter((c) => c.priced);
    const unpriced = cats.filter((c) => !c.priced);
    const planned = priced.reduce((sum, c) => sum + Number(c.amount || 0), 0);
    const totalBudget = Number((inp.budget && inp.budget.total) || 0);
    return { inp, sel, res, sk: (res && res.skipped) || {}, b, cats, priced, unpriced, planned, totalBudget, itineraryReady };
  }

  function tripFactsCard(m) {
    const inp = m.inp || {};
    const phase = Number(S.phase || 0);
    if (phase <= 0) return "";
    const dest = phase >= 3 && m.sel.destination != null && m.res.destinations ? m.res.destinations[m.sel.destination] : null;
    const origin = String(inp.origin || "").trim();
    const b = inp.budget || {};
    const travelers = Math.max(1, Number(m.b.travelers || 1));
    const rows = [];
    // Only facts confirmed on previous steps — never mirror the form the user
    // is currently filling in (e.g. on Dates & budget show only travelers/from).
    if (dest) {
      rows.push(`<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.itemDestination", "Destination"))}</span><strong>${_e((origin || "…") + " → " + dest.name + (dest.country ? ", " + dest.country : ""))}</strong></div>`);
    } else if (origin) {
      rows.push(`<div class="rail-frame-row"><span class="rail-muted">${_e(T("ctx.from", "From"))}</span><strong>${_e(origin)}</strong></div>`);
    }
    rows.push(`<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.travelers", "Travelers"))}</span><span>${_e(typeof _ctxTravelers === "function" ? _ctxTravelers(travelers, T) : String(travelers))}</span></div>`);
    if (phase >= 2) {
      if (b.dateFrom && b.dateTo) {
        const n = tripNights(b.dateFrom, b.dateTo);
        const d = days(b.dateFrom, b.dateTo);
        rows.push(`<div class="rail-frame-row"><span class="rail-muted">${_e(T("rail.dates", "Dates"))}</span><span>${_e(fmtDate(b.dateFrom) + " – " + fmtDate(b.dateTo))}${n > 0 ? `<br><span class="rail-muted">${_e(plural(n, "night") + " · " + plural(d, "day"))}</span>` : ""}</span></div>`);
      }
    }
    if (!rows.length) return "";
    return `<div class="rail-card rail-facts" data-testid="rail-trip-facts"><div class="rail-card-title">${_e(T("rail.tripSummary", "Your choices"))}</div>${rows.join("")}</div>`;
  }

  function budgetCard(m) {
    const phase = Number(S.phase || 0);
    const pricedCats = m.cats.filter((c) => c.priced);
    // Confirmed = chosen on previous steps; pending = chosen on the current step.
    const approvedCats = pricedCats.filter((c) => phase > c.stepPhase).filter((c) => Number(c.amount || 0) > 0);
    const pendingCats = pricedCats.filter((c) => phase === c.stepPhase).filter((c) => Number(c.amount || 0) > 0);
    const approvedTotal = approvedCats.reduce((n, c) => n + Number(c.amount || 0), 0);
    const totalBudget = Number(m.totalBudget || 0);
    const pct = totalBudget > 0 ? Math.min(100, Math.max(0, Math.round(approvedTotal / totalBudget * 100))) : 0;
    const overBy = (totalBudget > 0 && m.priced.length > 0 && m.planned > totalBudget) ? (m.planned - totalBudget) : 0;
    const rowHtml = (c, pending) => `<div class="rail-break-row${pending ? " is-pending" : ""}"${pending ? ' data-pending="true"' : ""}><span>${_e(c.label)}</span><span>${_e(money(c.amount))}</span></div>`;
    const approvedRows = approvedCats.map((c) => rowHtml(c, false)).join("");
    const pendingRows = pendingCats.map((c) => rowHtml(c, true)).join("");
    const overRow = overBy > 0
      ? `<div class="rail-break-row is-over" data-testid="rail-over-budget"><span>${_e(T("rail.overBudget", "Over budget by"))}</span><span>${_e(money(overBy))}</span></div>`
      : "";
    return `<div class="rail-card rail-budget" data-testid="rail-budget">
      <div class="rail-card-title">${_e(T("rail.costBreakdown", "Budget & costs"))}</div>
      <div class="rail-frame-row rail-budget-total"><span class="rail-muted">${_e(T("rail.totalBudget", "Total budget"))}</span><strong>${_e(totalBudget > 0 ? money(totalBudget) : "—")}</strong></div>
      ${approvedTotal > 0 ? `<div class="rail-facts-meter"><div class="rail-facts-track" role="progressbar" aria-label="${_e(T("a11y.budgetUsed", "Trip budget used"))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-valuetext="${pct}%"><div class="rail-facts-fill" style="width:${pct}%;background:${approvedTotal > totalBudget ? "var(--danger)" : approvedTotal / totalBudget > 0.85 ? "var(--gold)" : "var(--accent2)"}"></div></div></div>` : ""}
      ${approvedRows}${pendingRows}${overRow}
    </div>`;
  }

  function checksFor(m) {
    const checks = [];
    const phase = Number(S.phase || 0);
    const datesOk = m.inp.budget && m.inp.budget.dateFrom && m.inp.budget.dateTo && m.inp.budget.dateTo >= m.inp.budget.dateFrom;
    if (!datesOk) checks.push({ level: "warn", text: T("rail.checkDates", "Check your trip dates."), phase: 1 });
    if (!(m.totalBudget > 0)) checks.push({ level: "warn", text: T("rail.checkBudget", "Set a trip budget."), phase: 1 });
    if (phase >= 3) {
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
    const phase = Number(S.phase || 0);
    // Nothing is known before the user fills the first step — show a calm
    // empty state instead of budget math derived from prefilled defaults.
    if (phase <= 0) {
      return `<div class="rail-card rail-empty-draft" data-testid="rail-empty-draft"><div class="rail-muted">${_e(T("rail.emptyDraftHint", "Your trip draft builds here as you fill in the steps."))}</div></div>`;
    }
    // Phase 1 is Dates & budget itself: do not calculate budget math from
    // values the user is still editing.
    if (phase === 1) return tripFactsCard(m);
    return tripFactsCard(m) + budgetCard(m) + checksHtml(m);
  }

  function ledgerHtml() {
    const m = budgetModel();
    return tripFactsCard(m) + budgetCard(m) + checksHtml(m);
  }


  function tripProgressCardHtml(m) {
    const sel = m.sel || {};
    const res = m.res || {};
    const sk = res.skipped || {};
    const pick = T("rail.notPicked", "Not chosen yet");
    const skipped = T("rail.skipped", "Skipped");
    const dest = sel.destination != null && res.destinations ? res.destinations[sel.destination] : null;
    const fl = sel.flight != null && res.flights ? res.flights[sel.flight] : null;
    const ht = sel.hotel != null && res.hotels ? res.hotels[sel.hotel] : null;
    const cr = sel.car != null && res.carRentals ? res.carRentals[sel.car] : null;
    const attrs = Array.isArray(sel.attractions) ? sel.attractions : [];
    const itin = res.itinerary || null;
    const days = itin && Array.isArray(itin.days) ? itin.days.length : 0;
    const isSkipped = (key) => !!(sk[key] || (key === "flights" && S.flightsSkipped) || (key === "hotels" && S.hotelsSkipped) || (key === "car" && S.carSkipped) || (key === "attractions" && S.attractionsSkipped));
    const rows = [
      { phase: 3, label: T("rail.itemDestination", "Destination"), ok: !!dest, skipped: false, value: dest ? dest.name : pick },
      { phase: 4, label: T("rail.flights", "Flights"), ok: !!fl, skipped: !fl && isSkipped("flights"), value: fl ? fl.airline : (isSkipped("flights") ? skipped : pick) },
      { phase: 5, label: T("rail.hotels", "Hotels"), ok: !!ht, skipped: !ht && isSkipped("hotels"), value: ht ? ht.name : (isSkipped("hotels") ? skipped : pick) },
      { phase: 6, label: T("rail.car", "Car Rental"), ok: !!cr, skipped: !cr && isSkipped("car"), value: cr ? `${cr.company || ""} ${cr.model || ""}`.trim() : (isSkipped("car") ? skipped : pick) },
      { phase: 7, label: T("rail.attractions", "Attractions"), ok: attrs.length > 0, skipped: !attrs.length && isSkipped("attractions"), value: attrs.length ? T("rail.selectedCount", "{n} selected").replace("{n}", String(attrs.length)) : (isSkipped("attractions") ? skipped : pick) },
      { phase: 8, label: T("rail.itinerary", "Itinerary"), ok: days > 0, skipped: false, value: days > 0 ? T("rail.daysPlanned", "{n} days planned").replace("{n}", String(days)) : pick },
    ];
    const doneCount = rows.filter((r) => r.ok || r.skipped).length;
    const rowsHtml = rows.map((r) => `<button type="button" class="rail-progress-row${r.ok ? " is-done" : ""}${r.skipped ? " is-skipped" : ""}${Number(S.phase) === r.phase ? " is-current" : ""}" data-rail-jump="${r.phase}" aria-label="${_e(r.label)}: ${_e(r.ok ? r.value : (r.skipped ? skipped : pick))}" title="${_e(r.label)} — ${_e(r.ok ? r.value : (r.skipped ? skipped : pick))}">
      <span class="rail-progress-ico" aria-hidden="true">${r.ok ? "✓" : (r.skipped ? "–" : "○")}</span>
      <span class="rail-progress-text"><span class="rail-progress-label">${_e(r.label)}</span>${(r.ok || r.skipped) ? `<span class="rail-progress-value">${_e(r.value)}</span>` : ""}</span>
    </button>`).join("");
    return `<div class="rail-card rail-progress" data-testid="rail-trip-progress">
      <div class="rail-card-title rail-progress-title"><span>${_e(T("rail.draftProgress", "Trip draft progress"))}</span><span class="rail-progress-count">${doneCount}/${rows.length}</span></div>
      <div class="rail-progress-list">${rowsHtml}</div>
    </div>`;
  }

  function draftHtml(includeProgress) {
    const phase = Number(S.phase || 0);
    if (phase <= 2) return frameHtml();
    // Desktop already shows step progress in the left menu; only the mobile
    // drawer needs the compact progress grid.
    const progress = includeProgress ? tripProgressCardHtml(budgetModel()) : "";
    return ledgerHtml() + progress;
  }

  function tripLogRailHtml() {
    const entries = Array.isArray(S.agentDebugLog) ? S.agentDebugLog : [];
    const rows = entries.map((e) => {
      const text = String(e.text || "").trim();
      const raw = String(e.raw || "").trim();
      const hasDetail = !!raw && raw !== text;
      return `<div class="rail-log-row" data-testid="rail-log-row">
        <div class="rail-log-meta"><span>${_e(e.time || "")}</span>${e.type ? `<span class="rail-log-type">${_e(e.type)}</span>` : ""}</div>
        <div class="rail-log-text">${_e(text || raw || "—")}</div>
        ${hasDetail ? `<details class="rail-log-details"><summary>${_e(T("rail.logPayload", "Payload"))}</summary><pre class="rail-log-detail">${_e(raw)}</pre></details>` : ""}
      </div>`;
    }).join("");
    return `<div class="rail-log" data-testid="rail-assistant-debug-log">
      <div class="rail-log-head">
        <div class="rail-card-title">${_e(T("rail.assistantLog", "Assistant log"))}${entries.length ? `<span class="rail-log-count">${entries.length}</span>` : ""}</div>
        <button type="button" class="rail-link${entries.length ? "" : " is-empty"}" id="railLogClearBtn" onclick="clearAssistantDebugLog()"${entries.length ? "" : " disabled"}>${_e(T("rail.logClear", "Clear"))}</button>
      </div>
      ${entries.length ? `<div class="rail-log-list" id="railDebugList">${rows}</div>` : `<div class="rail-muted">${_e(T("rail.logEmpty", "No assistant events yet. Run planning or ask Assistant — detailed events will appear here."))}</div>`}
    </div>`;
  }

  function renderTripLogRail() {
    if (!S || !S.assistantDebugLog) return;
    const el = document.getElementById("tripLogRail");
    if (!el) return;
    el.innerHTML = tripLogRailHtml();
    const list = el.querySelector("#railDebugList");
    if (list) list.scrollTop = list.scrollHeight;
  }
  window.refreshTripRailLog = renderTripLogRail;

  function ensureStructure() {
    const side = document.getElementById("sideCol");
    if (!side) return null;
    const inner = side.querySelector(".side-col-inner") || side;
    let head = document.getElementById("tripRailTabs");
    let draft = document.getElementById("tripDraftRail");
    let log = document.getElementById("tripLogRail");
    if (!head || !draft || !log || !inner.contains(head) || !inner.contains(draft) || !inner.contains(log)) {
      ["tripRailTabs", "tripDraftRail", "tripLogRail"].forEach((id) => {
        const old = document.getElementById(id);
        if (old) old.remove();
      });
      inner.insertAdjacentHTML("afterbegin",
        `<div class="trip-rail-tabs" id="tripRailTabs" aria-label="${_e(T("rail.title", "Trip draft"))}"></div>
        <section class="trip-draft-rail" id="tripDraftRail" aria-labelledby="tripDraftTab"></section>
        <section class="trip-log-rail" id="tripLogRail" aria-label="${_e(T("rail.assistantLog", "Assistant log"))}" hidden></section>`);
      head = document.getElementById("tripRailTabs");
      draft = document.getElementById("tripDraftRail");
      log = document.getElementById("tripLogRail");
    }
    return { side, inner, head, draft, log };
  }

  function renderTripRail() {
    if (typeof S === "undefined" || !S) return;
    if (Number(S.phase) > 8) return;
    const st = ensureStructure();
    if (!st) return;
    const { inner, head, draft, log } = st;
    const mode = railMode();
    const debugTabs = !!S.assistantDebugLog;
    inner.classList.toggle("rail-mode-draft", mode === "draft");
    inner.classList.toggle("rail-mode-log", mode === "log");
    head.classList.toggle("has-debug-tabs", debugTabs);
    if (debugTabs) {
      head.innerHTML = `<button type="button" class="trip-rail-tab${mode === "draft" ? " is-current" : ""}" id="tripDraftTab" data-rail-mode="draft" role="tab" aria-selected="${mode === "draft"}" aria-controls="tripDraftRail">${_e(T("rail.title", "Trip draft"))}</button><button type="button" class="trip-rail-tab${mode === "log" ? " is-current" : ""}" id="tripLogTab" data-rail-mode="log" role="tab" aria-selected="${mode === "log"}" aria-controls="tripLogRail">${_e(T("rail.assistantLog", "Assistant log"))}</button>`;
    } else {
      head.innerHTML = `<span class="trip-rail-heading" id="tripDraftTab">${_e(T("rail.title", "Trip draft"))}</span>`;
    }
    head.querySelectorAll("[data-rail-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.getAttribute("data-rail-mode") || "draft";
        if (next !== railMode()) setRailMode(next);
      });
    });
    draft.hidden = mode !== "draft";
    log.hidden = mode !== "log" || !S.assistantDebugLog;
    if (mode === "draft") {
      log.innerHTML = "";
      draft.innerHTML = draftHtml();
      draft.querySelectorAll("[data-rail-jump]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const p = Number(btn.getAttribute("data-rail-jump"));
          if (Number.isFinite(p) && typeof setPhase === "function") setPhase(p);
        });
      });
    } else {
      draft.innerHTML = "";
      renderTripLogRail();
    }
  }

  function injectTripRailMobile(app) {
    if (typeof S === "undefined" || !S || S.phase > 8 || !app) return;
    const col = app.querySelector(".column");
    if (!col) return;
    const old = col.querySelector("#tripDraftMobile");
    if (old) old.remove();
    const m = budgetModel();
    let summary = "";
    const currentPhase = Number(S.phase || 0);
    if (currentPhase <= 0) {
      summary = T("rail.startsHere", "Starts here");
    } else if (currentPhase === 1) {
      const origin = String((m.inp && m.inp.origin) || "").trim();
      const travelers = Math.max(1, Number(m.b.travelers || 1));
      const t0 = typeof _ctxTravelers === "function" ? _ctxTravelers(travelers, T) : String(travelers);
      summary = [origin, t0].filter(Boolean).join(" · ") || T("rail.startsHere", "Starts here");
    } else if (currentPhase === 2) {
      const total = m.totalBudget;
      summary = total > 0 ? `${T("rail.budgetTarget", "Budget target")}: ${money(total)}` : T("rail.startsHere", "Starts here");
    } else if (currentPhase >= 8) {
      summary = T("rail.itinerary", "Itinerary");
    } else if (m.priced.length) {
      summary = `${T("rail.planned", "Planned so far")}: ${money(m.planned)} / ${money(m.totalBudget)}`;
    } else {
      const phase = Number(S.phase || 0);
      const hints = {
        3: ["rail.mobilePickDest", "Choose a destination"],
        4: ["rail.mobilePickFlights", "Choose a flight or skip"],
        5: ["rail.mobilePickHotels", "Choose a hotel or skip"],
        6: ["rail.mobilePickCar", "Choose a car or skip"],
        7: ["rail.mobilePickAttractions", "Choose attractions or skip"],
      };
      const hint = hints[phase];
      summary = hint ? T(hint[0], hint[1]) : T("rail.draftTitle", "Trip draft");
    }
    const checks = checksFor(m).length;
    const html = `<details class="trip-draft-mobile" id="tripDraftMobile" data-testid="trip-draft-mobile">
      <summary><span class="rail-mobile-title">${_e(T("rail.draftTitle", "Trip draft"))}</span><span class="rail-mobile-sum">${_e(summary)}</span>${checks ? `<span class="rail-mobile-check">${_e(String(checks))} !</span>` : ""}</summary>
      <div class="trip-draft-mobile-body">${draftHtml(true)}</div>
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

  function closeMobileDraftSheet() {
    const el = document.getElementById("mobileDraftSheet");
    if (el) {
      el.classList.remove("is-open");
      setTimeout(() => { if (el && el.parentNode) el.remove(); }, 180);
    }
    document.body.classList.remove("mwp-sheet-open");
    const btn = document.getElementById("mobileDraftBtn");
    if (btn && typeof btn.focus === "function") btn.focus({ preventScroll: true });
  }

  function openMobileDraftSheet() {
    if (typeof S === "undefined" || !S || Number(S.phase) > 8) return;
    const old = document.getElementById("mobileDraftSheet");
    if (old) old.remove();
    const phase = Number(S.phase || 0);
    const wrap = document.createElement("div");
    wrap.className = "mwp-sheet-backdrop";
    wrap.id = "mobileDraftSheet";
    wrap.setAttribute("role", "dialog");
    wrap.setAttribute("aria-modal", "true");
    wrap.setAttribute("aria-labelledby", "mobileDraftSheetTitle");
    wrap.innerHTML = `<div class="mwp-sheet" role="document">
      <div class="mwp-sheet-handle" aria-hidden="true"></div>
      <div class="mwp-sheet-head">
        <div class="mwp-sheet-title-wrap">
          <span class="mwp-sheet-kicker">${_e(T("rail.title", "Trip draft"))} · ${_e(T("rail.stepOf", "Step"))} ${phase + 1}/9</span>
          <h2 class="mwp-sheet-title" id="mobileDraftSheetTitle">${_e(T("rail.sheetTitle", "Your trip so far"))}</h2>
        </div>
        <button type="button" class="mwp-sheet-close" id="mobileDraftCloseBtn" aria-label="${_e(T("rail.close", "Close"))}">${typeof icon === "function" ? icon("close") : "×"}</button>
      </div>
      <div class="mwp-sheet-body" id="mobileDraftSheetBody">${draftHtml(true)}</div>
    </div>`;
    document.body.appendChild(wrap);
    document.body.classList.add("mwp-sheet-open");
    wrap.addEventListener("click", (ev) => { if (ev.target === wrap) closeMobileDraftSheet(); });
    const closeBtn = wrap.querySelector("#mobileDraftCloseBtn");
    if (closeBtn) closeBtn.addEventListener("click", closeMobileDraftSheet);
    wrap.querySelectorAll("[data-rail-jump]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = Number(btn.getAttribute("data-rail-jump"));
        closeMobileDraftSheet();
        if (Number.isFinite(p) && typeof setPhase === "function") setPhase(p);
      });
    });
    requestAnimationFrame(() => {
      wrap.classList.add("is-open");
      const c = wrap.querySelector("#mobileDraftCloseBtn");
      if (c && typeof c.focus === "function") c.focus({ preventScroll: true });
    });
  }

  if (typeof window !== "undefined") {
    window.openMobileDraftSheet = openMobileDraftSheet;
    window.closeMobileDraftSheet = closeMobileDraftSheet;
    window.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && document.getElementById("mobileDraftSheet")) closeMobileDraftSheet();
    });
  }

  window.renderTripRail = renderTripRail;
  window.injectTripRailMobile = injectTripRailMobile;
  window.setRailMode = setRailMode;
})();
