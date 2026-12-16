/* ── Plan styles, Test a day, Facts & sources ───────────────────────── */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k, d) { return typeof i18nT === 'function' ? i18nT(k, d) : d; }
  function ui() {
    if (!S._tripExtrasUI) S._tripExtrasUI = {
      scenarios: null, scenariosLoaded: false, scenariosLoading: false, scenariosError: '',
      sim: null, simDay: null, simLoaded: false, simLoading: false, simError: '',
      claims: null, claimsLoaded: false, claimsLoading: false, claimsError: '',
      busy: false
    };
    return S._tripExtrasUI;
  }
  const LOADING = (label) => `<div class="muted" style="padding:14px 2px">${_esc(label)}</div>`;
  const ERROR = (msg) => `<div class="review-result conflict" role="alert"><div class="review-result-text">${_esc(msg || 'Could not load this section')}</div></div>`;

  // ── Plan styles (Value / Balanced / Experience) ──────────────────
  function _planStylesHtml() {
    const u = ui();
    if (u.scenariosLoading && !u.scenarios) return LOADING('Loading plan styles…');
    if (u.scenariosError && !u.scenarios) return ERROR(u.scenariosError);
    const sc = u.scenarios || {};
    const variants = (sc.variants || []).map(v => `<div class="scenario-card" data-scenario-id="${_esc(v.variantId)}">
      <div class="scenario-head"><strong>${_esc(v.label)}</strong><span class="arena-badge">${_esc(typeof fmtMoney === 'function' ? fmtMoney(v.allInCost) : ('$' + v.allInCost))}</span></div>
      ${v.proposer === 'ai' || v.variantId === 'ai' ? '<div class="muted scenario-meta" data-testid="scenario-ai-badge">AI-proposed · validated by Patch Engine</div>' : ''}
      <div class="muted scenario-meta">${_esc(v.hotelClass)} · ${_esc(v.pace)} · health ${_esc(v.healthScore)}/100 · delta ${_esc(typeof fmtMoney === 'function' ? fmtMoney(v.budgetDelta) : ('$' + v.budgetDelta))}</div>
      <div class="scenario-highlights">${(v.highlights || []).map(h => `<span class="chip">${_esc(h)}</span>`).join('')}</div>
      <button type="button" class="btn small scenario-choose" onclick="chooseScenario('${_esc(v.variantId)}')">Choose ${_esc(v.label)}</button>
    </div>`).join('');
    return `<section class="insight-section" data-testid="scenario-compare">
      <div class="insight-head"><strong>${esc(_t('insights.compareTitle', 'Choose a plan style'))}</strong><span class="muted">base all-in ${_esc(typeof fmtMoney === 'function' ? fmtMoney(sc.baseAllIn ?? 0) : ('$' + (sc.baseAllIn ?? 0)))} of ${_esc(typeof fmtMoney === 'function' ? fmtMoney(sc.budgetTotal ?? 0) : ('$' + (sc.budgetTotal ?? 0)))}</span></div>
      <div class="muted insight-sub">${esc(_t('insights.compareSub', 'Three ready versions of this trip. Choosing one applies it — you can Undo.'))}</div>
      <div class="scenario-grid">${variants || `<div class="muted">${esc(_t('insights.noStyles', 'No plan styles available for this trip yet.'))}</div>`}</div>
    </section>`;
  }
  function _renderPlanStylesHost() {
    const el = document.getElementById('planStylesInlineContent');
    if (!el) return;
    el.innerHTML = _planStylesHtml();
    if (typeof translateDom === 'function') translateDom(el);
  }
  async function loadPlanStylesInline(force) {
    const u = ui();
    if (u.scenariosLoading) return;
    if (u.scenariosLoaded && !force) { _renderPlanStylesHost(); return; }
    u.scenariosLoading = true; u.scenariosError = '';
    _renderPlanStylesHost();
    try {
      const tripId = await window._tripEnsureBackend();
      u.scenarios = await window.TripLibrary.api('/travel/scenarios', { method: 'POST', body: JSON.stringify({ tripId, mode: S.serverMode === 'sample' ? 'sample' : 'auto', language: (typeof getLocale === 'function' ? getLocale() : (S.locale || 'en')) }) });
      u.scenariosLoaded = true;
    } catch (e) {
      u.scenariosError = e.message || 'Could not load plan styles';
    }
    u.scenariosLoading = false;
    _renderPlanStylesHost();
  }
  function ensurePlanStylesInline() {
    if (!document.getElementById('planStylesInlineContent')) return;
    loadPlanStylesInline(false);
  }

  async function chooseScenario(variantId) {
    const u = ui(); if (u.busy || !S._serverTripId) return;
    u.busy = true;
    try {
      const variant = ((u.scenarios && u.scenarios.variants) || []).find(v => v.variantId === variantId);
      if (variant && variant.patch && variant.patch.ops) window._applyOpsToLegacy(variant.patch.ops);
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/scenarios/choose`, {
        method: 'POST', body: JSON.stringify({ variantId, baseRevisionSeq: S._serverRevisionSeq }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      showToast(`Scenario chosen: ${variantId}`);
      u.scenariosLoaded = false;
      if (typeof render === 'function') render();
    } catch (e) { showToast(e.message || 'Could not choose scenario', 'error'); }
    u.busy = false;
  }

  // ── Test a day (moved into Today & alerts) ───────────────────────
  function _simDayTitle(di) {
    const days = (S.itinerary && S.itinerary.days) || [];
    const d = days[di] || {};
    return d.title || '';
  }
  function _testDayHtml() {
    const u = ui();
    if (u.simLoading && !u.sim) return LOADING('Testing this day…');
    if (u.simError && !u.sim) return ERROR(u.simError);
    const sim = u.sim || {};
    const days = (S.itinerary && S.itinerary.days) || [];
    const dayCount = Math.max(1, days.length);
    const activeDay = sim.dayIndex != null ? Number(sim.dayIndex) : (u.simDay != null ? u.simDay : 0);
    const opts = days.map((d, i) => `<option value="${i}" ${i === activeDay ? 'selected' : ''}>${i + 1}${d && d.title ? ' · ' + _esc(d.title) : ''}</option>`).join('');
    const dayTitle = sim.dayTitle || (days[activeDay] && days[activeDay].title) || '';
    const conf = (sim.conflicts || []).map(f => `<div class="sim-conflict"><span class="review-sev">${_esc(f.severity)}</span> <span class="sim-conflict-title">${_esc(f.title)}</span></div>`).join('');
    return `<section class="insight-section" data-testid="trip-simulator">
      <div class="insight-head"><strong>${esc(_t('insights.dayTitle', 'Test a day'))} · ${_esc(activeDay + 1)}${dayTitle ? ': ' + _esc(dayTitle) : ''}</strong><span class="arena-badge">${_esc((sim.estimates || {}).label || 'Estimated')}</span></div>
      <div class="muted insight-sub">${esc(_t('insights.daySub', 'See what happens if something changes on one day. Estimates only — not live traffic.'))}</div>
      ${dayCount > 1 ? `<label class="sim-day-picker" style="display:inline-flex;align-items:center;gap:6px;font-size:12.5px;color:var(--fg-dim);margin:4px 0 8px">${esc(_t('insights.pickDay', 'Day to test'))}
        <select id="simDaySelect" onchange="testDaySetDay(this.value)" aria-label="${esc(_t('insights.pickDay', 'Day to test'))}">${opts}</select>
      </label>` : ''}
      <div class="sim-conflicts">${conf || `<div class="booking-match">${esc(_t('insights.noConflicts', 'No conflicts for this day.'))}</div>`}</div>
      ${conf ? `<button type="button" class="btn small" id="simFixBtn" onclick="fixSimulatedDay()">${esc(_t('insights.fixDay', 'Fix this day'))}</button>` : ''}
    </section>`;
  }
  function _renderTestDayHost() {
    const el = document.getElementById('testDayInlineContent');
    if (!el) return;
    el.innerHTML = _testDayHtml();
    if (typeof translateDom === 'function') translateDom(el);
  }
  async function loadTestDayInline(force) {
    const u = ui();
    if (u.simLoading) return;
    if (u.simLoaded && !force) { _renderTestDayHost(); return; }
    u.simLoading = true; u.simError = '';
    _renderTestDayHost();
    try {
      const tripId = await window._tripEnsureBackend();
      const dayCount = Math.max(1, (S.itinerary && S.itinerary.days ? S.itinerary.days.length : 1));
      if (u.simDay == null || u.simDay < 0 || u.simDay >= dayCount) u.simDay = Math.min(1, dayCount - 1);
      u.sim = await window.TripLibrary.api('/travel/simulate-day', { method: 'POST', body: JSON.stringify({ tripId, dayIndex: u.simDay }) });
      u.simLoaded = true;
    } catch (e) {
      u.simError = e.message || 'Could not test this day';
    }
    u.simLoading = false;
    _renderTestDayHost();
  }
  async function testDaySetDay(value) {
    const u = ui();
    const n = parseInt(value, 10);
    if (!Number.isFinite(n)) return;
    u.simDay = Math.max(0, n);
    u.simLoaded = false;
    await loadTestDayInline(true);
  }
  function ensureTestDayInline() {
    if (!document.getElementById('testDayInlineContent')) return;
    loadTestDayInline(false);
  }
  async function fixSimulatedDay() {
    const u = ui(); if (u.busy || !S._serverTripId) return;
    u.busy = true;
    try {
      const sim = u.sim || {};
      const dayIndex = sim.dayIndex != null ? Number(sim.dayIndex) : (u.simDay || 0);
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/simulate-day/fix`, {
        method: 'POST', body: JSON.stringify({ dayIndex, baseRevisionSeq: S._serverRevisionSeq }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      showToast('Day fixed');
      u.simLoaded = false;
      if (typeof render === 'function') render();
    } catch (e) { showToast(e.message || 'No automatic fix for this day', 'error'); }
    u.busy = false;
  }
  window.testDaySetDay = testDaySetDay;

  // ── Facts & sources (moved into Check trip) ──────────────────────
  const FIELD_LABELS = {
    'flights.price': 'Flight price',
    'hotel.price': 'Hotel price',
    'hotel.availability': 'Hotel availability',
    'attractions.att.price': 'Attraction price',
    'opening.mercat_del_born': 'Mercat del Born hours',
    'weather.day2': 'Day 2 weather'
  };
  function _factsHtml() {
    const u = ui();
    if (u.claimsLoading && !u.claims) return LOADING('Loading facts & sources…');
    if (u.claimsError && !u.claims) return ERROR(u.claimsError);
    const claims = u.claims || {};
    const cov = claims.coverage || {};
    const claimRows = (claims.claims || []).map(c => {
      const raw = String(c.field || '');
      const label = FIELD_LABELS[raw] || raw.replace(/[._]+/g, ' ').replace(/\b\w/g, m => m.toUpperCase());
      return `<div class="claim-row" data-claim-field="${_esc(c.field)}"><span class="claim-field">${_esc(label)}</span><span>${_esc(c.value)}</span><span class="claim-source src-${_esc(c.sourceType)}">${_esc(c.sourceType)}</span></div>`;
    }).join('');
    return `<section class="insight-section" data-testid="claim-ledger">
      <div class="insight-head"><strong>${esc(_t('insights.factsTitle', 'Where the numbers come from'))}</strong><span class="arena-badge">Verified ${_esc(cov.verified ?? 0)}/${_esc(cov.total ?? 0)} · ${_esc(cov.percent ?? 0)}%</span></div>
      <div class="muted insight-sub">${esc(_t('insights.factsSub', 'Verified facts have a source URL. Everything else is clearly marked as an estimate.'))}</div>
      <div class="claim-list">${claimRows || `<div class="muted">${esc(_t('insights.noClaims', 'No facts recorded for this trip yet.'))}</div>`}</div>
    </section>`;
  }
  function _renderFactsHost() {
    const el = document.getElementById('factsInlineContent');
    if (!el) return;
    el.innerHTML = _factsHtml();
    if (typeof translateDom === 'function') translateDom(el);
  }
  async function loadFactsInline(force) {
    const u = ui();
    if (u.claimsLoading) return;
    if (u.claimsLoaded && !force) { _renderFactsHost(); return; }
    u.claimsLoading = true; u.claimsError = '';
    _renderFactsHost();
    try {
      const tripId = await window._tripEnsureBackend();
      u.claims = await window.TripLibrary.api(`/trips/${tripId}/claims`);
      u.claimsLoaded = true;
    } catch (e) {
      u.claimsError = e.message || 'Could not load facts & sources';
    }
    u.claimsLoading = false;
    _renderFactsHost();
  }
  function ensureFactsInline() {
    if (!document.getElementById('factsInlineContent')) return;
    loadFactsInline(false);
  }

  window.ensurePlanStylesInline = ensurePlanStylesInline;
  window.loadPlanStylesInline = loadPlanStylesInline;
  window.chooseScenario = chooseScenario;
  window.ensureTestDayInline = ensureTestDayInline;
  window.loadTestDayInline = loadTestDayInline;
  window.fixSimulatedDay = fixSimulatedDay;
  window.ensureFactsInline = ensureFactsInline;
  window.loadFactsInline = loadFactsInline;
})();
