/* P6-6 Multi-city / open-jaw / one-way planner with labelled seasonality, crowds and carbon estimates. */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k,d){ return typeof i18nT === "function" ? i18nT(k,d) : d; }
  function _ui() {
    if (!S._mcUI) S._mcUI = null;
    return S._mcUI;
  }
  function _isoAddDays(iso, days) {
    const d = new Date(String(iso || new Date().toISOString().slice(0, 10)) + "T12:00:00");
    if (isNaN(d)) return iso;
    d.setDate(d.getDate() + days);
    return d.toISOString().slice(0, 10);
  }
  function _defaultState() {
    const inp = (window.TripStore ? TripStore.getInput() : null) || {};
    const budget = inp.budget || S.budget || {};
    const origin = (inp.origin || (S.profile && S.profile.origin) || "Paris").trim() || "Paris";
    const from = budget.dateFrom || new Date().toISOString().slice(0, 10);
    let to = budget.dateTo || _isoAddDays(from, 4);
    if (String(to) <= String(from)) to = _isoAddDays(from, 4);
    const dayMs = 86400000;
    const nights = Math.max(2, Math.round((new Date(to + "T12:00:00") - new Date(from + "T12:00:00")) / dayMs) || 4);
    const mid = _isoAddDays(from, Math.max(1, Math.floor(nights / 2)));
    const sel = window.TripStore ? TripStore.getSelections() : { destination: S.selectedDest };
    const res = window.TripStore ? TripStore.getResults() : { destinations: S.destinations };
    const dest = res.destinations && sel.destination != null ? res.destinations[sel.destination] : null;
    const city = (dest && dest.name) || "Barcelona";
    const second = city.toLowerCase().includes("barcelona") ? "Girona" : "";
    return {
      origin, tripType: "round_trip", returnCity: origin,
      segments: [
        { city, dateFrom: from, dateTo: mid },
        { city: second, dateFrom: mid, dateTo: to },
      ],
      plan: null, issues: [], error: "", result: "", busy: false, loading: false,
    };
  }
  function _collect() {
    const u = _ui(); if (!u) return;
    const origin = document.getElementById("mcOrigin");
    const tt = document.getElementById("mcTripType");
    const rc = document.getElementById("mcReturnCity");
    if (origin) u.origin = origin.value;
    if (tt) u.tripType = tt.value;
    if (rc) u.returnCity = rc.value;
    const rows = document.querySelectorAll("[data-mc-seg]");
    if (rows.length) {
      u.segments = Array.from(rows).map(row => ({
        city: (row.querySelector("[data-mc-city]") || {}).value || "",
        dateFrom: (row.querySelector("[data-mc-from]") || {}).value || "",
        dateTo: (row.querySelector("[data-mc-to]") || {}).value || "",
      }));
    }
  }
  function _payload() {
    const u = _ui();
    const inp = (window.TripStore ? TripStore.getInput() : null) || {};
    const tr = inp.travelers || {};
    return {
      origin: u.origin, tripType: u.tripType, returnCity: u.returnCity,
      travelers: { adults: Number(tr.adults || (S.profile && S.profile.adults) || 1), children: Number(tr.children || 0) },
      segments: u.segments,
    };
  }
  function _render() {
    const el = document.getElementById("multicityInlineContent") || document.getElementById("multicityContent");
    if (!el) return;
    const u = _ui(); if (!u) return;
    const _inp=(window.TripStore?TripStore.getInput():null)||{};
    const _sel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
    const _res=window.TripStore?TripStore.getResults():{destinations:S.destinations};
    const _curDest=(_res.destinations&&_res.destinations[_sel.destination])||(S.destinations&&S.destinations[S.selectedDest]);
    const tripName=_curDest&&_curDest.name?`${_curDest.name}${_curDest.country?", "+_curDest.country:""}`:_t("mc.thisTrip","this trip");
    const segCount = (u.segments || []).length;
    const segRows = (u.segments || []).map((s, i) => `<div class="mc-stay" data-mc-seg="${i}">
      <div class="mc-stay-head">
        <span class="mc-stay-num" aria-hidden="true">${i + 1}</span>
        <span class="mc-stay-title">${_esc(_t("mc.stay","Stay"))} ${i + 1}</span>
        ${(segCount > 2) ? `<button type="button" class="mc-remove" onclick="mcRemoveSegment(${i})" aria-label="${_esc(_t("mc.removeStay","Remove stay"))} ${i + 1}" title="${_esc(_t("mc.remove","Remove"))}">${typeof icon === "function" ? icon("trash") : "&times;"}</button>` : ""}
      </div>
      <div class="mc-stay-fields">
        <label class="mc-field mc-field-city"><span>${_esc(_t("mc.city","City"))}</span><input data-mc-city type="text" value="${_esc(s.city || "")}" placeholder="e.g. Barcelona" autocomplete="off"></label>
        <label class="mc-field"><span>${_esc(_t("mc.from","From"))}</span><input data-mc-from type="date" value="${_esc(s.dateFrom || "")}"></label>
        <label class="mc-field"><span>${_esc(_t("mc.to","To"))}</span><input data-mc-to type="date" value="${_esc(s.dateTo || "")}"></label>
      </div>
    </div>`).join("");
    let resultHtml = "";
    const p = u.plan;
    if (u.issues && u.issues.length) {
      resultHtml = `<div class="review-warning mc-alert" data-testid="mc-issues"><strong>${_esc(_t("mc.notFeasible","Not feasible yet"))}:</strong><ul style="margin:4px 0 0 16px;padding:0">${u.issues.map(x => `<li>${_esc(x.message || x.code)}</li>`).join("")}</ul></div>`;
    }
    if (p) {
      const legs = (p.transportLegs || []).map(l => `<div class="mc-leg" data-testid="mc-leg">
        <span class="mc-leg-route"><strong>${_esc(l.from)} → ${_esc(l.to)}</strong></span>
        <span class="muted">${_esc(l.mode)}${l.distanceKm != null ? ` · ${_esc(typeof formatDistanceKm === "function" ? formatDistanceKm(l.distanceKm) : (l.distanceKm + " km"))}` : ""}${l.minutes != null ? ` · ~${_esc(l.minutes)} min` : ""}${l.co2Kg != null ? ` · ~${_esc(l.co2Kg)} kg CO₂` : ""}</span>
        <span class="today-alert-badge">${_esc(l.label || "Estimate")}</span>
      </div>`).join("");
      const e = p.estimates || {};
      const sea = e.seasonality || {}, cr = e.crowds || {}, car = e.carbon || {};
      resultHtml += `<div class="mc-result" data-testid="mc-result">
        <div class="mc-head"><strong>${_esc(p.summary || "")}</strong> <span class="chip">${_esc(p.tripTypeLabel || p.tripType)}</span> <span class="chip">${p.feasible ? _esc(_t("mc.feasible","Feasible plan")) : _esc(_t("mc.notFeasible","Not feasible"))}</span></div>
        <div class="muted" style="font-size:12px;margin:4px 0">Cities: ${_esc((p.cities || []).join(" → "))} · ${_esc(plural(p.totalNights || 0,"night"))} · ${_esc(plural(p.totalDays || 0,"day"))} · ${_esc(plural((p.travelers && p.travelers.total) || 0,"traveler"))}</div>
        ${legs ? `<div class="mc-legs" data-testid="mc-legs">${legs}</div>` : ""}
        <div class="mc-estimates" data-testid="mc-estimates">
          <div class="mc-est-card" data-testid="mc-est-season"><div><strong>${_esc(_t("mc.season","Seasonality"))}</strong> <span class="today-alert-badge">${_esc(sea.label || "Estimate")}</span></div><div>${_esc(sea.level || "")} (${_esc(sea.monthName || "")})</div><div class="muted mc-note">${_esc(sea.note || "")}</div></div>
          <div class="mc-est-card" data-testid="mc-est-crowds"><div><strong>${_esc(_t("mc.crowds","Crowds"))}</strong> <span class="today-alert-badge">${_esc(cr.label || "Estimate")}</span></div><div>${_esc(cr.level || "")}</div><div class="muted mc-note">${_esc(cr.note || "")}</div></div>
          <div class="mc-est-card" data-testid="mc-est-carbon"><div><strong>${_esc(_t("mc.carbon","Carbon footprint"))}</strong> <span class="today-alert-badge">${_esc(car.label || "Estimate")}</span></div><div>≈ ${_esc(car.totalKg || 0)} kg CO₂ total · ${_esc(car.perTravelerKg || 0)} kg per traveler</div><div class="muted mc-note">${_esc(car.note || "")}</div></div>
        </div>
        <div class="settings-data-actions mc-result-actions" style="margin-top:10px">
          <button type="button" class="btn small primary" id="mcSaveBtn" data-testid="mc-save" onclick="mcSavePlan()" ${u.busy || !p.feasible ? "disabled" : ""}>${_esc(_t("mc.save","Save route to this trip"))}</button>
          <button type="button" class="btn small secondary" id="mcCreateBtn" data-testid="mc-create-trip" onclick="mcCreateTrip()" ${u.busy || !p.feasible ? "disabled" : ""}>${_esc(_t("mc.create","Create a separate new trip"))}</button>
        </div>
        <p class="mc-result-hint">${_esc(_t("mc.resultHint","Saving stores the route in this trip. Creating adds a new trip to My Trips and leaves this one unchanged."))}</p>
      </div>`;
    }
    el.innerHTML = `<div class="mc-builder">
      <div class="mc-scope">
        <span class="mc-scope-badge" aria-hidden="true">${typeof icon === "function" ? icon("compass") : ""}</span>
        <div class="mc-scope-text">
          <strong>${_esc(_t("mc.scopeTitle","Planning for this trip"))}: ${_esc(tripName)}</strong>
          <span>${_esc(_t("mc.scopeNote","This builder is linked to your current trip. Try routes freely — nothing changes until you save. Saving stores this route in this trip; creating starts a separate new trip."))}</span>
        </div>
      </div>
      <section class="mc-block">
        <h4 class="mc-block-title">${_esc(_t("mc.setup","Route setup"))}</h4>
        <div class="mc-setup">
          <label class="mc-field"><span>${_esc(_t("mc.origin","Starting city"))}</span><input id="mcOrigin" type="text" value="${_esc(u.origin || "")}" placeholder="e.g. Paris" autocomplete="off"></label>
          <label class="mc-field"><span>${_esc(_t("mc.tripType","Trip type"))}</span><select id="mcTripType" onchange="mcTypeChanged(this.value)">
            <option value="round_trip" ${u.tripType === "round_trip" ? "selected" : ""}>${_esc(_t("mc.round","Round trip"))}</option>
            <option value="open_jaw" ${u.tripType === "open_jaw" ? "selected" : ""}>${_esc(_t("mc.openJaw","Open-jaw (different return city)"))}</option>
            <option value="one_way" ${u.tripType === "one_way" ? "selected" : ""}>${_esc(_t("mc.oneWay","One-way"))}</option>
          </select></label>
          <label class="mc-field"><span>${_esc(_t("mc.returnCity","Return city"))}</span><input id="mcReturnCity" type="text" value="${_esc(u.tripType === "round_trip" ? (u.origin || u.returnCity || "") : (u.returnCity || ""))}" placeholder="${u.tripType === "open_jaw" ? "e.g. Rome" : _esc(_t("mc.returnSame","Same as starting city"))}" autocomplete="off" ${u.tripType !== "open_jaw" ? "disabled" : ""}><span class="mc-field-hint">${_esc(u.tripType === "one_way" ? _t("mc.returnOneWay","Not needed for a one-way route") : (u.tripType === "round_trip" ? _t("mc.returnRound","Fixed to your starting city for round trips") : _t("mc.returnOpenJaw","Choose the city you fly home from"))) }</span></label>
        </div>
      </section>
      <section class="mc-block">
        <div class="mc-block-head">
          <div>
            <h4 class="mc-block-title">${_esc(_t("mc.stays","City stays"))}</h4>
            <p class="mc-block-sub">${_esc(_t("mc.staysHelp","Each stay is one city and the dates you are there."))}</p>
          </div>
        </div>
        <div class="mc-segs">${segRows}</div>
        <div class="mc-actions">
          <div class="mc-action">
            <button type="button" class="btn small mc-add-btn" id="mcAddSegBtn" onclick="mcAddSegment()" ${segCount >= 8 ? "disabled" : ""} aria-describedby="mcAddHint"><span aria-hidden="true">+</span> ${_esc(_t("mc.addStay","Add another stay"))}</button>
            <span class="mc-action-hint" id="mcAddHint">${_esc(_t("mc.addStayHint","Adds one more city stop to your route."))}</span>
          </div>
          <div class="mc-action mc-action-primary">
            <button type="button" class="btn primary mc-check-btn" id="mcCheckBtn" data-testid="mc-check" onclick="mcCheckPlan()" ${u.busy ? "disabled" : ""} aria-describedby="mcCheckHint">${_esc(u.busy ? _t("mc.checking","Checking…") : _t("mc.check","Check route & estimates"))}</button>
            <span class="mc-action-hint" id="mcCheckHint">${_esc(_t("mc.checkHint","Checks dates and city order, then shows transport, season, crowds and CO₂ estimates. Doesn't book or change your trip."))}</span>
          </div>
        </div>
      </section>
      ${u.error ? `<div class="review-warning mc-alert" data-testid="mc-error">${_esc(u.error)}</div>` : ""}
      ${u.result ? `<div class="mc-saved" data-testid="mc-saved">${_esc(u.result)}</div>` : ""}
      ${resultHtml}
      <p class="mc-disclaimer">${_esc(_t("mc.estimateNote","Seasonality, crowds and CO₂ are rough estimates from month and straight-line distance — not live prices, visitor forecasts or a booked itinerary."))}</p>
    </div>`;
    const rc = document.getElementById("mcReturnCity");
    if (rc) {
      const ro = u.tripType !== "open_jaw";
      rc.disabled = ro;
      if (u.tripType === "round_trip") rc.value = u.origin || "";
      if (u.tripType === "one_way") rc.value = "";
      if (u.tripType === "open_jaw" && (!rc.value || rc.value === u.origin)) rc.value = "";
    }
  }

  async function _loadSaved() {
    const u = _ui(); if (!u) return;
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/multicity`);
      if (res && res.plan) {
        const p = res.plan;
        u.origin = p.origin || u.origin; u.tripType = p.tripType || u.tripType; u.returnCity = p.returnCity || u.returnCity;
        u.segments = (p.segments || []).map(s => ({ city: s.city, dateFrom: s.dateFrom, dateTo: s.dateTo }));
        u.plan = p; u.issues = []; u.result = "Loaded the saved multi-city plan for this trip.";
        _render();
      }
    } catch (_) {}
  }
  function openMulticityModal() {
    S._mcUI = _defaultState();
    openModal("multicityModal");
    _render();
    _loadSaved();
  }
  function ensureMulticityInline() {
    if (!document.getElementById("multicityInlineContent")) return;
    if (!S._mcUI) S._mcUI = _defaultState();
    _render();
    if (!S._mcUI._inlineLoaded) {
      S._mcUI._inlineLoaded = true;
      _loadSaved();
    }
  }
  function closeMulticityModal() { closeModal("multicityModal"); }
  function mcTypeChanged(v) {
    const u = _ui(); if (!u) return;
    _collect(); u.tripType = v;
    if (v === "round_trip") u.returnCity = u.origin;
    u.plan = null; u.issues = []; u.error = ""; u.result = "";
    _render();
  }
  function mcAddSegment() {
    const u = _ui(); if (!u) return;
    _collect();
    if ((u.segments || []).length >= 8) return;
    const last = u.segments[u.segments.length - 1] || { dateTo: _isoAddDays(new Date().toISOString().slice(0, 10), 4) };
    u.segments.push({ city: "", dateFrom: last.dateTo, dateTo: _isoAddDays(last.dateTo, 2) });
    u.plan = null; u.issues = []; u.result = ""; u.error = "";
    _render();
  }
  function mcRemoveSegment(i) {
    const u = _ui(); if (!u) return;
    _collect();
    if (u.segments.length <= 2) return;
    u.segments.splice(i, 1);
    u.plan = null; u.issues = []; u.result = ""; u.error = "";
    _render();
  }
  async function mcCheckPlan() {
    const u = _ui(); if (!u || u.busy) return;
    _collect();
    u.busy = true; u.error = ""; u.issues = []; u.result = ""; u.plan = null;
    _render();
    try {
      const res = await window.TripLibrary.api("/multicity/plan", { method: "POST", body: JSON.stringify(_payload()) });
      u.busy = false; u.plan = res; u.issues = res.issues || [];
      if (!res.feasible) u.error = "Fix the issues below and check again.";
      _render();
    } catch (e) {
      u.busy = false; u.error = (e && e.message) || "Could not check this multi-city plan";
      _render();
    }
  }
  async function mcSavePlan() {
    const u = _ui(); if (!u || u.busy || !u.plan || !u.plan.feasible) return;
    _collect();
    u.busy = true; u.error = ""; u.result = "";
    _render();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/multicity`, { method: "POST", body: JSON.stringify(_payload()) });
      u.busy = false; u.plan = res.plan || u.plan;
      u.result = "Saved to this trip.";
      if (typeof showToast === "function") showToast("Multi-city plan saved");
      _render();
    } catch (e) {
      u.busy = false; u.error = (e && e.message) || "Could not save this multi-city plan";
      _render();
    }
  }
  async function mcCreateTrip() {
    const u = _ui(); if (!u || u.busy || !u.plan || !u.plan.feasible) return;
    _collect();
    u.busy = true; u.error = ""; u.result = "";
    _render();
    try {
      const res = await window.TripLibrary.api("/multicity/create-trip", { method: "POST", body: JSON.stringify(_payload()) });
      const trip = res && res.trip;
      u.busy = false;
      if (!trip || !trip.id) throw new Error("Trip was not created");
      if (typeof showToast === "function") showToast("Trip created from multi-city plan");
      if (S._mcUI) S._mcUI._inlineLoaded = false;
      closeMulticityModal();
      if (typeof loadServerTrip === "function") { await loadServerTrip(trip.id); }
      else if (window.TripLibrary && window.TripLibrary.restoreLegacyFromServer) { await window.TripLibrary.restoreLegacyFromServer(trip); render(); }
    } catch (e) {
      u.busy = false; u.error = (e && e.message) || "Could not create a trip from this plan";
      _render();
    }
  }
  window.openMulticityModal = openMulticityModal;
  window.ensureMulticityInline = ensureMulticityInline;
  window.closeMulticityModal = closeMulticityModal;
  window.mcTypeChanged = mcTypeChanged;
  window.mcAddSegment = mcAddSegment;
  window.mcRemoveSegment = mcRemoveSegment;
  window.mcCheckPlan = mcCheckPlan;
  window.mcSavePlan = mcSavePlan;
  window.mcCreateTrip = mcCreateTrip;
})();
