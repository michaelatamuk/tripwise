/* P6-4 plan optimizer modal: route order + budget trims with explainable previews. */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k,d){ return typeof i18nT === "function" ? i18nT(k,d) : d; }
  function _ui() {
    if (!S._optimizerUI) S._optimizerUI = { day: 1, proposal: null, changes: [], summary: "", warnings: [], result: "", error: "", busy: false };
    return S._optimizerUI;
  }
  function _days() {
    const it = (window.TripStore ? TripStore.getItinerary() : S.itinerary) || {};
    return Array.isArray(it.days) ? it.days : [];
  }
  function _render() {
    const el = document.getElementById("optimizerContent");
    if (!el) return;
    const u = _ui();
    const days = _days();
    if (u.day >= days.length) u.day = Math.max(0, days.length - 1);
    const dayOpts = days.map((d, i) => `<option value="${i}" ${i === u.day ? "selected" : ""}>Day ${i + 1} · ${_esc(d.title || "")}</option>`).join("");
    const changes = (u.changes || []).map(c => `<div class="replan-change-row"><span class="replan-change-before">${_esc(c.before || "")}</span><span class="replan-arrow">→</span><span class="replan-change-after">${_esc(c.after || "")}</span>${c.deltaMoney ? `<span class="chip">${c.deltaMoney < 0 ? "−" : "+"}$${Math.abs(Number(c.deltaMoney)).toFixed(0)}</span>` : ""}${c.deltaWalkingKm ? `<span class="chip">${c.deltaWalkingKm < 0 ? "−" : "+"}${_esc(typeof formatDistanceKm === "function" ? formatDistanceKm(Math.abs(Number(c.deltaWalkingKm))) : (Math.abs(Number(c.deltaWalkingKm)).toFixed(1) + " km"))}</span>` : ""}</div>`).join("");
    const proposalHtml = u.proposal ? `<div class="review-result proposal" data-testid="optimizer-proposal">
        <div class="review-result-title">${_esc(u.summary || u.proposal.label || "Proposed optimization")}</div>
        ${changes}
        ${(u.warnings || []).map(w => `<div class="muted" style="font-size:11.5px;margin-top:4px">${_esc(w)}</div>`).join("")}
        <div class="replan-actions">
          <button type="button" class="btn small primary" id="optimizerApplyBtn" data-testid="optimizer-apply" onclick="optimizerApply()" ${u.busy ? "disabled" : ""}>${_esc(_t("optimizer.apply","Apply change"))}</button>
          <button type="button" class="btn small" id="optimizerDiscardBtn" onclick="optimizerDiscard()" ${u.busy ? "disabled" : ""}>${_esc(_t("today.discard","Discard"))}</button>
        </div>
      </div>` : "";
    el.innerHTML = `<p class="muted" style="font-size:12.5px;line-height:1.5;margin:0">${_esc(_t("optimizer.intro","Preview a smarter stop order for one day (keeps the same time windows) or trim optional paid attractions to fit your budget. Nothing changes until you press Apply."))}</p>
      <div class="settings-form-grid" style="margin-top:8px">
        <label>${_esc(_t("optimizer.dayLabel","Day to check route"))}<select id="optimizerDaySelect" onchange="optimizerSetDay(this.value)">${dayOpts || '<option value="0">Day 1</option>'}</select></label>
      </div>
      <div class="settings-data-actions" style="margin-top:8px">
        <button type="button" class="btn small" id="optimizerRouteBtn" data-testid="optimizer-check-route" onclick="optimizerCheckRoute()" ${u.busy ? "disabled" : ""}>${_esc(_t("optimizer.checkRoute","Check route order"))}</button>
        <button type="button" class="btn small" id="optimizerBudgetBtn" data-testid="optimizer-check-budget" onclick="optimizerCheckBudget()" ${u.busy ? "disabled" : ""}>${_esc(_t("optimizer.checkBudget","Check budget trims"))}</button>
      </div>
      <div id="optimizerStatus" class="muted settings-test-result" data-testid="optimizer-status">${_esc(u.error || u.result || "")}</div>
      ${proposalHtml}
      <div class="muted" style="font-size:11.5px;line-height:1.45;margin-top:8px">Distances are straight-line estimates from saved coordinates, not live transit routing. Locked and booked stops stay in place.</div>`;
  }
  function openOptimizerModal() {
    const u = _ui();
    const days = _days();
    if (u.day >= days.length) u.day = Math.max(0, days.length - 1);
    u.proposal = null; u.changes = []; u.summary = ""; u.warnings = []; u.result = ""; u.error = ""; u.busy = false;
    openModal("optimizerModal");
    _render();
  }
  function closeOptimizerModal() { closeModal("optimizerModal"); }
  function optimizerSetDay(v) {
    const u = _ui();
    u.day = Math.max(0, Number(v) || 0);
    u.proposal = null; u.changes = []; u.summary = ""; u.warnings = []; u.result = ""; u.error = "";
    _render();
  }
  async function _preview(url, body, appliedLabel) {
    const u = _ui();
    if (u.busy) return;
    u.busy = true; u.proposal = null; u.changes = []; u.summary = ""; u.warnings = []; u.result = ""; u.error = "";
    _render();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(url.replace("{id}", tripId), { method: "POST", body: JSON.stringify(body || {}) });
      u.busy = false;
      if (res.status === "proposal") {
        u.proposal = res.proposal || null;
        u.changes = res.changes || (res.proposal && res.proposal.changes) || [];
        u.summary = res.summary || res.why || "";
        u.warnings = (res.proposal && res.proposal.warnings) || [];
      } else {
        u.result = res.summary || "No change suggested.";
      }
      _render();
    } catch (e) {
      u.busy = false; u.error = (e && e.message) || "Could not build an optimization preview";
      _render();
    }
  }
  function optimizerCheckRoute() {
    const u = _ui();
    _preview("/trips/{id}/optimize/route/preview", { dayIndex: u.day }, "route");
  }
  function optimizerCheckBudget() {
    _preview("/trips/{id}/optimize/budget/preview", {}, "budget");
  }
  function optimizerDiscard() {
    const u = _ui();
    u.proposal = null; u.changes = []; u.warnings = []; u.summary = "";
    u.result = "Proposal discarded — nothing changed.";
    _render();
  }
  async function optimizerApply() {
    const u = _ui();
    if (u.busy || !u.proposal || !u.proposal.ops) return;
    u.busy = true; u.error = ""; _render();
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      if (window._applyOpsToLegacy) window._applyOpsToLegacy(u.proposal.ops || []);
      window._updateSavedSnapshot();
      const legacySnapshot = typeof _compactSnapshot === "function" ? _compactSnapshot() : undefined;
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/patches/apply`, {
        method: "POST",
        body: JSON.stringify({ patch: u.proposal, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      window._updateSavedSnapshot();
      const label = u.proposal.label || "Plan optimization";
      u.busy = false; u.proposal = null; u.changes = []; u.warnings = []; u.summary = "";
      u.result = `Applied: ${label}. You can undo it from the Trip history.`;
      showToast("Plan optimized");
      if (typeof render === "function") render();
      _render();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      u.busy = false; u.error = (e && e.message) || "Could not apply optimization";
      _render();
    }
  }
  window.openOptimizerModal = openOptimizerModal;
  window.closeOptimizerModal = closeOptimizerModal;
  window.optimizerSetDay = optimizerSetDay;
  window.optimizerCheckRoute = optimizerCheckRoute;
  window.optimizerCheckBudget = optimizerCheckBudget;
  window.optimizerDiscard = optimizerDiscard;
  window.optimizerApply = optimizerApply;
})();
