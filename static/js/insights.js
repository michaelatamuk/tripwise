/* ── S7 Insights: Claim Ledger, Scenario Compare, Simulator, Share, Evals ── */
(function () {
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function _t(k, d) { return typeof i18nT === 'function' ? i18nT(k, d) : d; }
  function ui() { if (!S._insightsUI) S._insightsUI = { loading: false, claims: null, scenarios: null, sim: null, evals: null, share: null, error: null, busy: false, tab: 'plans' }; return S._insightsUI; }
  function _host() {
    return document.getElementById('insightsInlineContent') || document.getElementById('insightsContent');
  }
  const LOADING_HTML = '<div class="muted" style="padding:14px 2px">Loading claims, scenarios, simulator, share &amp; evals…</div>';

  function _bodyHtml() {
    const u = ui();
    if (u.error) {
      return `<div class="review-result conflict"><div class="review-result-text">${_esc(u.error)}</div></div>`;
    }
    if (u.loading || !u.claims) return LOADING_HTML;
    const tab = ['plans', 'day', 'facts', 'share'].includes(u.tab) ? u.tab : 'plans';
    const claims = u.claims || {};
    const cov = claims.coverage || {};
    const FIELD_LABELS = {
      'flights.price': 'Flight price',
      'hotel.price': 'Hotel price',
      'hotel.availability': 'Hotel availability',
      'attractions.att.price': 'Attraction price',
      'opening.mercat_del_born': 'Mercat del Born hours',
      'weather.day2': 'Day 2 weather'
    };
    const claimRows = (claims.claims || []).map(c => {
      const raw = String(c.field || '');
      const label = FIELD_LABELS[raw] || raw.replace(/[._]+/g, ' ').replace(/\b\w/g, m => m.toUpperCase());
      return `<div class="claim-row" data-claim-field="${_esc(c.field)}"><span class="claim-field">${_esc(label)}</span><span>${_esc(c.value)}</span><span class="claim-source src-${_esc(c.sourceType)}">${_esc(c.sourceType)}</span></div>`;
    }).join('');
    const sc = u.scenarios || {};
    const variants = (sc.variants || []).map(v => `<div class="scenario-card" data-scenario-id="${_esc(v.variantId)}">
      <div class="scenario-head"><strong>${_esc(v.label)}</strong><span class="arena-badge">$${_esc(v.allInCost)}</span></div>
      ${v.proposer === 'ai' || v.variantId === 'ai' ? '<div class="muted scenario-meta" data-testid="scenario-ai-badge">AI-proposed · validated by Patch Engine</div>' : ''}
      <div class="muted scenario-meta">${_esc(v.hotelClass)} · ${_esc(v.pace)} · health ${_esc(v.healthScore)}/100 · delta ${v.budgetDelta > 0 ? '+' : ''}$${_esc(v.budgetDelta)}</div>
      <div class="scenario-highlights">${(v.highlights || []).map(h => `<span class="chip">${_esc(h)}</span>`).join('')}</div>
      <button type="button" class="btn small scenario-choose" onclick="chooseScenario('${_esc(v.variantId)}')">Choose ${_esc(v.label)}</button>
    </div>`).join('');
    const sim = u.sim || {};
    const conf = (sim.conflicts || []).map(f => `<div class="sim-conflict"><span class="review-sev">${_esc(f.severity)}</span> <span class="sim-conflict-title">${_esc(f.title)}</span></div>`).join('');
    const ev = u.evals || {};
    const runs = (ev.runs || []).map(r => `<div class="eval-row"><span>${_esc(r.mode)} · ${_esc(r.source)}</span><strong>${r.elapsedMs != null ? (r.elapsedMs / 1000).toFixed(1) + 's' : '—'}</strong><span>${r.tokensReported ? ((r.tokensIn || 0) + (r.tokensOut || 0)) + ' tok' : '— tok'}</span><span>critic ${_esc(r.criticRevisions ?? 0)}</span></div>`).join('') || '<div class="muted" style="font-size:12.5px">No runs recorded yet — run Plan Arena or a plan step.</div>';
    const tabs = [
      ['plans', _t('insights.tabPlans', 'Compare plans')],
      ['day', _t('insights.tabDay', 'Test a day')],
      ['facts', _t('insights.tabFacts', 'Facts & sources')],
      ['share', _t('insights.tabShare', 'Share & details')]
    ];
    const tabsHtml = tabs.map(([id, label]) => `<button type="button" class="insight-tab${tab === id ? ' active' : ''}" role="tab" aria-selected="${tab === id ? 'true' : 'false'}" data-insight-tab="${id}" onclick="insightsSetTab('${id}')">${esc(label)}</button>`).join('');
    return `<div class="insight-tabs" role="tablist" aria-label="${esc(_t('insights.tabsLabel', 'Insights sections'))}">${tabsHtml}</div>
      <div class="insight-tab-panel" data-insight-panel="plans" ${tab === 'plans' ? '' : 'hidden'}>
        <section class="insight-section" data-testid="scenario-compare">
          <div class="insight-head"><strong>${esc(_t('insights.compareTitle', 'Choose a plan style'))}</strong><span class="muted">base all-in $${_esc(sc.baseAllIn)} of $${_esc(sc.budgetTotal)}</span></div>
          <div class="muted insight-sub">${esc(_t('insights.compareSub', 'Three ready versions of this trip. Choosing one applies it — you can Undo.'))}</div>
          <div class="scenario-grid">${variants}</div>
        </section>
      </div>
      <div class="insight-tab-panel" data-insight-panel="day" ${tab === 'day' ? '' : 'hidden'}>
        <section class="insight-section" data-testid="trip-simulator">
          <div class="insight-head"><strong>${esc(_t('insights.dayTitle', 'Test a day'))} · Day ${_esc((sim.dayIndex ?? 0) + 1)}: ${_esc(sim.dayTitle || '')}</strong><span class="arena-badge">${_esc((sim.estimates || {}).label || 'Estimated')}</span></div>
          <div class="muted insight-sub">${esc(_t('insights.daySub', 'See what happens if something changes on one day. Estimates only — not live traffic.'))}</div>
          <div class="sim-conflicts">${conf || `<div class="booking-match">${esc(_t('insights.noConflicts', 'No conflicts for this day.'))}</div>`}</div>
          ${conf ? `<button type="button" class="btn small" id="simFixBtn" onclick="fixSimulatedDay()">${esc(_t('insights.fixDay', 'Fix this day'))}</button>` : ''}
        </section>
      </div>
      <div class="insight-tab-panel" data-insight-panel="facts" ${tab === 'facts' ? '' : 'hidden'}>
        <section class="insight-section" data-testid="claim-ledger">
          <div class="insight-head"><strong>${esc(_t('insights.factsTitle', 'Where the numbers come from'))}</strong><span class="arena-badge">Verified ${_esc(cov.verified ?? 0)}/${_esc(cov.total ?? 0)} · ${_esc(cov.percent ?? 0)}%</span></div>
          <div class="muted insight-sub">${esc(_t('insights.factsSub', 'Verified facts have a source URL. Everything else is clearly marked as an estimate.'))}</div>
          <div class="claim-list">${claimRows}</div>
        </section>
      </div>
      <div class="insight-tab-panel" data-insight-panel="share" ${tab === 'share' ? '' : 'hidden'}>
        <section class="insight-section" data-testid="share-section">
          <div class="insight-head"><strong>${esc(_t('insights.shareTitle', 'Share a read-only link'))}</strong></div>
          <div class="muted insight-sub">${esc(_t('insights.shareSub', 'Anyone with the link can view this trip — no edit controls and no secrets.'))}</div>
          ${u.share ? `<div class="share-link-row"><code>${_esc(location.origin + u.share.url)}</code><button type="button" class="btn small" onclick="copyShareLink()">Copy</button><button type="button" class="btn small" onclick="revokeShareLink()">Revoke</button></div>` : `<button type="button" class="btn small" id="shareCreateBtn" onclick="createShareLink()">${esc(_t('insights.createLink', 'Create read-only link'))}</button>`}
        </section>
        <details class="insight-advanced">
          <summary>${esc(_t('insights.technical', 'Technical details — run metrics'))}</summary>
          <section class="insight-section" data-testid="evals-strip">
            <div class="insight-head"><strong>${esc(_t('insights.evalsTitle', 'Recent run metrics'))}</strong><span class="muted">missing values show ?</span></div>
            <div class="eval-list">${runs}</div>
          </section>
        </details>
      </div>`;
  }

  function insightsSetTab(id) {
    const u = ui();
    u.tab = ['plans', 'day', 'facts', 'share'].includes(id) ? id : 'plans';
    document.querySelectorAll('[data-insight-tab]').forEach(b => {
      const on = b.dataset.insightTab === u.tab;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.querySelectorAll('[data-insight-panel]').forEach(p => { p.hidden = p.dataset.insightPanel !== u.tab; });
  }

  function _render() {
    const el = _host();
    if (!el) return;
    el.innerHTML = _bodyHtml();
    if (typeof translateDom === 'function') translateDom(el);
  }

  async function _load(el) {
    const u = ui();
    u.loading = true; u.error = null;
    if (el) { el.innerHTML = LOADING_HTML; if (typeof translateDom === 'function') translateDom(el); }
    try {
      const tripId = await window._tripEnsureBackend();
      const dayIndex = Math.min(1, Math.max(0, ((S.itinerary && S.itinerary.days ? S.itinerary.days.length : 1) - 1)));
      const [claims, scenarios, sim, evals] = await Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/claims`),
        window.TripLibrary.api('/travel/scenarios', { method: 'POST', body: JSON.stringify({ tripId, mode: (S.serverMode === 'sample' ? 'sample' : 'auto') }) }),
        window.TripLibrary.api('/travel/simulate-day', { method: 'POST', body: JSON.stringify({ tripId, dayIndex }) }),
        window.TripLibrary.api('/evals?limit=10'),
      ]);
      u.claims = claims; u.scenarios = scenarios; u.sim = sim; u.evals = evals;
      u.loading = false;
      _render();
    } catch (e) {
      u.loading = false; u.error = e.message || 'Could not load insights';
      _render();
    }
  }

  async function openInsightsModal() {
    openModal('insightsModal');
    await _load(document.getElementById('insightsContent'));
  }
  async function loadInsightsInline() {
    const el = document.getElementById('insightsInlineContent');
    if (!el) return;
    await _load(el);
  }

  function closeInsightsModal() { closeModal('insightsModal'); }

  async function _refreshAfterChange() {
    if (S._summaryView === 'manage' && S._editTool === 'insights') {
      render();
      await loadInsightsInline();
    } else {
      closeInsightsModal();
      render();
    }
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
      await _refreshAfterChange();
    } catch (e) { showToast(e.message || 'Could not choose scenario', 'error'); }
    u.busy = false;
  }

  async function fixSimulatedDay() {
    const u = ui(); if (u.busy || !S._serverTripId) return;
    u.busy = true;
    try {
      const sim = u.sim || {};
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/simulate-day/fix`, {
        method: 'POST', body: JSON.stringify({ dayIndex: sim.dayIndex || 0, baseRevisionSeq: S._serverRevisionSeq }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      showToast('Day fixed');
      await _refreshAfterChange();
    } catch (e) { showToast(e.message || 'No automatic fix for this day', 'error'); }
    u.busy = false;
  }

  async function createShareLink() {
    const u = ui(); if (!S._serverTripId) return;
    try {
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/share`, { method: 'POST', body: JSON.stringify({}) });
      u.share = res; _render();
    } catch (e) { showToast(e.message || 'Could not create link', 'error'); }
  }
  async function copyShareLink() {
    const u = ui(); if (!u.share) return;
    try { await navigator.clipboard.writeText(location.origin + u.share.url); showToast('Read-only link copied'); }
    catch (_) { showToast('Copy failed — select the link manually', 'error'); }
  }
  async function revokeShareLink() {
    const u = ui(); if (!u.share || !S._serverTripId) return;
    try { await window.TripLibrary.api(`/trips/${S._serverTripId}/share/${u.share.token}`, { method: 'DELETE' }); u.share = null; _render(); showToast('Link revoked'); }
    catch (e) { showToast(e.message || 'Could not revoke', 'error'); }
  }

  window.openInsightsModal = openInsightsModal;
  window.loadInsightsInline = loadInsightsInline;
  window.renderInsightsInlineBody = _bodyHtml;
  window.insightsSetTab = insightsSetTab;
  window.closeInsightsModal = closeInsightsModal;
  window.chooseScenario = chooseScenario;
  window.fixSimulatedDay = fixSimulatedDay;
  window.createShareLink = createShareLink;
  window.copyShareLink = copyShareLink;
  window.revokeShareLink = revokeShareLink;
})();
