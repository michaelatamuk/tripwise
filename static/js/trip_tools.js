/* ── S5 Trip Tools: Offline Pack, ICS, Spend Tracker, Travel Memory ── */
(function () {
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function spendUI() { if (!S._spendUI) S._spendUI = { list: [], summary: null, split: null, busy: false }; return S._spendUI; }
  function memUI() { if (!S._memUI) S._memUI = { list: [], appliedKeys: [], busy: false }; return S._memUI; }
  const MEM_LABEL = {
    avoid_rental_car: 'No rental car by default',
    no_activities_before_0930: 'Activities start 09:30+',
    walkable_neighborhoods: 'Walkable central stays',
    vegetarian_friendly_dining: 'Vegetarian-friendly dining',
  };

  function renderTripToolsCard() {
    return `<div class="card trip-tools-bar" id="tripToolsBar" data-testid="trip-tools-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">Trip Tools</div>
          <div class="muted review-sub">Take the trip offline, add it to your calendar, track actual spend and manage your local travel preferences.</div>
        </div>
      </div>
      <div class="trip-tools-actions">
        <button type="button" class="btn small" id="offlinePackBtn" onclick="downloadOfflinePack()">Download Offline Pack</button>
        <button type="button" class="btn small" id="icsBtn" onclick="downloadTripIcs()">Add to Calendar (.ics)</button>
        <button type="button" class="btn small" id="spendOpenBtn" onclick="openSpendModal()">Spend Tracker</button>
        <button type="button" class="btn small" id="memoryOpenBtn" onclick="openMemoryModal()">For You · Memory</button>
        <button type="button" class="btn small" id="debriefOpenBtn" onclick="openDebriefModal()">Save a memory</button>
      </div>
    </div>`;
  }

  async function _downloadBlobResponse(res, filename) {
    if (!res.ok) throw new Error('Download failed (' + res.status + ')');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function downloadOfflinePack() {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await fetch(`/api/trips/${tripId}/offline-pack`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      await _downloadBlobResponse(res, `tripwise-${tripId}-offline.html`);
      showToast('Offline Trip Pack downloaded');
    } catch (e) { showToast(e.message || 'Could not generate offline pack', 'error'); }
  }

  async function downloadTripIcs() {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await fetch(`/api/trips/${tripId}/calendar.ics`);
      await _downloadBlobResponse(res, `tripwise-${tripId}.ics`);
      showToast('Calendar .ics downloaded');
    } catch (e) { showToast(e.message || 'Could not export calendar', 'error'); }
  }

  // ── Spend Tracker ────────────────────────────────────────────────
  function openSpendModal() {
    openModal('spendModal');
    loadSpendData();
  }
  function closeSpendModal() { closeModal('spendModal'); }

  function _spendHtml() {
    const u = spendUI();
    const s = u.summary;
    const rows = (u.list || []).map(e => `<div class="spend-row" data-expense-id="${_esc(e.id)}">
      <div class="spend-row-main"><strong>${_esc(e.note || e.category)}</strong><span class="muted"> ${_esc(e.category)} · ${_esc(e.currency)} ${_esc(e.amount)}${e.paidBy && (e.splitWith || []).length ? ` · paid by ${_esc(e.paidBy)} · split with ${e.splitWith.length}` : ''}</span></div>
      <div class="spend-row-right"><span>$${Number(e.amountBase).toFixed(2)}</span><button type="button" class="lock-btn" aria-label="Delete expense" onclick="deleteSpend('${_esc(e.id)}')">${typeof _UNLOCK_SVG !== 'undefined' ? '' : '×'}</button></div>
    </div>`).join('');
    const sp = u.split || null;
    const spMembers = (sp && sp.members) || [];
    const splitHtml = `<div class="spend-shared" data-testid="spend-split">
      <div class="spend-shared-head"><strong>Shared expenses — who owes whom</strong><span class="muted"> in USD</span></div>
      ${spMembers.length ? `
      <div class="spend-quick">
        <input id="spendSharedAmount" type="number" min="0" step="0.01" placeholder="Amount ($)" aria-label="Shared expense amount">
        <input id="spendSharedNote" type="text" placeholder="What for (e.g. dinner)" aria-label="Shared expense note">
        <select id="spendSharedPayer" aria-label="Who paid">${spMembers.map(m => `<option value="${_esc(m)}">Paid by ${_esc(m)}</option>`).join('')}</select>
      </div>
      <div class="spend-split-people" style="display:flex;flex-wrap:wrap;gap:10px;margin:6px 0">${spMembers.map(m => `<label style="display:inline-flex;gap:4px;align-items:center;font-size:12.5px"><input type="checkbox" class="spend-split-person" value="${_esc(m)}" checked> ${_esc(m)}</label>`).join('')}</div>
      <div class="spend-toolbar"><button type="button" class="btn small primary" id="spendAddSharedBtn" onclick="addSharedSpend()">Add &amp; split</button></div>
      ${(sp.balances || []).length ? `<div class="spend-split-balances" data-testid="spend-split-balances" style="margin-top:6px">${sp.balances.map(b => `<div class="spend-row"><span>${_esc(b.person)}</span><strong style="color:${b.balance >= 0 ? 'var(--accent2)' : 'var(--accent)'}">${b.balance >= 0 ? '+' : '-'}$${Math.abs(Number(b.balance)).toFixed(2)}</strong></div>`).join('')}</div>` : ''}
      ${(sp.settlements || []).length ? `<div class="spend-settlements" data-testid="spend-settlements" style="margin-top:6px">${sp.settlements.map(s => `<div class="muted" style="font-size:12.5px">${_esc(s.from)} pays ${_esc(s.to)}: <strong>$${Number(s.amount).toFixed(2)}</strong></div>`).join('')}</div>` : '<div class="muted" style="font-size:12.5px;margin-top:6px">No shared costs yet — add one above and it will show who owes whom.</div>'}` : `<div class="muted" style="font-size:12.5px">Invite people in Settings → Trip group to split shared costs.</div>`}
    </div>`;
    return `<div class="spend-summary" data-testid="spend-summary">
      <div class="arena-metric"><span>Budget total</span><strong>$${s ? Number(s.budgetTotal).toFixed(0) : '—'}</strong></div>
      <div class="arena-metric"><span>Planned all-in</span><strong>$${s ? Number(s.plannedAllIn).toFixed(0) : '—'}</strong></div>
      <div class="arena-metric"><span>Actual logged</span><strong>$${s ? Number(s.actual).toFixed(2) : '0.00'}</strong></div>
      <div class="arena-metric"><span>Remaining</span><strong>$${s ? Number(s.remaining).toFixed(2) : '—'}</strong></div>
    </div>
    <div class="spend-extra" data-testid="spend-extra">
      <div class="arena-metric"><span>End-of-trip forecast</span><strong>$${s ? Number(s.forecast).toFixed(0) : '—'}</strong></div>
      <div class="arena-metric"><span>Remaining / day${s && s.daysLeft ? ` (${s.daysLeft}d)` : ''}</span><strong>$${s ? Number(s.dailyAllowance).toFixed(2) : '—'}</strong></div>
    </div>
    ${s && s.suggestion ? `<div class="review-warning spend-suggestion" data-testid="spend-suggestion"><span>${_esc(s.suggestion)}</span>${s.suggestionPatch ? `<button type="button" class="btn small primary" id="spendApplySuggestion" onclick="applySpendSuggestion()">Apply saving${s.suggestionDelta ? ` (−$${Math.abs(Number(s.suggestionDelta)).toFixed(0)})` : ''}</button>` : ''}</div>` : ''}
    ${(() => {
      const cats = Object.entries((s && s.byCategory) || {}).filter(([, v]) => Number(v) > 0).sort((a, b) => Number(b[1]) - Number(a[1]));
      if (!cats.length) return '';
      const max = Math.max(...cats.map(([, v]) => Number(v)));
      return `<div class="spend-cats" data-testid="spend-categories">${cats.map(([cat, val]) => `<div class="spend-cat-row"><span class="spend-cat-name">${_esc(cat)}</span><span class="spend-cat-bar"><span style="width:${Math.max(6, Math.round(Number(val) / max * 100))}%"></span></span><span class="spend-cat-val">$${Number(val).toFixed(2)}</span></div>`).join('')}</div>`;
    })()}
    <div class="spend-quick">
      <input id="spendQuickInput" type="text" placeholder="e.g. Dinner €48 for two, taxi €14" aria-label="Quick add expense">
      <button type="button" class="btn small primary" id="spendQuickAdd" onclick="quickAddSpend()">Add spend</button>
    </div>
    <div class="spend-toolbar"><button type="button" class="btn small" id="spendCsvBtn" onclick="downloadSpendCsv()">Export CSV</button></div>
    ${splitHtml}
    <div class="spend-list" data-testid="spend-list">${rows || '<div class="muted" style="font-size:12.5px">No expenses logged yet.</div>'}</div>`;
  }

  function _renderSpend() {
    const el = document.getElementById('spendContent');
    if (el) el.innerHTML = _spendHtml();
  }

  async function loadSpendData() {
    const el = document.getElementById('spendContent');
    if (el) el.innerHTML = '<div class="muted" style="padding:16px 2px">Loading spend…</div>';
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const [res, split] = await Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/expenses`),
        window.TripLibrary.api(`/trips/${tripId}/expenses/split`),
      ]);
      const u = spendUI();
      u.list = res.expenses || []; u.summary = res.budgetSummary || null; u.split = split || null;
      _renderSpend();
    } catch (e) {
      if (el) el.innerHTML = `<div class="review-result conflict"><div class="review-result-text">${_esc(e.message || 'Could not load expenses')}</div></div>`;
    }
  }

  async function quickAddSpend() {
    const u = spendUI();
    if (u.busy) return;
    const input = document.getElementById('spendQuickInput');
    const text = (input ? input.value : '').trim();
    if (!text) { showToast('Enter an expense like "taxi €14".', 'error'); return; }
    u.busy = true;
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/expenses/quick-add`, { method: 'POST', body: JSON.stringify({ text }) });
      u.busy = false;
      showToast('Expense added');
      await loadSpendData();
    } catch (e) {
      u.busy = false;
      showToast(e.message || 'Could not add expense', 'error');
    }
  }

  async function addSharedSpend() {
    const u = spendUI();
    if (u.busy) return;
    const amountEl = document.getElementById('spendSharedAmount');
    const noteEl = document.getElementById('spendSharedNote');
    const payerEl = document.getElementById('spendSharedPayer');
    const amount = amountEl ? parseFloat(amountEl.value) : NaN;
    const note = noteEl ? String(noteEl.value || '').trim() : '';
    const paidBy = payerEl ? payerEl.value : '';
    const splitWith = Array.from(document.querySelectorAll('.spend-split-person:checked')).map(el => el.value);
    if (!(amount > 0)) { showToast('Enter a shared expense amount greater than 0.', 'error'); return; }
    if (!paidBy || !splitWith.length) { showToast('Choose who paid and who shares this cost.', 'error'); return; }
    u.busy = true;
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/expenses`, {
        method: 'POST',
        body: JSON.stringify({ amount, currency: 'USD', category: 'other', note: note || 'Shared expense', paidBy, splitWith }),
      });
      u.busy = false;
      showToast('Shared expense added');
      await loadSpendData();
    } catch (e) {
      u.busy = false;
      showToast(e.message || 'Could not add shared expense', 'error');
    }
  }

  async function deleteSpend(id) {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/expenses/${id}`, { method: 'DELETE' });
      await loadSpendData();
    } catch (e) { showToast(e.message || 'Could not delete expense', 'error'); }
  }

  async function applySpendSuggestion() {
    const u = spendUI();
    if (u.busy || !u.summary || !u.summary.suggestionPatch) return;
    if (!S._serverTripId) { showToast('Save or open a trip first.', 'error'); return; }
    u.busy = true;
    try {
      const patch = u.summary.suggestionPatch;
      if (!S._richDemo && window._applyOpsToLegacy) window._applyOpsToLegacy(patch.ops || []);
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      const legacySnapshot = typeof _compactSnapshot === 'function' ? _compactSnapshot() : undefined;
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/patches/apply`, {
        method: 'POST',
        body: JSON.stringify({ patch, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      showToast('Saving applied — plan updated');
      render();
      await loadSpendData();
    } catch (e) {
      showToast(e.message || 'Could not apply saving', 'error');
    }
    u.busy = false;
  }

  // ── Post-trip debrief: opt-in memory, only saved on explicit confirm ──
  function openDebriefModal() {
    const ta = document.getElementById('debriefText');
    if (ta) ta.value = '';
    openModal('debriefModal');
    setTimeout(() => { const el = document.getElementById('debriefText'); if (el) el.focus(); }, 80);
  }
  function closeDebriefModal() { closeModal('debriefModal'); }

  async function saveDebriefMemory() {
    const ta = document.getElementById('debriefText');
    const value = (ta ? ta.value : '').trim();
    if (!value) { showToast('Type what we should remember first.', 'error'); return; }
    try {
      const key = 'debrief_' + value.toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 28) + '_' + Date.now().toString(36).slice(-3);
      await window.TripLibrary.api('/memories', {
        method: 'POST',
        body: JSON.stringify({ key, value, confidence: 0.8, userEdited: true, enabled: true, sourceTripId: S._serverTripId || null }),
      });
      closeDebriefModal();
      showToast('Saved to Travel Memory');
      await loadMemoryDefaults(false);
    } catch (e) { showToast(e.message || 'Could not save memory', 'error'); }
  }

  async function downloadSpendCsv() {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await fetch(`/api/trips/${tripId}/expenses.csv`);
      await _downloadBlobResponse(res, `tripwise-${tripId}-expenses.csv`);
    } catch (e) { showToast(e.message || 'Could not export CSV', 'error'); }
  }

  // ── Travel Memory ────────────────────────────────────────────────
  function openMemoryModal() { openModal('memoryModal'); loadMemories(); }
  function closeMemoryModal() { closeModal('memoryModal'); }

  function _memHtml() {
    const u = memUI();
    const rows = (u.list || []).map(m => `<div class="memory-row${m.enabled ? '' : ' disabled'}" data-memory-id="${_esc(m.id)}" data-memory-key="${_esc(m.key)}">
      <div class="memory-row-main"><strong>${_esc(m.value)}</strong><div class="muted">${_esc(m.key)} · confidence ${Math.round((m.confidence || 0) * 100)}%${m.userEdited ? ' · edited' : ''}</div></div>
      <div class="memory-row-actions">
        <button type="button" class="btn small memory-toggle" onclick="toggleMemory('${_esc(m.id)}', ${m.enabled ? 'false' : 'true'})">${m.enabled ? 'On' : 'Off'}</button>
        <button type="button" class="btn small memory-delete" onclick="deleteMemoryItem('${_esc(m.id)}')">Delete</button>
      </div>
    </div>`).join('');
    const applied = (u.appliedKeys || []).filter(k => MEM_LABEL[k]);
    const appliedHtml = applied.length
      ? `<div class="memory-applied" data-testid="memory-applied"><div class="muted memory-applied-label">Applied to new plans</div><div class="memory-applied-chips">${applied.map(k => `<span class="chip">${_esc(MEM_LABEL[k])}</span>`).join('')}</div></div>`
      : '';
    return `<p class="muted" style="font-size:12.5px;line-height:1.5;margin:0">Local, editable, opt-in preferences. Disabled or deleted memories are not applied to new trips.</p>
      ${appliedHtml}
      <div class="memory-list" data-testid="memory-list">${rows || '<div class="muted">No saved memories yet.</div>'}</div>
      <div class="memory-add">
        <input id="memoryNewValue" type="text" placeholder="Add a preference (e.g. Prefer quiet hotels)" aria-label="New memory">
        <button type="button" class="btn small primary" id="memoryAddBtn" onclick="addMemoryItem()">Add memory</button>
      </div>`;
  }

  function _renderMemories() {
    const el = document.getElementById('memoryContent');
    if (el) el.innerHTML = _memHtml();
  }

  async function loadMemoryDefaults(syncWizard = false) {
    try {
      const res = await window.TripLibrary.api('/memories/defaults');
      const defaults = (res && res.defaults) || {};
      const keys = (res && res.appliedKeys) || defaults.memoryKeysApplied || [];
      S._memoryDefaults = defaults;
      S._memoryAppliedKeys = keys;
      if (S.serverMode !== 'sample') {
        if (Array.isArray(defaults.dietary) && defaults.dietary.length) {
          const cur = Array.isArray(S.prefs.dietary) ? S.prefs.dietary.slice() : [];
          defaults.dietary.forEach(d => { if (!cur.includes(d)) cur.push(d); });
          S.prefs.dietary = cur;
        }
        if (defaults.earliestActivityTime) S.prefs.earliestActivityTime = defaults.earliestActivityTime;
        if (defaults.skipCarRental) S.profile.skipCarRental = true;
        if (defaults.neighborhoodPreference) S.prefs.neighborhoodPreference = defaults.neighborhoodPreference;
      }
      if (syncWizard && S.phase <= 2 && !S.loading) {
        try { render(); } catch (_) {}
      }
      return { defaults, keys };
    } catch (_) { return null; }
  }

  function renderWizardMemoryHint(phaseId) {
    if (S.serverMode === 'sample') return '';
    if (!['profile', 'budget', 'preferences'].includes(phaseId)) return '';
    const keys = (S._memoryAppliedKeys || []).filter(k => MEM_LABEL[k]);
    if (!keys.length) return '';
    return `<div class="memory-wizard-hint" data-testid="wizard-memory-hint">
      <div class="memory-wizard-hint-head">${typeof icon === "function" ? icon("sparkles") : ""} <strong>Prefilled from Travel Memory</strong><span class="muted">New trips use these defaults — edit them in For You · Travel Memory.</span></div>
      <div class="memory-wizard-hint-row">
        <div class="memory-applied-chips">${keys.map(k => `<span class="chip">${_esc(MEM_LABEL[k])}</span>`).join('')}</div>
        <button type="button" class="btn small memory-wizard-manage" onclick="openMemoryModal()">Manage memory</button>
      </div>
    </div>`;
  }

  window.loadMemoryDefaults = loadMemoryDefaults;
  window.renderWizardMemoryHint = renderWizardMemoryHint;

  async function loadMemories() {
    const el = document.getElementById('memoryContent');
    if (el) el.innerHTML = '<div class="muted" style="padding:16px 2px">Loading memories…</div>';
    try {
      const res = await window.TripLibrary.api('/memories');
      await loadMemoryDefaults(false);
      const u = memUI();
      u.list = res.memories || [];
      u.appliedKeys = S._memoryAppliedKeys || [];
      if (S.phase <= 2 && !S.loading) { try { render(); } catch (_) {} }
      _renderMemories();
    } catch (e) {
      if (el) el.innerHTML = `<div class="review-result conflict"><div class="review-result-text">${_esc(e.message || 'Could not load memories')}</div></div>`;
    }
  }

  async function toggleMemory(id, enabled) {
    try {
      await window.TripLibrary.api(`/memories/${id}`, { method: 'PATCH', body: JSON.stringify({ enabled }) });
      await loadMemories();
    } catch (e) { showToast(e.message || 'Could not update memory', 'error'); }
  }

  async function deleteMemoryItem(id) {
    try {
      await window.TripLibrary.api(`/memories/${id}`, { method: 'DELETE' });
      showToast('Memory deleted');
      await loadMemories();
    } catch (e) { showToast(e.message || 'Could not delete memory', 'error'); }
  }

  async function addMemoryItem() {
    const input = document.getElementById('memoryNewValue');
    const value = (input ? input.value : '').trim();
    if (!value) { showToast('Type a preference first.', 'error'); return; }
    try {
      const key = 'user_' + value.toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 32) + '_' + Date.now().toString(36).slice(-3);
      await window.TripLibrary.api('/memories', { method: 'POST', body: JSON.stringify({ key, value, confidence: 0.75, userEdited: true, enabled: true }) });
      if (input) input.value = '';
      showToast('Memory added');
      await loadMemories();
    } catch (e) { showToast(e.message || 'Could not add memory', 'error'); }
  }

  window.renderTripToolsCard = renderTripToolsCard;
  window.downloadOfflinePack = downloadOfflinePack;
  window.downloadTripIcs = downloadTripIcs;
  window.openSpendModal = openSpendModal;
  window.closeSpendModal = closeSpendModal;
  window.quickAddSpend = quickAddSpend;
  window.addSharedSpend = addSharedSpend;
  window.deleteSpend = deleteSpend;
  window.downloadSpendCsv = downloadSpendCsv;
  window.applySpendSuggestion = applySpendSuggestion;
  window.openMemoryModal = openMemoryModal;
  window.closeMemoryModal = closeMemoryModal;
  window.openDebriefModal = openDebriefModal;
  window.closeDebriefModal = closeDebriefModal;
  window.saveDebriefMemory = saveDebriefMemory;
  window.toggleMemory = toggleMemory;
  window.deleteMemoryItem = deleteMemoryItem;
  window.addMemoryItem = addMemoryItem;
})();
