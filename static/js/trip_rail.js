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
      <div class="rail-muted">${_e(T("rail.targetNote", `Target for ${days} day${days === 1 ? "" : "s"} · ${travelers} traveler${travelers === 1 ? "" : "s"}`).replace("{days}", String(days)).replace("{travelers}", String(travelers)))}</div>
    </div>`;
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
      if (m.totalBudget > 0) {
        rows.push(`<div class="rail-frame-row"><span class="rail-muted">${_e(T("budget.howMuch", "Budget"))}</span><strong>${_e(money(m.totalBudget))}</strong></div>`);
        const spent = Number(m.b.total || 0);
        const pct = Math.min(100, Math.max(0, Math.round(spent / m.totalBudget * 100)));
        rows.push(`<div class="rail-facts-meter"><div class="rail-facts-track" role="progressbar" aria-label="${_e(T("a11y.budgetUsed", "Trip budget used"))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-valuetext="${pct}%"><div class="rail-facts-fill" style="width:${pct}%;background:${spent > m.totalBudget ? "var(--danger)" : spent / m.totalBudget > 0.85 ? "var(--gold)" : "var(--accent2)"}"></div></div></div>`);
      }
    }
    if (!rows.length) return "";
    return `<div class="rail-card rail-facts" data-testid="rail-trip-facts"><div class="rail-card-title">${_e(T("rail.tripSummary", "Trip summary"))}</div>${rows.join("")}</div>`;
  }

  function budgetCard(m) {
    // Only real option picks are priced. Before flights/hotels are compared
    // there are no guessed dollar amounts here — just a calm next-step hint.
    const priced = m.cats.filter((c) => c.priced);
    const rows = priced.map((c) => `<div class="rail-break-row"><span>${_e(c.label)}</span><span>${_e(money(c.amount))}</span></div>`).join("");
    const nUnpriced = m.unpriced.length;
    const unpricedFallback = `${nUnpriced} unpriced cost${nUnpriced === 1 ? "" : "s"}`;
    const unpriced = nUnpriced ? `<div class="rail-budget-status is-partial">${_e(T("rail.unpriced", unpricedFallback).replace("{n}", String(nUnpriced)))}</div>` : "";
    if (!priced.length) {
      const hint = currentPhaseCard() || T("rail.costsLater", "Costs will appear here as you choose options.");
      return `<div class="rail-card rail-budget" data-testid="rail-budget">
        <div class="rail-card-title">${_e(T("rail.costBreakdown", "Cost breakdown"))}</div>
        <div class="rail-muted">${_e(hint)}</div>
      </div>`;
    }
    const nextHint = currentPhaseCard();
    return `<div class="rail-card rail-budget" data-testid="rail-budget">
      <div class="rail-card-title">${_e(T("rail.costBreakdown", "Cost breakdown"))}</div>
      ${rows}${unpriced}${nextHint ? `<div class="rail-budget-status">${_e(nextHint)}</div>` : ""}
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
    const phase = Number(S.phase || 0);
    // Nothing is known before the user fills the first step — show a calm
    // empty state instead of budget math derived from prefilled defaults.
    if (phase <= 0) {
      return `<div class="rail-card rail-empty-draft" data-testid="rail-empty-draft"><div class="rail-muted">${_e(T("rail.emptyDraftHint", "Your trip draft builds here as you fill in the steps."))}</div></div>`;
    }
    // Phase 1 is Dates & budget itself: do not calculate budget math from
    // values the user is still editing.
    if (phase === 1) return tripFactsCard(m);
    return tripFactsCard(m) + targetMath(m) + checksHtml(m);
  }

  function ledgerHtml() {
    const m = budgetModel();
    return tripFactsCard(m) + budgetCard(m) + checksHtml(m);
  }

  function currentPhaseCard() {
    // Reflect the actual selection immediately so a pick never leaves a stale
    // "Pick one destination..." hint behind.
    const phase = Number(S.phase || 0);
    const m = budgetModel();
    const sel = m.sel || {};
    const sk = (m.res && m.res.skipped) || {};
    if (phase === 3) {
      return sel.destination != null
        ? T("rail.stepDestPicked", "Destination picked. Press Next to compare flights — estimates only until you choose.")
        : T("rail.stepDest", "Pick one destination from the list. Nothing is booked.");
    }
    if (phase === 4) {
      return (sel.flight != null || sk.flights || S.flightsSkipped)
        ? T("rail.stepFlightsPicked", "Flight step done. Press Next to compare hotels.")
        : T("rail.stepFlights", "Pick a flight or skip it if you book on your own.");
    }
    if (phase === 5) {
      return (sel.hotel != null || sk.hotels || S.hotelsSkipped)
        ? T("rail.stepHotelsPicked", "Hotel step done. Press Next to see car rentals or skip.")
        : T("rail.stepHotels", "Pick a stay or skip it and arrange your own.");
    }
    if (phase === 6) {
      return (sel.car != null || sk.car || S.carSkipped)
        ? T("rail.stepCarPicked", "Car step done. Press Next to choose attractions.")
        : T("rail.stepCar", "A car is optional — skip it if you don't need one.");
    }
    if (phase === 7) {
      return (Array.isArray(sel.attractions) && sel.attractions.length > 0) || sk.attractions || S.attractionsSkipped
        ? T("rail.stepAttractionsPicked", "Attractions picked. Press Next to build your day-by-day itinerary.")
        : T("rail.stepAttractions", "Choose the attractions you want in the plan.");
    }
    return "";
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
    else if (daysUntil != null && daysUntil > 15) forecastLine = T("rail.forecastUnavailable", "Available within 15 days of departure.");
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
      <!-- rail-assistant-link: folded into the single Assistant chip so each stage has one Assistant entry -->
    </div>`;
    return tripFactsCard(m) + budgetCard(m) + preview + checksHtml(m);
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
      { phase: 6, label: T("rail.car", "Car"), ok: !!cr, skipped: !cr && isSkipped("car"), value: cr ? `${cr.company || ""} ${cr.model || ""}`.trim() : (isSkipped("car") ? skipped : pick) },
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

  function assistantLogCardHtml() {
    const phase = Number(S.phase || 0);
    const log = Array.isArray(S.agentEventLog) ? S.agentEventLog : [];
    const items = [];
    const seen = new Set();
    const add = (text, time) => {
      const clean = String(text || "").trim();
      if (!clean || seen.has(clean) || items.length >= 6) return;
      seen.add(clean);
      items.push({ text: clean, time: String(time || "") });
    };
    // Durable step summaries survive each new planning call (callBackend resets the raw SSE log).
    for (let i = log.length - 1; i >= 0 && items.length < 6; i--) {
      const e = log[i];
      if (_isNoisyLogEntry(e)) continue;
      add(humanEventText(e), (e && e.time) || "");
    }
    const steps = Array.isArray(S._assistantStepLog) ? S._assistantStepLog : [];
    for (let i = steps.length - 1; i >= 0 && items.length < 6; i--) {
      const e = steps[i];
      add(e && e.text, (e && e.time) || "");
    }
    if (!items.length && !(phase >= 3 && phase <= 7)) return "";
    const rows = items.map((it, i) => `<div class="rail-activity-row${i === 0 ? " is-latest" : ""}" data-testid="rail-activity-row">
      <span class="rail-activity-dot" aria-hidden="true"></span>
      <span class="rail-activity-text">${_e(it.text)}</span>
      ${it.time ? `<span class="rail-activity-time">${_e(it.time)}</span>` : ""}
    </div>`).join("");
    return `<div class="rail-card rail-activity" data-testid="rail-assistant-log">
      <div class="rail-card-title">${_e(T("rail.assistantActivity", "Assistant activity"))}</div>
      ${items.length
        ? `<div class="rail-muted rail-activity-lead">${_e(T("rail.activityForStep", "Latest trip decisions and actions — newest first."))}</div><div class="rail-activity-list">${rows}</div>`
        : `<div class="rail-muted">${_e(T("rail.activityEmpty", "No assistant changes recorded yet — decisions from each step will appear here."))}</div>`}
    </div>`;
  }

  function draftHtml(includeProgress) {
    const phase = Number(S.phase || 0);
    const activity = assistantLogCardHtml();
    if (phase <= 2) return frameHtml() + activity;
    // Desktop already shows step progress in the left menu; only the mobile
    // drawer needs the compact progress grid.
    const progress = includeProgress ? tripProgressCardHtml(budgetModel()) : "";
    if (phase >= 8) return day1Html() + progress + activity;
    return ledgerHtml() + progress + activity;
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
        `<div class="trip-rail-tabs" id="tripRailTabs" aria-label="${_e(T("rail.title", "Trip draft"))}"></div>
        <section class="trip-draft-rail" id="tripDraftRail" aria-labelledby="tripDraftTab"></section>
        <section class="trip-assistant-rail" id="tripAssistantRail" aria-label="${_e(T("rail.assistant", "Assistant"))}" hidden></section>`);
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
    if (typeof window.translateDom === "function") window.translateDom(chip);
    return chip;
  }

  function humanEventText(e) {
    const raw = String((e && e.text) || "").trim();
    if (!raw) return "";
    if (typeof window.humanizeEventText === "function") return window.humanizeEventText(raw);
    return raw;
  }

  function _isNoisyLogEntry(e) {
    const raw = String((e && e.text) || "").trim();
    const type = String((e && e.type) || "").toLowerCase();
    if (!raw) return true;
    if (/^(chat\.delta|chat\.reasoning|connection\.|session\.|thinking|final\.?answer)/.test(type)) return true;
    return /^(Final answer ready|Finished thinking|Thinking about your trip|Response complete|Connecting to the planner|Connected|Session started|Acknowledged|Preparing example|Preparing the sample|Loading the pre-built sample|Asking specialist|Specialist is using a tool|Specialist received tool results|Specialist activity|Running \w+|Updating |Model call|Token usage|Context usage|Sample trip ready|Refining the plan|Plan refined|Assistant is working|Assistant finished this step|Step finished|Assistant received tool results|Assistant is using a tool|Assistant activity:)/i.test(raw);
  }

  function assistantModel() {
    const log = Array.isArray(S.agentEventLog) ? S.agentEventLog : [];
    const useful = log.filter((e) => !_isNoisyLogEntry(e));
    const liveItems = useful.map(humanEventText).map((t) => String(t || "").trim()).filter(Boolean);
    const stepItems = (Array.isArray(S._assistantStepLog) ? S._assistantStepLog : [])
      .map((e) => String((e && e.text) || "").trim()).filter(Boolean);
    const items = [...stepItems, ...liveItems];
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
      const updFallback = `${items.length} update${items.length === 1 ? "" : "s"} recorded`;
      hint = T("rail.assistCount", updFallback).replace("{n}", String(items.length));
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
      : T("rail.assistOpenSavedHint", "Saves the current draft to My Trips first so Assistant can work with it; nothing is applied without your approval.");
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
    const phase = Number(S.phase || 0);
    const mode = railMode();
    inner.classList.toggle("rail-mode-draft", mode === "draft");
    inner.classList.toggle("rail-mode-assistant", mode === "assistant");
    head.innerHTML = mode === "draft"
      ? `<span class="trip-rail-heading" id="tripDraftTab">${_e(T("rail.title", "Trip draft"))}</span>`
      : `<button type="button" class="trip-rail-tab" id="tripDraftTab" data-rail-mode="draft" aria-controls="tripDraftRail">← ${_e(T("rail.backDraft", "Trip draft"))}</button><span class="trip-rail-heading" id="tripAssistantTab">${_e(T("rail.assistant", "Assistant"))}</span>`;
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
      const existingComposer = assistant.querySelector(".pa-card");
      assistant.innerHTML = assistantHtml();
      bindAssistantOpen(assistant, false);
      /* On desktop the rail Assistant owns the planning composer on option steps,
         so there is one persistent Assistant entry across Next/Back. On phones the
         rail is hidden, so the inline composer stays in the center column. */
      if (typeof window !== "undefined" && window.innerWidth > 820) {
        const pending = document.querySelector("#app .pa-card");
        if (pending) assistant.appendChild(pending);
        else if (existingComposer) assistant.appendChild(existingComposer);
      }
    }
    /* Also mount the composer when the rail is in draft mode on desktop so it
       stays hidden inside the Assistant view instead of duplicating the chip. */
    if (typeof window !== "undefined" && window.innerWidth > 820 && mode === "draft") {
      const pending = document.querySelector("#app .pa-card");
      if (pending) assistant.appendChild(pending);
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
      summary = T("rail.day1Title", "Day 1 preview");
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

  window.renderTripRail = renderTripRail;
  window.injectTripRailMobile = injectTripRailMobile;
  window.setRailMode = setRailMode;
})();
