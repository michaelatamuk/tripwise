/* ── S2 Trip Review Board: deterministic checks, lanes, evidence, apply safe fixes ── */
(function () {
  const LANE_ORDER = [
    ["budget", "Budget"], ["logistics", "Logistics"], ["weather", "Weather"],
    ["fit", "Fit"], ["evidence", "Evidence"],
  ];
  const SEV_LABEL = { blocker: "Blocker", warning: "Warning", info: "Info" };

  function ui() {
    if (!S._reviewUI) S._reviewUI = { running: false, workflow: [], review: null, error: null, applied: null, busy: false, tab: 'issues' };
    if (!S._reviewUI.tab) S._reviewUI.tab = 'issues';
    return S._reviewUI;
  }
  function _t(k, d) { return typeof i18nT === 'function' ? i18nT(k, d) : d; }

  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  function renderReviewBoard() {
    const u = ui();
    const tab = u.tab === 'facts' ? 'facts' : 'issues';
    const btnLabel = u.running ? 'Checking…' : (u.review ? 'Check again' : 'Check my trip');
    setTimeout(() => { if (tab === 'facts' && typeof window.ensureFactsInline === 'function') window.ensureFactsInline(); }, 0);
    return `<div class="card review-bar" id="reviewBar" data-testid="review-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">Trip check</div>
          <div class="muted review-sub">Checks this trip for budget overruns, tight timing, weather risk, too much walking and unconfirmed prices. It only checks — your plan changes only if you click Apply safe fixes, and you can undo that.</div>
        </div>
        <button type="button" class="btn small primary" id="reviewRunBtn" onclick="runTripReview()" ${u.running || u.busy ? 'disabled' : ''}>${btnLabel}</button>
      </div>
      <div class="insight-tabs check-tabs" role="tablist" aria-label="${esc(_t('check.tabsLabel', 'Check trip sections'))}">
        <button type="button" class="insight-tab${tab === 'issues' ? ' active' : ''}" role="tab" aria-selected="${tab === 'issues' ? 'true' : 'false'}" data-check-tab="issues" onclick="reviewSetTab('issues')">${esc(_t('check.issues', 'Issues'))}</button>
        <button type="button" class="insight-tab${tab === 'facts' ? ' active' : ''}" role="tab" aria-selected="${tab === 'facts' ? 'true' : 'false'}" data-check-tab="facts" onclick="reviewSetTab('facts')">${esc(_t('insights.tabFacts', 'Facts & sources'))}</button>
      </div>
      <div data-check-pane="issues" ${tab === 'issues' ? '' : 'hidden'}>
        <div id="reviewStatus" aria-live="polite">${_reviewStatusHtml()}</div>
      </div>
      <div data-check-pane="facts" ${tab === 'facts' ? '' : 'hidden'}>
        <div id="factsInlineContent" class="facts-inline" data-testid="facts-inline"></div>
      </div>
    </div>`;
  }
  function reviewSetTab(id) {
    const u = ui();
    const next = id === 'facts' ? 'facts' : 'issues';
    if (u.tab === next) return;
    u.tab = next;
    document.querySelectorAll('[data-check-tab]').forEach(b => {
      const on = b.dataset.checkTab === next;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.querySelectorAll('[data-check-pane]').forEach(p => { p.hidden = p.dataset.checkPane !== next; });
    if (next === 'facts' && typeof window.ensureFactsInline === 'function') window.ensureFactsInline();
  }
  window.reviewSetTab = reviewSetTab;

  function _findingHtml(f) {
    const sev = f.severity || 'info';
    const evidence = (f.evidence || []).map(e => `<div class="review-evidence-row"><span>${_esc(e.label)}</span><strong>${_esc(e.value)}</strong></div>`).join('');
    const disabled = !f.fixable && f.disabledReason ? `<div class="review-disabled">${_esc(f.disabledReason)}</div>` : '';
    return `<div class="review-finding sev-${_esc(sev)}" data-finding-id="${_esc(f.id)}" data-rule-id="${_esc(f.ruleId)}">
      <div class="review-finding-top">
        <span class="review-sev">${_esc(SEV_LABEL[sev] || sev)}</span>
        <span class="review-rule">${_esc(f.ruleId)}</span>
      </div>
      <div class="review-finding-title">${_esc(f.title)}</div>
      <div class="review-finding-detail">${_esc(f.detail)}</div>
      ${evidence ? `<div class="review-evidence">${evidence}</div>` : ''}
      ${disabled}
      ${f.fixable && f.fixPatch ? `<label class="review-fix-select"><input type="checkbox" data-review-fix="${_esc(f.id)}" checked onchange="reviewFixSelectionChanged()"><span>Include this safe fix</span></label>` : ''}
      ${f.aiFix ? `<div class="review-ai-fix" data-testid="review-ai-fix"><span class="chip">AI suggestion · validated by Patch Engine</span><div class="review-ai-summary">${_esc((f.aiFix && f.aiFix.summary) || (f.aiFix && f.aiFix.label) || '')}</div><button type="button" class="btn small" onclick="applyReviewAiFix('${_esc(f.id)}')">Apply AI suggestion</button></div>` : ''}
    </div>`;
  }

  function _reviewStatusHtml() {
    const u = ui();
    if (u.running) {
      const wf = u.workflow || [];
      return `<div class="review-progress" data-testid="review-progress">
        <div class="review-progress-line"><span class="replan-step-dot"></span> Running deterministic checks and reviewer agents…</div>
        ${wf.map(w => `<div class="review-wf-row"><span class="review-wf-name">${_esc(w.agentName || w.agentId)}</span><span class="muted">${_esc(w.summary || '')}</span></div>`).join('')}
      </div>`;
    }
    if (u.busy) return `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> Applying safe fixes…</div></div>`;
    if (u.error) {
      return `<div class="review-result conflict" role="alert" data-testid="review-error">
        <div class="review-result-title">Could not complete the review</div>
        <div class="review-result-text">${_esc(u.error.message || 'Please try again.')}</div>
      </div>`;
    }
    if (u.applied) {
      const a = u.applied;
      return `<div class="review-result applied" data-testid="review-applied" role="status">
        <div class="review-result-title">Applied ${a.applied ? plural(a.applied.length, "safe fix", "safe fixes") : "0 safe fixes"}</div>
        <div class="review-result-text">Score ${a.scoreBefore != null ? a.scoreBefore : '—'} → <strong>${a.scoreAfter != null ? a.scoreAfter : '—'}</strong>${a.remainingFindings && a.remainingFindings.length ? ` · ${plural(a.remainingFindings.length, "item")} still worth checking` : ' · all blockers cleared'}</div>
        <div class="replan-actions">
          <button type="button" class="btn small" id="reviewUndo" onclick="undoTripReview()">Undo</button>
        </div>
      </div>`;
    }
    const r = u.review;
    if (!r) return '';
    const fixable = (r.findings || []).filter(f => f.fixable && f.fixPatch);
    const lanesHtml = LANE_ORDER.map(([key, label]) => {
      const items = (r.lanes && r.lanes[key]) || [];
      if (!items.length) return '';
      const narrative = (r.narratives && r.narratives[key]) || '';
      return `<div class="review-lane" data-lane="${key}">
        <div class="review-lane-head"><span>${label}</span><span class="review-lane-count">${items.length}</span></div>
        ${narrative ? `<div class="review-lane-note">${_esc(narrative)}</div>` : ''}
        ${items.map(_findingHtml).join('')}
      </div>`;
    }).join('');
    return `<div class="review-summary" data-testid="review-findings">
      <div class="review-summary-head">
        <div><strong>${_esc(r.source || 'Local checks')}</strong> · Score ${_esc(r.scoreBefore)}/100 · ${_esc(plural(fixable.length, "safe fix", "safe fixes"))}</div>
        <div class="review-summary-actions">
          <span class="muted review-fix-count" id="reviewFixCount">${fixable.length} of ${fixable.length} selected</span>
          <button type="button" class="btn small primary" id="reviewApplySafe" onclick="applyReviewFixes()" ${fixable.length ? '' : 'disabled'}>Apply ${fixable.length} safe fix${fixable.length === 1 ? '' : 'es'}</button>
        </div>
      </div>
      <div class="review-lanes">${lanesHtml}</div>
    </div>`;
  }

  function reviewFixSelectionChanged() {
    const boxes = Array.from(document.querySelectorAll('[data-review-fix]'));
    const selected = boxes.filter(b => b.checked).length;
    const btn = document.getElementById('reviewApplySafe');
    const count = document.getElementById('reviewFixCount');
    if (btn) {
      btn.textContent = `Apply ${selected} safe fix${selected === 1 ? '' : 'es'}`;
      btn.disabled = selected === 0 || ui().busy || ui().running;
    }
    if (count) count.textContent = `${selected} of ${boxes.length} selected`;
  }

  function _refreshReview() {
    const el = document.getElementById('reviewStatus');
    if (el) { el.innerHTML = _reviewStatusHtml(); if (typeof translateDom === "function") translateDom(el); }
    const btn = document.getElementById('reviewRunBtn');
    const u = ui();
    if (btn) {
      btn.disabled = !!(u.running || u.busy);
      btn.textContent = u.running ? 'Checking…' : (u.review ? 'Check again' : 'Check my trip');
    }
    reviewFixSelectionChanged();
  }

  async function runTripReview() {
    const u = ui();
    if (u.running || u.busy) return;
    u.running = true; u.workflow = []; u.review = null; u.error = null; u.applied = null;
    _refreshReview();
    let tripId;
    try {
      tripId = await window._tripEnsureBackend();
    } catch (e) {
      u.running = false; u.error = { message: e.message || 'Local library unavailable' }; _refreshReview(); return;
    }
    try {
      const res = await fetch('/api/travel/review/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tripId, mode: (S.serverMode === 'sample' ? 'sample' : 'auto'), language: (typeof getLocale === 'function' ? getLocale() : (S.locale || 'en')) }),
      });
      if (!res.ok) {
        let data = null; try { data = await res.json(); } catch (_) {}
        throw new Error((data && data.error && data.error.message) || 'Review request failed');
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let sawFindings = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim(); buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (evt.type === 'workflow') {
            u.workflow.push(evt);
            _refreshReview();
          } else if (evt.type === 'findings') {
            u.review = evt; u.running = false; sawFindings = true; _refreshReview();
            S._tripReview = { lanes: evt.lanes || {}, findings: evt.findings || [], scoreBefore: evt.scoreBefore };
            S._tripReviewKey = typeof _tripHealthKey === 'function' ? _tripHealthKey() : '';
            const nFix = (evt.findings || []).filter(f => f.fixable && f.fixPatch).length;
            if (typeof showToast === 'function') {
              showToast(`Check complete · Score ${evt.scoreBefore}/100 · ${plural(nFix, 'safe fix', 'safe fixes')} available`);
            }
          } else if (evt.type === 'error') {
            u.error = { message: evt.message || 'Review failed' }; u.running = false; _refreshReview();
            if (typeof showToast === 'function') showToast(u.error.message, 'error');
          } else if (evt.type === 'done') {
            u.running = false; _refreshReview();
          }
        }
      }
      if (!sawFindings && u.running) {
        u.running = false; u.error = { message: 'Review stream ended without findings.' }; _refreshReview();
      }
    } catch (e) {
      u.running = false; u.error = { message: e.message || 'Review request failed' }; _refreshReview();
    }
  }

  async function applyReviewFixes(idsOverride) {
    const u = ui();
    if (u.busy || !u.review) return;
    const allFixable = (u.review.findings || []).filter(f => f.fixable && f.fixPatch);
    if (!allFixable.length) return;
    const boxes = Array.from(document.querySelectorAll('[data-review-fix]'));
    const requested = Array.isArray(idsOverride) ? idsOverride : (boxes.length ? boxes.filter(b => b.checked).map(b => b.dataset.reviewFix) : allFixable.map(f => f.id));
    const fixable = allFixable.filter(f => requested.includes(f.id));
    if (!fixable.length) { if (typeof showToast === 'function') showToast('Select at least one safe fix to apply.', 'error'); return; }
    if (!S._serverTripId) { showToast('Save or open a trip first.', 'error'); return; }
    u.busy = true; u.error = null; _refreshReview();
    const backupS = JSON.parse(JSON.stringify(S));
    const scoreBefore = u.review.scoreBefore;
    try {
      fixable.forEach(f => window._applyOpsToLegacy((f.fixPatch && f.fixPatch.ops) || []));
      window._updateSavedSnapshot();
      const legacySnapshot = _compactSnapshot();
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/review/apply`, {
        method: 'POST',
        body: JSON.stringify({
          findingIds: fixable.map(f => f.id),
          baseRevisionSeq: S._serverRevisionSeq,
          legacySnapshot,
        }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      u.busy = false; u.review = null; u.workflow = [];
      u.applied = {
        applied: res.applied || fixable.map(f => f.id),
        skipped: res.skipped || [],
        scoreBefore: scoreBefore,
        scoreAfter: res.scoreAfter,
        remainingFindings: res.remainingFindings || [],
      };
      u.backup = backupS;
      if (window._invalidateTripHealth) window._invalidateTripHealth();
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      showToast(`Applied ${plural(u.applied.applied.length, "safe fix", "safe fixes")}`);
      render();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      u.busy = false;
      u.error = { message: (e && e.message) || 'Could not apply fixes' };
      _refreshReview();
    }
  }

  async function applyReviewAiFix(findingId) {
    const u = ui();
    if (u.busy || !u.review || !S._serverTripId) return;
    const finding = (u.review.findings || []).find(f => f.id === findingId);
    const patch = finding && finding.aiFix && finding.aiFix.patch;
    if (!patch) return;
    u.busy = true; u.error = null; _refreshReview();
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      if (!S._richDemo && window._applyOpsToLegacy) window._applyOpsToLegacy(patch.ops || []);
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      const legacySnapshot = _compactSnapshot();
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/patches/apply`, {
        method: 'POST',
        body: JSON.stringify({ patch, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      u.busy = false; u.review = null; u.workflow = [];
      showToast('AI suggestion applied (validated by Patch Engine)');
      render();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      u.busy = false;
      u.error = { message: (e && e.message) || 'Could not apply AI suggestion' };
      _refreshReview();
    }
  }

  async function undoTripReview() {
    const u = ui();
    if (!S._serverTripId || !window.TripLibrary) return;
    try {
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/undo`, { method: 'POST', body: JSON.stringify({}) });
      S._serverRevisionSeq = (res.revision && res.revision.seq) || S._serverRevisionSeq;
      let ok = window._refreshRichLegacyView ? await window._refreshRichLegacyView() : false;
      if (!ok) ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
      if (!ok && u.backup) Object.assign(S, u.backup);
      window._updateSavedSnapshot();
      u.applied = null; u.review = null; u.error = null; u.workflow = [];
      if (window._invalidateTripHealth) window._invalidateTripHealth();
      showToast('Review fixes undone');
      render();
    } catch (e) {
      showToast(e.message || 'Could not undo', 'error');
    }
  }

  window.renderReviewBoard = renderReviewBoard;
  window.runTripReview = runTripReview;
  window.applyReviewFixes = applyReviewFixes;
  window.reviewFixSelectionChanged = reviewFixSelectionChanged;
  window.applyReviewAiFix = applyReviewAiFix;
  window.undoTripReview = undoTripReview;
})();
