/* ── S1 Re-plan Copilot: command bar, streaming, diff card, apply/undo ── */
(function () {
  function ui() {
    if (!S._replanUI) S._replanUI = { instruction: "", running: false, steps: [], proposal: null, error: null, applied: false, backup: null };
    return S._replanUI;
  }

  function _t(k, d) { return typeof i18nT === "function" ? i18nT(k, d) : d; }

  function _destinationName() {
    const dest = (typeof S !== "undefined" && S.destinations && S.selectedDest != null) ? S.destinations[S.selectedDest] : null;
    if (dest && dest.name) return dest.name;
    if (typeof S !== "undefined" && S.profile && S.profile.destination) return S.profile.destination;
    return "your destination";
  }

  function _replanChips() {
    const dest = _destinationName();
    const isBarcelona = /barcelona|costa brava|girona/i.test(dest);
    return [
      ["Cheaper", "Cut budget by 15%"],
      ["Swap hotel", `Swap hotel to a boutique in ${dest}`],
      ["Kid-friendly Day 2", "Make Day 2 kid-friendly and less walking"],
      isBarcelona ? ["Add Girona day", "Add one day in Girona"] : ["Add one day", `Add one day in ${dest}`],
    ];
  }

  function _replanBarHtml() {
    const u = ui();
    const chips = _replanChips();
    const sample = S.serverMode === 'sample';
    const sub = sample
      ? _t("replan.subSample", "This preview has no AI model connected. Pick a suggestion below or type a preset phrase (cheaper, swap hotel, kid-friendly, add a day). Free-form requests need an AI key.")
      : _t("replan.askSub", "Ask TripWise to change this trip — you will see a preview before anything is applied.");
    const placeholder = sample
      ? _t("replan.placeholderSample", "Type a preset phrase (e.g. cheaper, swap hotel)…")
      : _t("replan.placeholder", "Ask TripWise to change this trip.");
    return `<div class="card replan-bar" id="replanBar" data-testid="replan-bar">
      <div class="replan-head">
        <div class="replan-title">${esc(_t("replan.title", "Change trip"))}</div>
        <div class="muted replan-sub">${esc(sub)}</div>
      </div>
      <div class="replan-input-row">
        <input id="replanInput" type="text" maxlength="240" autocomplete="off"
          placeholder="${esc(placeholder)}" value="${esc(u.instruction || '')}"
          aria-label="${esc(placeholder)}" onkeydown="if(event.key==='Enter'){event.preventDefault();runReplan();}">
        <button type="button" class="btn primary" id="replanSend" onclick="runReplan()" ${u.running ? 'disabled' : ''}>Propose change</button>
      </div>
      <div class="replan-chips" role="group" aria-label="Suggested changes">
        ${chips.map(([label, text]) => `<button type="button" class="pill replan-chip" data-replan-chip="${esc(label)}" onclick="runReplan(${JSON.stringify(text).replace(/"/g, '&quot;')})" ${u.running ? 'disabled' : ''}>${esc(label)}</button>`).join('')}
      </div>
      <div class="replan-extra-row">
        <span class="muted replan-extra-text">${esc(_t("tools.optimizerDesc", "Preview a better stop order or optional trims."))}</span>
        <button type="button" class="btn small" id="optimizerOpenBtn" onclick="openOptimizerModal()">${esc(_t("tools.optimize", "Optimize plan"))}</button>
      </div>
      <div id="replanStatus" aria-live="polite">${_replanStatusHtml()}</div>
    </div>`;
  }

  function _replanStatusHtml() {
    const u = ui();
    if (u.running) {
      const steps = u.steps.length ? u.steps : [{ name: "Understanding request", status: "running" }];
      return `<div class="replan-progress" data-testid="replan-progress">
        ${steps.map(s => `<div class="replan-step ${esc(s.status || '')}"><span class="replan-step-dot"></span><span>${esc(s.name || s)}</span></div>`).join('')}
      </div>`;
    }
    if (u.error) {
      const err = u.error;
      if (err.code === "locked_conflict") {
        const alts = (err.details && err.details.alternatives) || [];
        return `<div class="replan-result conflict" data-testid="replan-conflict" role="alert">
          <div class="replan-result-title">Conflict with a lock</div>
          <div class="replan-result-text">${esc(err.message || 'This change conflicts with a locked part of your trip.')}</div>
          <div class="replan-actions">
            ${alts.map(a => a.action === 'unlock_and_apply'
              ? `<button type="button" class="btn small primary" onclick="resolveReplanConflict('unlock','${esc(a.affected || '')}')">${esc(a.label)}</button>`
              : `<button type="button" class="btn small" onclick="resolveReplanConflict('keep')">${esc(a.label)}</button>`).join('')}
          </div>
        </div>`;
      }
      if (err.code === "unsupported_instruction") {
        const sug = (err.details && err.details.suggestions) || [];
        const sample = S.serverMode === 'sample';
        const title = sample
          ? _t("replan.sampleErrTitle", "Not available in this preview")
          : _t("replan.errorTitle", "I could not map that request");
        const text = sample
          ? _t("replan.sampleErrText", "This preview only applies the safe preset changes below. For custom requests, connect an AI model key — or change flights, hotels and dates directly in Choose options.")
          : (err.message || _t("replan.errorText", "Try one of these changes:"));
        return `<div class="replan-result conflict" data-testid="replan-error" role="alert">
          <div class="replan-result-title">${esc(title)}</div>
          <div class="replan-result-text">${esc(text)}</div>
          <div class="replan-chips">${sug.map(s => `<button type="button" class="pill replan-chip" onclick="runReplan(${JSON.stringify(s).replace(/"/g, '&quot;')})">${esc(s)}</button>`).join('')}</div>
        </div>`;
      }
      return `<div class="replan-result conflict" data-testid="replan-error" role="alert">
        <div class="replan-result-title">Could not prepare a change</div>
        <div class="replan-result-text">${esc(err.message || 'Please try again.')}</div>
      </div>`;
    }
    if (u.proposal) {
      const p = u.proposal;
      const changes = p.changes && p.changes.length ? p.changes : [];
      const prev = p.preview || {};
      const rows = changes.map(c => {
        const parts = [];
        if (c.deltaMoney) parts.push(`${c.deltaMoney > 0 ? '+' : '−'}${typeof fmtMoney === 'function' ? fmtMoney(Math.abs(c.deltaMoney)) : ('$' + Math.abs(c.deltaMoney))}`);
        if (c.deltaWalkingKm) parts.push(`${c.deltaWalkingKm > 0 ? '+' : '−'}${Math.abs(c.deltaWalkingKm)} km walk`);
        return `<div class="replan-change-row">
          <span class="replan-change-before">${esc(c.before || '')}</span>
          <span class="replan-arrow" aria-hidden="true">→</span>
          <span class="replan-change-after">${esc(c.after || '')}</span>
          ${parts.length ? `<span class="replan-delta">${esc(parts.join(' · '))}</span>` : ''}
        </div>`;
      }).join('');
      const budgetLine = prev.moneyDelta ? `<div class="replan-budget-line">All-in estimate ${prev.moneyDelta < 0 ? 'decreases' : 'increases'} by <strong>${typeof fmtMoney === 'function' ? fmtMoney(Math.abs(prev.moneyDelta)) : ('$' + Math.abs(prev.moneyDelta))}</strong></div>` : '';
      const aiNote = (p.proposer === 'ai' || (p.patch && p.patch.source === 'ai'))
        ? `<div class="replan-warning" data-testid="replan-ai-note">AI-proposed edit${p.model ? ' (' + esc(p.model) + ')' : ''} · validated by Patch Engine; locks and budget checks enforced.</div>` : '';
      return `<div class="replan-result proposal" data-testid="replan-proposal">
        <div class="replan-result-title">${esc(p.summary || (p.patch && p.patch.label) || 'Proposed change')}</div>
        ${aiNote}
        ${rows ? `<div class="replan-change-list">${rows}</div>` : ''}
        ${budgetLine}
        ${(p.warnings || []).map(w => `<div class="replan-warning">${esc(w)}</div>`).join('')}
        <div class="replan-actions">
          <button type="button" class="btn small primary" id="replanApply" onclick="applyReplanProposal()">Apply changes</button>
          <button type="button" class="btn small" id="replanDiscard" onclick="discardReplan()">Discard</button>
        </div>
      </div>`;
    }
    if (u.applied) {
      return `<div class="replan-result applied" data-testid="replan-applied" role="status">
        <div class="replan-result-title">Trip updated</div>
        <div class="replan-result-text">Your plan, budget and map have been refreshed.</div>
        <div class="replan-actions">
          <button type="button" class="btn small" id="replanUndo" onclick="undoReplan()">Undo</button>
        </div>
      </div>`;
    }
    return '';
  }

  function _refreshStatus() {
    const el = document.getElementById('replanStatus');
    if (el) { el.innerHTML = _replanStatusHtml(); if (typeof translateDom === "function") translateDom(el); }
    const send = document.getElementById('replanSend');
    if (send) send.disabled = !!ui().running;
    document.querySelectorAll('.replan-chip').forEach(b => { b.disabled = !!ui().running; });
  }

  async function _ensureBackendTrip() {
    if (S._serverTripId) return S._serverTripId;
    if (window.TripStore && typeof window.TripStore.ensureBackend === "function") {
      return await window.TripStore.ensureBackend();
    }
    if (!window.TripLibrary) throw new Error("Trip Library API unavailable");
    const state = window.TripLibrary.canonicalStateFromLegacy(null);
    const res = await window.TripLibrary.api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
    S._serverTripId = res.trip.id;
    S._serverRevisionSeq = res.revisionSeq || 1;
    return S._serverTripId;
  }

  async function runReplan(instructionOverride) {
    const u = ui();
    if (u.running) return;
    const input = document.getElementById('replanInput');
    const instruction = (typeof instructionOverride === 'string' ? instructionOverride : (input ? input.value : u.instruction || '')).trim();
    if (!instruction) { showToast('Describe the change you want, or pick a chip.', 'error'); return; }
    u.instruction = instruction;
    u.running = true; u.steps = []; u.proposal = null; u.error = null; u.applied = false; u.backup = null;
    if (input) input.value = instruction;
    _refreshStatus();
    let tripId;
    try {
      tripId = await _ensureBackendTrip();
    } catch (e) {
      u.running = false; u.error = { code: 'network', message: e.message || 'Local library unavailable' }; _refreshStatus(); return;
    }
    try {
      const res = await fetch('/api/travel/replan/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tripId, instruction, mode: (S.serverMode === 'sample' ? 'sample' : 'auto'), language: (typeof getLocale === 'function' ? getLocale() : (S.locale || 'en')) }),
      });
      if (!res.ok) {
        let data = null; try { data = await res.json(); } catch (_) {}
        const err = (data && data.error) || { code: 'http_' + res.status, message: 'Re-plan request failed' };
        throw Object.assign(new Error(err.message || 'Re-plan request failed'), { payload: err });
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let sawFinal = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim();
          buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (evt.type === 'step') {
            const existing = u.steps.find(s => s.name === evt.name);
            if (existing) existing.status = evt.status || 'done';
            else u.steps.push({ name: evt.name, status: evt.status || 'running' });
            _refreshStatus();
          } else if (evt.type === 'proposal') {
            u.proposal = evt; u.running = false; sawFinal = true; _refreshStatus();
          } else if (evt.type === 'error') {
            u.error = evt; u.running = false; sawFinal = true; _refreshStatus();
          } else if (evt.type === 'done') {
            u.running = false; _refreshStatus();
          }
        }
      }
      if (!sawFinal && u.running) {
        u.running = false; u.error = { code: 'stream_ended', message: 'Re-plan stream ended without a proposal.' }; _refreshStatus();
      }
    } catch (e) {
      u.running = false;
      u.error = (e && e.payload) || { code: 'network', message: e.message || 'Re-plan request failed' };
      _refreshStatus();
    }
  }

  function _findLegacyItemById(itemId) {
    const days = (S.itinerary && S.itinerary.days) || [];
    let m = /^d(\d+)-i(\d+)$/.exec(String(itemId || ''));
    if (m) {
      const di = Number(m[1]) - 1, ii = Number(m[2]) - 1;
      const day = days[di];
      if (day && day.items && day.items[ii]) return { di, ii, item: day.items[ii] };
    }
    for (let di = 0; di < days.length; di++) {
      const items = days[di].items || [];
      for (let ii = 0; ii < items.length; ii++) {
        if (items[ii].id === itemId) return { di, ii, item: items[ii] };
      }
    }
    return null;
  }

  function _applyOpsToLegacy(ops) {
    ensureTripLocks();
    for (const op of ops || []) {
      const f = op.fields || {};
      if (op.op === 'swap_hotel' || op.op === 'update_hotel') {
        const h = S.selectedHotel != null && S.hotels ? S.hotels[S.selectedHotel] : null;
        if (h) {
          if (f.name) h.name = f.name;
          if (f.neighborhood) h.neighborhood = f.neighborhood;
          if (f.pricePerNight != null) { h.pricePerNight = Number(f.pricePerNight); if (h.price) h.price = Number(f.pricePerNight); }
          if (f.roomType) h.type = f.roomType;
          if (f.rating != null) h.rating = f.rating;
          if (Array.isArray(f.amenities)) h.amenities = f.amenities;
        }
      } else if (op.op === 'update_car') {
        const c = S.selectedCar != null && S.selectedCar >= 0 && S.carRentals ? S.carRentals[S.selectedCar] : null;
        if (c) {
          if (f.pricePerDay != null) c.pricePerDay = Number(f.pricePerDay);
          if (f.model) c.model = f.model;
        }
      } else if (op.op === 'update_item') {
        const found = _findLegacyItemById(op.itemId);
        if (found) {
          const it = found.item;
          for (const k of ['activity', 'time', 'endTime', 'location', 'notes', 'tags', 'cost']) {
            if (Object.prototype.hasOwnProperty.call(f, k)) it[k] = f[k];
          }
        }
      } else if (op.op === 'remove_item') {
        const found = _findLegacyItemById(op.itemId);
        if (found) (S.itinerary.days[found.di].items || []).splice(found.ii, 1);
      } else if (op.op === 'add_item') {
        const day = S.itinerary && S.itinerary.days && S.itinerary.days[op.dayIndex];
        if (day && op.value) day.items = [...(day.items || []), op.value];
      } else if (op.op === 'reorder_items') {
        const day = S.itinerary && S.itinerary.days && S.itinerary.days[op.dayIndex];
        const order = Array.isArray(op.value) ? op.value : [];
        if (day && order.length) {
          const byId = new Map((day.items || []).map(it => [it.id, it]));
          const next = order.map(id => byId.get(id)).filter(Boolean);
          if (next.length === (day.items || []).length) day.items = next;
        }
      } else if (op.op === 'remove_attraction') {
        const val = op.value || {};
        const aid = val.id || op.itemId || '';
        const nm = val.name || (op.fields && op.fields.name) || '';
        if (Array.isArray(S.selectedAttractions) && Array.isArray(S.attractions)) {
          S.selectedAttractions = S.selectedAttractions.filter(idx => {
            const a = S.attractions[idx];
            if (!a) return true;
            return !((aid && String(a.id || '') === String(aid)) || (nm && a.name === nm));
          });
        }
      } else if (op.op === 'add_day') {
        const val = op.value || {};
        const days = (S.itinerary && S.itinerary.days) || [];
        const newDay = {
          day: days.length + 1, title: val.title || 'New day', date: val.date,
          items: (val.items || []).map(it => ({
            time: it.time, activity: it.activity, location: it.location || '', lat: it.lat, lng: it.lng,
            cost: it.cost || 0, notes: it.notes || '', tags: it.tags || [],
          })),
        };
        if (S.itinerary) S.itinerary.days = [...days, newDay];
      } else if (op.op === 'update_dates') {
        if (f.dateFrom) S.budget.dateFrom = f.dateFrom;
        if (f.dateTo) S.budget.dateTo = f.dateTo;
      } else if (op.op === 'update_flight') {
        const fl = S.selectedFlight != null && S.flights ? S.flights[S.selectedFlight] : null;
        if (fl) {
          if (f.price != null) fl.price = Number(f.price) / Math.max(1, Number(S.profile.adults) || 1);
          if (f.returnDate) fl.returnDate = f.returnDate;
        }
      } else if (op.op === 'update_budget') {
        if (f.onsite != null) S.budget.onsite = f.onsite;
        if (f.city_tax != null) S.budget.cityTax = f.city_tax;
      }
    }
    if(window.TripStore){
      if(typeof TripStore.syncInputFromLegacy==="function") TripStore.syncInputFromLegacy();
      if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
      if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
    }
  }

  function _syncStoreFromLegacy() {
    if (!window.TripStore) return;
    if (typeof TripStore.syncInputFromLegacy === 'function') TripStore.syncInputFromLegacy();
    if (typeof TripStore.syncSelectionsFromLegacy === 'function') TripStore.syncSelectionsFromLegacy();
    if (typeof TripStore.syncResultsFromLegacy === 'function') TripStore.syncResultsFromLegacy();
  }

  function _updateSavedSnapshot() {
    try {
      const saves = getSavedTrips();
      let changed = false;
      const dest = S.selectedDest != null && S.destinations ? S.destinations[S.selectedDest] : null;
      const name = typeof tripDisplayTitle === "function" ? tripDisplayTitle(dest) : (dest ? `${dest.name}${dest.country ? ', ' + dest.country : ''}` : 'My Trip');
      const mode = ['jiuwenswarm', 'openjiuwen', 'sample'].includes(S.serverMode) ? S.serverMode : '';
      saves.forEach(s => {
        if ((s.serverId && s.serverId === S._serverTripId) || (S._savedEntryId && s.localId === S._savedEntryId)) {
          s.state = _compactSnapshot();
          s.savedAt = new Date().toLocaleString();
          s.savedAtIso = new Date().toISOString();
          s.name = name;
          s.date = `${fmtDate(S.budget.dateFrom)} — ${fmtDate(S.budget.dateTo)}`;
          s.tripDateFrom = S.budget.dateFrom;
          s.tripDateTo = S.budget.dateTo;
          s.mode = mode;
          if (S._serverTripId) s.serverId = S._serverTripId;
          if (S._serverRevisionSeq) s.revisionSeq = S._serverRevisionSeq;
          changed = true;
        }
      });
      if (changed) localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
      if (typeof window._syncSaveTripButton === "function") window._syncSaveTripButton();
    } catch (_) {}
  }

  async function applyReplanProposal() {
    const u = ui();
    const proposal = u.proposal;
    if (!proposal || !proposal.patch || u.applying) return;
    if (!S._serverTripId) { showToast('Save or open a trip first.', 'error'); return; }
    u.applying = true;
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      _applyOpsToLegacy(proposal.patch.ops || []);
      const legacySnapshot = _compactSnapshot();
      const res = (window.TripStore && typeof window.TripStore.applyPatch === "function")
        ? await window.TripStore.applyPatch(proposal.patch, { baseRevisionSeq: S._serverRevisionSeq, legacySnapshot })
        : await window.TripLibrary.api(`/trips/${S._serverTripId}/patches/apply`, {
            method: 'POST',
            body: JSON.stringify({
              patch: proposal.patch, baseRevisionSeq: S._serverRevisionSeq,
              legacySnapshot,
            }),
          });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      // Only persist locally after the server accepted the patch.
      _updateSavedSnapshot();
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      u.backup = backupS;
      u.proposal = null; u.error = null; u.steps = []; u.running = false; u.applied = true;
      u.instruction = '';
      showToast('Trip updated');
      render();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      _syncStoreFromLegacy();
      const msg = (e && e.message) || 'Could not apply changes';
      u.error = { code: e.code || 'apply_failed', message: msg };
      if (e.code === 'locked_conflict') {
        u.error.details = { affected: e.details && e.details.affected, alternatives: [
          { id: 'keep', label: 'Keep locked selection unchanged', action: 'discard' },
          { id: 'unlock', label: `Unlock ${(e.details && e.details.affected) || 'item'} and apply`, action: 'unlock_and_apply', affected: (e.details && e.details.affected) || 'item' },
        ] };
      }
      _refreshStatus();
    } finally {
      u.applying = false;
    }
  }

  function discardReplan() {
    const u = ui();
    u.proposal = null; u.error = null; u.steps = []; u.applied = false; u.running = false;
    _refreshStatus();
    showToast('Proposal discarded — trip unchanged');
  }

  async function resolveReplanConflict(action, affected) {
    const u = ui();
    if (action === 'keep') { discardReplan(); return; }
    ensureTripLocks();
    const kind = affected === 'flights' || affected === 'flight' ? 'flight'
      : affected === 'hotel' ? 'hotel' : affected === 'car' ? 'car' : null;
    if (!kind) { showToast('Unlock the protected item/day in the plan, then retry.', 'error'); return; }
    S._locks[kind] = false;
    const instruction = u.instruction;
    u.error = null;
    const label = kind === 'flight' ? 'Flight' : kind === 'hotel' ? 'Hotel' : 'Car rental';
    showToast(`${label} unlocked`);
    render();
    await syncCurrentTripToBackend(`${label} unlocked`);
    runReplan(instruction);
  }

  async function undoReplan() {
    const u = ui();
    if (!S._serverTripId || !window.TripLibrary) return;
    try {
      const res = (window.TripStore && typeof window.TripStore.undo === "function")
        ? await window.TripStore.undo()
        : await window.TripLibrary.api(`/trips/${S._serverTripId}/undo`, {
            method: 'POST', body: JSON.stringify({}),
          });
      S._serverRevisionSeq = (res.revision && res.revision.seq) || S._serverRevisionSeq;
      let ok = window._refreshRichLegacyView ? await window._refreshRichLegacyView() : false;
      if (!ok) ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
      if (!ok && u.backup) Object.assign(S, u.backup);
      _updateSavedSnapshot();
      u.applied = false; u.proposal = null; u.error = null; u.steps = []; u.running = false;
      showToast('Change undone');
      render();
    } catch (e) {
      showToast(e.message || 'Could not undo', 'error');
    }
  }

  window._tripEnsureBackend = _ensureBackendTrip;
  window._applyOpsToLegacy = _applyOpsToLegacy;
  window._updateSavedSnapshot = _updateSavedSnapshot;
  window.renderReplanBar = _replanBarHtml;
  window.runReplan = runReplan;
  window.applyReplanProposal = applyReplanProposal;
  window.discardReplan = discardReplan;
  window.resolveReplanConflict = resolveReplanConflict;
  window.undoReplan = undoReplan;
})();
