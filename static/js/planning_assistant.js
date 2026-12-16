/* ── TripWise 4.0 M2.1a: Assistant planning composer + per-step pick ──
   Runs the existing planner steps step-by-step in memory. Nothing is saved
   to the server until the user explicitly accepts/saves (or opens Assistant). */
(function () {
  const PHASE_STEP = { 3: "destinations", 4: "flights", 5: "hotels", 6: "carrental", 7: "attractions" };
  const STEP_PHASES = { destinations: 3, flights: 4, hotels: 5, carrental: 6, attractions: 7 };

  function T(key, fallback) {
    try {
      if (typeof i18nT === "function") {
        const v = i18nT(key, fallback);
        if (v && v !== key) return v;
      }
    } catch (_) {}
    return fallback;
  }
  function _esc(v) {
    return typeof esc === "function" ? esc(String(v == null ? "" : v))
      : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function ui() {
    if (typeof S === "undefined" || !S) return null;
    if (!S._planningAssistant) {
      S._planningAssistant = { busy: false, stepBusy: false, steps: [], complete: [], goal: "", error: "", result: null, note: "", current: "", questions: [] };
    }
    return S._planningAssistant;
  }

  let capsLoaded = false;
  let agentEnabled = false;
  async function _loadCaps() {
    try {
      const res = await fetch("/api/agent/capabilities", { headers: { "Content-Type": "application/json" } });
      const data = res.ok ? await res.json() : null;
      agentEnabled = !!(data && data.agentEnabled);
    } catch (_) { agentEnabled = false; }
    capsLoaded = true;
    if (agentEnabled && typeof render === "function") render();
  }
  _loadCaps();

  function _preferCheap() {
    const u = ui();
    const g = String((u && u.goal) || "").toLowerCase();
    if (/cheap|budget|save|afford|дешев|бюджет|эконом|חסכ|זול|省钱|便宜|预算/.test(g)) return true;
    return !!(S && S.prefs && S.prefs.priority === "Save money");
  }

  function _listFor(step) {
    if (step === "destinations") return S.destinations || [];
    if (step === "flights") return S.flights || [];
    if (step === "hotels") return S.hotels || [];
    if (step === "carrental") return S.carRentals || [];
    if (step === "attractions") return S.attractions || [];
    return [];
  }

  function _labelFor(step, item) {
    if (!item || typeof item !== "object") return "";
    if (step === "destinations") return item.name || "";
    if (step === "flights") return [item.airline, item.route].filter(Boolean).join(" · ");
    if (step === "hotels") return [item.name, item.pricePerNight != null ? `${typeof fmtMoney === "function" ? fmtMoney(item.pricePerNight) : "$" + item.pricePerNight}/night` : ""].filter(Boolean).join(" · ");
    if (step === "carrental") return [item.company, item.model].filter(Boolean).join(" ");
    if (step === "attractions") return item.name || "";
    return "";
  }

  function _bestIndex(step, list) {
    if (!Array.isArray(list) || !list.length) return -1;
    const cheap = _preferCheap();
    if (step === "destinations") {
      let best = 0, bestScore = -1e9;
      list.forEach((d, i) => {
        const name = String(d.name || "").toLowerCase();
        // In deterministic sample mode downstream sample data is built for Barcelona.
        const sampleBonus = (S.serverMode === "sample" && name.includes("barcelona")) ? 1000 : 0;
        const score = sampleBonus + Number(d.matchScore || 0) * 1.5 + Number(d.budgetScore || 0) * (cheap ? 0.5 : 0.25)
          + Number(d.weatherScore || 0) * 0.15 - Number(d.estFlightCost || 0) * (cheap ? 0.005 : 0);
        if (score > bestScore) { bestScore = score; best = i; }
      });
      return best;
    }
    if (step === "flights") {
      let best = 0, bestScore = -1e9;
      list.forEach((f, i) => {
        const price = Number(f.price || 0), stops = Number(f.stops || 0);
        const score = -price * (cheap ? 1 : 0.35) - stops * (cheap ? 0 : 80) + (stops === 0 ? 20 : 0);
        if (score > bestScore) { bestScore = score; best = i; }
      });
      return best;
    }
    if (step === "hotels") {
      let best = 0, bestScore = -1e9;
      const budgetTotal = parseFloat(String((S.budget && S.budget.total) || "").replace(/[^0-9.\-]/g, "")) || 0;
      let nights = 1;
      try { if (typeof tripNights === "function") nights = Math.max(1, tripNights(S.budget.dateFrom, S.budget.dateTo)); } catch (_) {}
      list.forEach((h, i) => {
        const price = Number(h.pricePerNight || 0), rating = Number(h.rating || 0), match = Number(h.matchScore || 0);
        let score = match * 0.7 + rating * 12 - price * (cheap ? 0.25 : 0.05);
        if (budgetTotal > 0 && price * nights > budgetTotal * 0.55) score -= 15;
        if (score > bestScore) { bestScore = score; best = i; }
      });
      return best;
    }
    if (step === "carrental") {
      let best = 0, bestPrice = Infinity;
      list.forEach((c, i) => { const p = Number(c.pricePerDay || c.price || 0); if (p < bestPrice) { bestPrice = p; best = i; } });
      return best;
    }
    if (step === "attractions") {
      const ranked = list.map((a, i) => ({
        i,
        score: Number(a.rating || 0) * 10 - (cheap ? Number(a.estimatedCost || 0) * 0.6 : 0),
      })).sort((a, b) => b.score - a.score);
      return ranked.slice(0, Math.min(3, ranked.length)).map((x) => x.i);
    }
    return -1;
  }

  function _isLocked(step) {
    if (step === "flights") return typeof isTripLocked === "function" && isTripLocked("flight");
    if (step === "hotels") return typeof isTripLocked === "function" && isTripLocked("hotel");
    if (step === "carrental") return typeof isTripLocked === "function" && isTripLocked("car");
    return false;
  }

  function _applyPick(step, picked) {
    if (step === "destinations") {
      if (typeof selectDestination === "function") selectDestination(picked);
    } else if (step === "flights") {
      if (typeof selectFlight === "function") selectFlight(picked);
    } else if (step === "hotels") {
      if (typeof selectHotel === "function") selectHotel(picked);
    } else if (step === "carrental") {
      if (typeof selectCar === "function") selectCar(picked);
    } else if (step === "attractions") {
      if (window.TripStore && typeof TripStore.setSelection === "function") TripStore.setSelection("attractions", picked);
      else S.selectedAttractions = picked.slice();
      S.selectedAttractions = picked.slice();
      if (typeof render === "function") render();
    }
  }

  function _resultKey(step) { return step === "carrental" ? "carRentals" : step; }

  async function _fetchStep(step) {
    if (typeof callBackend !== "function") throw new Error(T("pa.offline", "Planning service is not available."));
    const data = await callBackend(step);
    if (typeof _setResultData === "function") _setResultData(_resultKey(step), data);
    else S[_resultKey(step)] = data;
    return data;
  }

  function _clearDraftResults() {
    const u = ui();
    if (!window.TripStore || typeof TripStore.setResults !== "function") {
      S.destinations = []; S.flights = []; S.hotels = []; S.carRentals = []; S.attractions = []; S.itinerary = null;
      S.selectedDest = null; S.selectedFlight = null; S.selectedHotel = null; S.selectedCar = null; S.selectedAttractions = [];
      S.flightsSkipped = false; S.hotelsSkipped = false; S.carSkipped = false; S.attractionsSkipped = false;
      if (u) u.result = null;
      return;
    }
    TripStore.setResults({
      destinations: [], flights: [], hotels: [], carRentals: [], attractions: [], itinerary: null,
      skipped: { flights: false, hotels: false, car: false, attractions: false },
    });
    TripStore.setSelection("destination", null);
    TripStore.setSelection("flight", null);
    TripStore.setSelection("hotel", null);
    TripStore.setSelection("car", null);
    TripStore.setSelection("attractions", []);
    S.flightsSkipped = false; S.hotelsSkipped = false; S.carSkipped = false; S.attractionsSkipped = false;
    if (u) u.result = null;
  }

  function _buildSummary() {
    const dest = S.destinations && S.selectedDest != null ? S.destinations[S.selectedDest] : null;
    const flight = S.flights && S.selectedFlight != null ? S.flights[S.selectedFlight] : null;
    const hotel = S.hotels && S.selectedHotel != null ? S.hotels[S.selectedHotel] : null;
    const car = S.carRentals && S.selectedCar != null ? S.carRentals[S.selectedCar] : null;
    const attrs = (S.selectedAttractions || []).map((i) => (S.attractions || [])[i]).filter(Boolean);
    const itin = S.itinerary || null;
    const days = (itin && Array.isArray(itin.days)) ? itin.days.length : 0;
    const total = itin && itin.totalEstimatedCost != null ? itin.totalEstimatedCost : null;
    return {
      destination: dest ? dest.name || "" : "",
      flight: flight ? _labelFor("flights", flight) : "",
      hotel: hotel ? _labelFor("hotels", hotel) : "",
      car: car ? _labelFor("carrental", car) : "",
      attractionNames: attrs.map((a) => a.name).filter(Boolean),
      itineraryTitle: itin ? (itin.title || "") : "",
      days,
      total,
      budget: (S.budget && S.budget.total) || "",
    };
  }

  function _buildQuestions() {
    const u = ui();
    const goal = String((u && u.goal) || "").trim();
    const low = goal.toLowerCase();
    const qs = [];
    if (!String((S.profile && S.profile.origin) || "").trim()) {
      qs.push({ id: "origin", type: "text", label: T("pa.q.origin", "Where are you travelling from?"),
        placeholder: T("pa.q.originPh", "City or airport code"), value: "" });
    }
    if (!/cheap|budget|save|afford|best|experience|comfort|дешев|бюджет|эконом|лучш|комфорт|опыт|חסכ|זול|חוויה|נוחות|省钱|便宜|预算|体验|舒适/.test(low)) {
      const cur = (S.prefs && S.prefs.priority) || "Best experience";
      qs.push({ id: "priority", type: "select", label: T("pa.q.priority", "What matters most?"),
        value: cur, options: [
          ["Save money", T("pa.q.opt.save", "Save money")],
          ["Best experience", T("pa.q.opt.best", "Best experience")],
          ["Mid-range comfort", T("pa.q.opt.comfort", "Balanced comfort")],
        ] });
    }
    if (!/relaxed|balanced|packed|calm|slow|easy|спокой|сбаланс|насыщ|легк|רגוע|מאוזן|מלא|נוח|轻松|均衡|紧凑|悠闲/.test(low)) {
      qs.push({ id: "pace", type: "select", label: T("pa.q.pace", "How full should the days be?"), value: "balanced",
        options: [
          ["relaxed", T("pa.q.pace.relaxed", "Relaxed — fewer stops")],
          ["balanced", T("pa.q.pace.balanced", "Balanced — plans and free time")],
          ["packed", T("pa.q.pace.packed", "Packed — see as much as possible")],
        ] });
    }
    return qs.slice(0, 3);
  }

  function _applyAnswers(skip) {
    const u = ui();
    if (!u || !u.questions || !u.questions.length) return;
    if (!skip) {
      for (const q of u.questions) {
        const el = document.getElementById("paQ_" + q.id);
        const val = el ? String(el.value || "").trim() : "";
        if (!val) continue;
        if (q.id === "origin") {
          if (window.TripStore && typeof TripStore.updateInput === "function") TripStore.updateInput("origin", val);
          else if (S.profile) S.profile.origin = val;
        } else if (q.id === "priority") {
          if (window.TripStore && typeof TripStore.updateInput === "function") TripStore.updateInput("preferences.priority", val);
          else if (S.prefs) S.prefs.priority = val;
        } else if (q.id === "pace") {
          const low = String(u.goal || "").toLowerCase();
          if (!low.includes(val)) u.goal = `${String(u.goal || "").trim()}${u.goal ? ", " : ""}${val} pace`.trim();
        }
      }
    }
    u.questions = [];
    _startFullPlan();
  }

  function runFullPlan() {
    const u = ui();
    if (!u || u.busy || u.stepBusy) return;
    const input = document.getElementById("paGoalInput");
    if (input) u.goal = String(input.value || "").trim();
    if (!u.goal) {
      u.error = ""; u.note = T("pa.needWords", "Describe your trip first ? even a few words help.");
      render();
      const el = document.getElementById("paGoalInput");
      if (el) el.focus({ preventScroll: true });
      return;
    }
    u.error = ""; u.note = "";
    const qs = _buildQuestions();
    if (qs.length) { u.questions = qs; render(); return; }
    u.questions = [];
    _startFullPlan();
  }

  async function _startFullPlan() {
    const u = ui();
    if (!u || u.busy || u.stepBusy) return;
    if (S.loading) return;
    u.busy = true; u.stopRequested = false; u.error = ""; u.note = ""; u.result = null; u.current = ""; u.complete = [];
    u.steps = [
      { id: "destinations", label: T("pa.step.destinations", "Destinations") },
      { id: "flights", label: T("pa.step.flights", "Flights") },
      { id: "hotels", label: T("pa.step.hotels", "Hotels") },
      { id: "carrental", label: T("pa.step.carrental", "Car") },
      { id: "attractions", label: T("pa.step.attractions", "Attractions") },
      { id: "itinerary", label: T("pa.step.itinerary", "Itinerary") },
    ];
    // Keep the current trip safe until every planning step succeeds.
    const draftBackup = JSON.parse(JSON.stringify({
      destinations: S.destinations, selectedDest: S.selectedDest, destImages: S.destImages,
      flights: S.flights, selectedFlight: S.selectedFlight, flightsSkipped: S.flightsSkipped,
      hotels: S.hotels, selectedHotel: S.selectedHotel, hotelsSkipped: S.hotelsSkipped,
      carRentals: S.carRentals, selectedCar: S.selectedCar, carSkipped: S.carSkipped,
      attractions: S.attractions, selectedAttractions: S.selectedAttractions, attractionsSkipped: S.attractionsSkipped,
      itinerary: S.itinerary, lastFailedTask: S.lastFailedTask,
    }));
    _clearDraftResults();
    render();
    try {
      for (const st of u.steps) {
        if (u.stopRequested) { const e=new Error("__stopped__"); e.code="stopped"; throw e; }
        const step = st.id;
        u.current = step;
        render();
        if (step === "carrental" && S.profile && S.profile.skipCarRental) {
          S.carRentals = []; S.selectedCar = null; S.carSkipped = true;
          if (typeof _syncCanonicalFromLegacy === "function") _syncCanonicalFromLegacy();
          u.complete.push(step);
          continue;
        }
        if (step !== "destinations" && S.selectedDest == null && step !== "itinerary") {
          throw new Error(T("pa.chooseDestFirst", "Choose a destination first."));
        }
        if (step === "itinerary") {
          await _fetchStep("itinerary");
        } else {
          if (step === "destinations" || !_listFor(step).length || step === "attractions") {
            // Always refresh downstream steps from the current selection while planning end-to-end.
            if (step !== "destinations" && _listFor(step).length && S.itinerary) { /* keep existing */ }
            else await _fetchStep(step);
          }
          const list = _listFor(step);
          if (!list.length) {
            if (step === "carrental") {
              S.carSkipped = true;
              if (typeof _syncCanonicalFromLegacy === "function") _syncCanonicalFromLegacy();
              u.complete.push(step);
              continue;
            }
            throw new Error(T("pa.noOptions", "No options came back for {step}.").replace("{step}", st.label));
          }
          const picked = _bestIndex(step, list);
          if (step === "destinations") {
            if (typeof selectDestination === "function") selectDestination(picked);
          } else if (step === "attractions") {
            _applyPick(step, picked);
          } else {
            _applyPick(step, picked);
          }
        }
        if (typeof window.recordTaskActivity === "function") {
          const key = step === "carrental" ? "carRentals" : step;
          window.recordTaskActivity(step, S[key]);
        }
        u.complete.push(step);
      }
      u.result = _buildSummary();
      u.busy = false; u.current = "";
      render();
    } catch (e) {
      const wasStopped = !!(u.stopRequested || (e && e.code === "stopped"));
      if (u.stopRequested && typeof window !== "undefined") window._planStopRequested = false;
      Object.assign(S, draftBackup);
      if (window.TripStore) {
        if (typeof TripStore.syncSelectionsFromLegacy === "function") TripStore.syncSelectionsFromLegacy();
        if (typeof TripStore.syncResultsFromLegacy === "function") TripStore.syncResultsFromLegacy();
      }
      u.busy = false; u.stopRequested = false; u.current = ""; u.complete = []; u.result = null;
      if (wasStopped) {
        u.error = "";
        u.note = T("pa.stopped", "Stopped. Nothing was saved — your draft is unchanged.");
      } else {
        u.error = T("pa.error", "Assistant could not finish this plan. Nothing was saved — press Try again.")
          + (e && e.message ? " (" + e.message + ")" : "");
      }
      render();
    }
  }

  function stopFullPlan() {
    const u = ui();
    if (!u || !u.busy) return;
    u.stopRequested = true;
    if (typeof window !== "undefined") {
      window._planStopRequested = true;
      try { if (window._travelAbortController) window._travelAbortController.abort(); } catch (_) {}
    }
    render();
  }

  async function pickCurrentStep() {
    const u = ui();
    if (!u || u.busy || u.stepBusy) return;
    const step = PHASE_STEP[S.phase];
    if (!step) return;
    u.stepBusy = true; u.error = ""; u.note = "";
    render();
    try {
      if (_isLocked(step)) {
        u.note = T("pa.locked", "This section is locked — unlock it to let the Assistant change it.");
        u.stepBusy = false; render(); return;
      }
      if (step !== "destinations" && S.selectedDest == null) {
        throw new Error(T("pa.chooseDestFirst", "Choose a destination first."));
      }
      let list = _listFor(step);
      if (!list.length) {
        await _fetchStep(step);
        list = _listFor(step);
      }
      if (!list.length) throw new Error(T("pa.noOptions", "No options came back for {step}.").replace("{step}", step));
      const picked = _bestIndex(step, list);
      let label = "";
      if (step === "attractions") {
        label = picked.map((i) => _labelFor(step, list[i])).filter(Boolean).join(", ");
      } else {
        label = _labelFor(step, list[picked]);
      }
      u.stepBusy = false;
      _applyPick(step, picked);
      u.note = T("pa.picked", "Assistant picked: {label}").replace("{label}", label);
      if (typeof window.recordAssistantActivity === "function") {
        window.recordAssistantActivity("Assistant picked: " + label, step === "destinations" ? "globe" : step === "flights" ? "plane" : step === "hotels" ? "bed" : step === "carrental" ? "car" : "ticket");
      }
      render();
    } catch (e) {
      u.stepBusy = false;
      u.error = T("pa.stepError", "Assistant could not pick here. Nothing was changed.") + (e && e.message ? " (" + e.message + ")" : "");
      render();
    }
  }

  function acceptPlan() {
    if (typeof setPhase === "function") setPhase(9);
  }
  function reviewSteps() {
    if (typeof setPhase === "function") setPhase(3);
  }

  function _renderStepList(u) {
    if (!u.busy) return "";
    const active = (u.steps || []).find((s) => s.id === u.current);
    const doneCount = (u.complete || []).length;
    const total = Math.max(1, (u.steps || []).length);
    const activeIndex = (u.steps || []).findIndex((s) => active && s.id === active.id);
    const stepNum = Math.min(total, Math.max(doneCount, activeIndex >= 0 ? activeIndex + 1 : doneCount));
    const pct = Math.round((stepNum / total) * 100);
    const title = u.busy
      ? (active ? T("pa.buildingStep", "Building your trip — {step}…").replace("{step}", active.label) : T("pa.building", "Building your trip…"))
      : T("pa.draftReady", "Draft ready");
    return `<div class="pa-steps is-live" role="status" aria-live="polite">
      <div class="pa-steps-head">
        <span class="pa-steps-title">${u.busy ? '<span class="pa-spin" aria-hidden="true"></span>' : ""}${_esc(title)}</span>
        <span class="pa-steps-head-right">
          <span class="pa-steps-count">${stepNum} / ${total}</span>
          <button type="button" class="pa-stop-btn" id="paStopBtn"${u.stopRequested ? " disabled" : ""}>${_esc(u.stopRequested ? T("pa.stopping", "Stopping…") : T("pa.stop", "Stop"))}</button>
        </span>
      </div>
      <div class="pa-live-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${stepNum}" aria-label="${_esc(T("pa.building", "Building your trip…"))}"><i style="width:${Math.max(8, pct)}%"></i></div>
      <div class="pa-steps-list">
        ${(u.steps || []).map((s) => {
          const done = (u.complete || []).includes(s.id);
          const isActive = !done && active && active.id === s.id;
          return `<span class="pa-step${done ? " is-done" : ""}${isActive ? " is-active" : ""}"><span class="pa-step-mark" aria-hidden="true">${done ? "✓" : (isActive ? "●" : "○")}</span>${_esc(s.label)}</span>`;
        }).join("")}
      </div>
    </div>`;
  }

  function _renderResult(u) {
    const r = u.result;
    if (!r || !r.destination) return "";
    const attrs = r.attractionNames && r.attractionNames.length ? r.attractionNames.join(", ") : "—";
    const total = r.total != null ? (typeof fmtMoney === "function" ? fmtMoney(r.total) : `$${Number(r.total).toLocaleString()}`) : "";
    return `<div class="pa-result" data-testid="pa-result">
      <div class="pa-result-title">${_esc(T("pa.resultTitle", "Draft plan ready for review"))}</div>
      <div class="pa-result-grid">
        <div><span class="muted">${_esc(T("pa.step.destinations", "Destinations"))}</span><strong>${_esc(r.destination)}</strong></div>
        ${r.flight ? `<div><span class="muted">${_esc(T("pa.step.flights", "Flights"))}</span><strong>${_esc(r.flight)}</strong></div>` : ""}
        ${r.hotel ? `<div><span class="muted">${_esc(T("pa.step.hotels", "Hotels"))}</span><strong>${_esc(r.hotel)}</strong></div>` : ""}
        <div><span class="muted">${_esc(T("pa.step.attractions", "Attractions"))}</span><strong>${_esc(attrs)}</strong></div>
        <div><span class="muted">${_esc(T("pa.step.itinerary", "Itinerary"))}</span><strong>${_esc(r.itineraryTitle || "—")}${r.days ? ` · ${r.days} d` : ""}${total ? ` · ≈ ${total}` : ""}</strong></div>
      </div>
      <div class="pa-result-note">${_esc(T("pa.resultNote", "Nothing has been saved to My Trips yet. Accept the plan to review every step, or use Save Trip when you are ready."))}</div>
      <div class="pa-actions">
        <button type="button" class="btn small secondary pa-teal-btn" id="paAcceptBtn">${_esc(T("pa.accept", "Accept plan → Your trip"))}</button>
        <button type="button" class="btn small secondary" id="paReviewBtn">${_esc(T("pa.review", "Review steps"))}</button>
      </div>
    </div>`;
  }

  function _renderQuestions(u) {
    if (!u.questions || !u.questions.length) return "";
    return `<div class="pa-questions" data-testid="pa-questions">
      <div class="pa-q-title">${_esc(T("pa.questionsTitle", "A few quick questions (up to 3)"))}</div>
      ${u.questions.map((q) => {
        if (q.type === "select") {
          const cur = q.value || ((q.options[0] && q.options[0][0]) || "");
          return `<div class="pa-q"><span>${_esc(q.label)}</span><div class="pa-q-options" role="radiogroup" aria-label="${_esc(q.label)}" data-pa-q="${_esc(q.id)}" style="grid-template-columns:repeat(${Math.max(1, q.options.length)},minmax(0,1fr))">${q.options.map(([v, label]) => `<button type="button" class="pa-q-opt${v === cur ? " is-active" : ""}" role="radio" aria-checked="${v === cur}" data-value="${_esc(v)}">${_esc(label)}</button>`).join("")}</div><input type="hidden" id="paQ_${esc(q.id)}" value="${_esc(cur)}"></div>`;
        }
        return `<label class="pa-q"><span>${_esc(q.label)}</span><input id="paQ_${esc(q.id)}" class="input" type="text" maxlength="80" placeholder="${_esc(q.placeholder || "")}" value="${_esc(q.value || "")}"></label>`;
      }).join("")}
      <div class="pa-actions">
        <button type="button" class="pa-q-skip" id="paSkipQuestionsBtn">${_esc(T("pa.skipQuestions", "Skip — Assistant decides"))}</button>
        <button type="button" class="pa-q-continue" id="paContinueBtn"><span>${_esc(T("pa.continue", "Continue with my choices"))}</span><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button>
      </div>
    </div>`;
  }

  function renderHtml() {
    const u = ui();
    if (!u) return "";
    // The planner is only the preliminary Assistant path before step 0.
    // Users who chose "Plan it myself" never see Assistant in the wizard.
    if (Number(S.phase) !== 0 || S.planEntry !== "assistant") return "";
    const phase = 0;
    const step = PHASE_STEP[S.phase] || "";
    const busy = u.busy || u.stepBusy;
    const goal = u.goal || "";
    const asking = !!(u.questions && u.questions.length);
    let note = "";
    if (u.note) note = `<div class="pa-note" role="status">${_esc(u.note)}</div>`;
    if (u.error) note += `<div class="pa-error" role="alert">${_esc(u.error)}</div>`;
    let stepRow = "";
    if (step) {
      const label = busy ? T("pa.chooseBusy", "Assistant is choosing…") : T("pa.pick", "Ask Assistant to pick");
      stepRow = `<div class="pa-step-row">
        <button type="button" class="btn small secondary" id="paPickBtn"${busy ? " disabled" : ""}>${_esc(label)}</button>
        <span class="pa-hint">${_esc(T("pa.perStepHint", "Picks from the options in this step using your goal and budget; you can change it anytime."))}</span>
      </div>`;
    }
    const ideas = [
      { icon: "sun", title: T("pa.suggest1Title", "Leisurely food days"), meta: T("pa.suggest1Meta", "5 days · under $2,000"), prompt: T("pa.suggest1", "5 relaxed days, local food, under $2000") },
      { icon: "compass", title: T("pa.suggest2Title", "City weekend"), meta: T("pa.suggest2Meta", "2 days · museums & cafés"), prompt: T("pa.suggest2", "Weekend city break with museums and cafes") },
      { icon: "heart", title: T("pa.suggest3Title", "Beach for two"), meta: T("pa.suggest3Meta", "Slow pace · calm sea"), prompt: T("pa.suggest3", "Calm beach holiday for two, slow pace") },
    ];
    const showIdeas = !asking && !busy && !step && !u.result && !u.note && !u.error;
    const ideasHtml = showIdeas ? `<div class="pa-ideas" role="group" aria-label="${_esc(T("pa.ideaLabel", "Start from an idea"))}">
      <div class="pa-idea-grid">${ideas.map((it) => `
        <button type="button" class="pa-idea${String(goal).trim() === it.prompt ? " is-picked" : ""}" data-pa-suggest="${_esc(it.prompt)}">
          <span class="pa-idea-text"><strong>${_esc(it.title)}</strong></span>
        </button>`).join("")}</div>
    </div>` : "";
    return `<section class="pa-hero${asking ? " is-asking" : ""}${busy ? " is-busy" : ""}${u.result ? " is-result" : ""}" data-testid="planning-assistant" aria-label="${_esc(T("pa.title", "Assistant planner"))}">
      <div class="pa-hero-composer">
        <textarea id="paGoalInput" class="textarea" rows="1" maxlength="500"${(asking || busy || u.result) ? " readonly" : ""} placeholder="${_esc(T("pa.goalPh", "e.g. 5 slow days in Lisbon, local food, under $2,000"))}" aria-label="${_esc(T("pa.goalLabel", "Describe your trip"))}">${_esc(goal)}</textarea>
        <button type="button" class="pa-hero-btn" id="paPlanBtn"${(busy || asking || !String(goal || "").trim()) ? " disabled" : ""}><span>${_esc(busy ? T("pa.planning", "Planning…") : T("pa.planBtn", "Build my trip"))}</span><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button>
      </div>
      ${ideasHtml}
      <div class="sr-only" id="paIdeaStatus" role="status" aria-live="polite"></div>
      ${asking ? _renderQuestions(u) : ""}
      ${!asking ? _renderStepList(u) + stepRow + note + _renderResult(u) : ""}
    </section>`;
  }

  function injectPlanningAssistant(app) {
    if (typeof S === "undefined" || !S || S.planEntry !== "assistant" || Number(S.phase) !== 0) return;
    if (!capsLoaded || !agentEnabled) return;
    if (!app) return;
    const html = renderHtml();
    if (!html) return;
    const host = app.querySelector("#entryAssistantHost");
    if (host) host.innerHTML = html;
    else app.insertAdjacentHTML("afterbegin", html);
    const root = app.querySelector("#entryAssistantHost .pa-hero") || app.querySelector(".pa-hero, .pa-card");
    if (!root) return;
    const goal = root.querySelector("#paGoalInput");
    if (goal) {
      goal.addEventListener("input", () => {
        const u = ui(); if (u) u.goal = goal.value;
        root.querySelectorAll(".pa-idea").forEach((x) => x.classList.remove("is-picked"));
        const btn0 = root.querySelector("#paPlanBtn");
        if (btn0 && !(u && (u.busy || (u.questions && u.questions.length)))) btn0.disabled = !String(goal.value || "").trim();
      });
      const autoGrow = () => {
        try { goal.style.height = "auto"; goal.style.height = Math.min(140, Math.max(52, goal.scrollHeight)) + "px"; } catch (_) {}
      };
      goal.addEventListener("input", autoGrow);
      autoGrow();
      goal.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); runFullPlan(); }
      });
    }
    root.querySelectorAll(".pa-idea").forEach((tile) => {
      tile.addEventListener("click", () => {
        const val = tile.getAttribute("data-pa-suggest") || "";
        if (goal) { goal.value = val; const u0 = ui(); if (u0) u0.goal = val; goal.dispatchEvent(new Event("input", { bubbles: true })); }
        root.querySelectorAll(".pa-idea").forEach((x) => x.classList.toggle("is-picked", x === tile));
        const status = root.querySelector("#paIdeaStatus");
        if (status) status.textContent = T("pa.ideaAdded", "Idea added to your brief. Press Draft my trip.");
        const btn = root.querySelector("#paPlanBtn");
        if (btn) btn.focus({ preventScroll: true });
      });
    });
    const planBtn = root.querySelector("#paPlanBtn");
    if (planBtn) planBtn.addEventListener("click", runFullPlan);
    const stopBtn = root.querySelector("#paStopBtn");
    if (stopBtn) stopBtn.addEventListener("click", stopFullPlan);
    const continueBtn = root.querySelector("#paContinueBtn");
    if (continueBtn) continueBtn.addEventListener("click", () => _applyAnswers(false));
    const skipBtn = root.querySelector("#paSkipQuestionsBtn");
    if (skipBtn) skipBtn.addEventListener("click", () => _applyAnswers(true));
    root.querySelectorAll(".pa-q-options").forEach((group) => {
      group.querySelectorAll(".pa-q-opt").forEach((btn) => {
        btn.addEventListener("click", () => {
          group.querySelectorAll(".pa-q-opt").forEach((b) => {
            const on = b === btn;
            b.classList.toggle("is-active", on);
            b.setAttribute("aria-checked", on ? "true" : "false");
          });
          const hidden = document.getElementById("paQ_" + group.getAttribute("data-pa-q"));
          if (hidden) hidden.value = btn.getAttribute("data-value") || "";
        });
      });
    });
    const pickBtn = root.querySelector("#paPickBtn");
    if (pickBtn) pickBtn.addEventListener("click", pickCurrentStep);
    const acceptBtn = root.querySelector("#paAcceptBtn");
    if (acceptBtn) acceptBtn.addEventListener("click", acceptPlan);
    const reviewBtn = root.querySelector("#paReviewBtn");
    if (reviewBtn) reviewBtn.addEventListener("click", reviewSteps);
    const disclosure = root.querySelector("#paDisclosure");
    if (disclosure) disclosure.addEventListener("toggle", () => { S._paOpen = !!disclosure.open; });
    const expanded = !!(ui() && (ui().busy || ui().stepBusy || (ui().questions && ui().questions.length) || ui().result || ui().error || ui().note));
    app.classList.toggle("entry-expanded", expanded);
  }

  window.injectPlanningAssistant = injectPlanningAssistant;
  window.paRunFullPlan = runFullPlan;
  window.paPickCurrentStep = pickCurrentStep;
  window.paStopFullPlan = stopFullPlan;
})();
