/* ── Save / Load trips (localStorage + SQLite Trip Library bridge) ───── */
const _SAVE_KEY = 'tripwise_saves';

function getSavedTrips() {
  try { return JSON.parse(localStorage.getItem(_SAVE_KEY) || '[]'); } catch { return []; }
}

function saveTrip() {
  if (S._richDemo) {
    showToast('Demo trip is already saved in My Trips');
    return;
  }
  const dest = S.selectedDest != null ? S.destinations[S.selectedDest] : null;
  const name = dest ? `${dest.name}, ${dest.country}` : 'My Trip';
  const snap = typeof _compactSnapshot === "function" ? _compactSnapshot() : { ...S };
  const saves = getSavedTrips();
  const now = new Date();
  const entry = {
    name,
    date: `${fmtDate(S.budget.dateFrom)} — ${fmtDate(S.budget.dateTo)}`,
    tripDateFrom: S.budget.dateFrom,
    tripDateTo: S.budget.dateTo,
    savedAt: now.toLocaleString(),
    savedAtIso: now.toISOString(),
    mode: ['jiuwenswarm', 'openjiuwen', 'sample'].includes(S.serverMode) ? S.serverMode : '',
    state: snap,
    serverId: S._serverTripId || null,
    revisionSeq: S._serverRevisionSeq || null,
  };
  saves.unshift(entry);
  if (saves.length > 12) saves.pop();
  try {
    localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
    const btn = document.getElementById('saveTripBtn');
    if (btn) {
      const _u=s=>typeof uiText==="function"?uiText(s):s;
      btn.innerHTML = `${icon("check")} ${_u("Saved!")}`;
      btn.classList.add('success');
      setTimeout(() => { btn.innerHTML = `${icon("save")} ${_u("Save Trip")}`; btn.classList.remove('success'); }, 2200);
    }
    showToast('Trip saved to My Trips');
    // Mirror to the local SQLite Trip Library in the background (fallback stays local).
    if (window.TripLibrary) {
      window.TripLibrary.saveLegacyTripToBackend(entry, 0).then(trip => {
        if (trip) {
          S._serverTripId = trip.id;
          S._serverRevisionSeq = trip.revisionSeq || 1;
        }
      });
    }
  } catch (e) {
    showToast('Could not save — storage is full.', 'error');
  }
}

function _tripSortTime(iso, fallback) {
  if (iso) {
    const t = Date.parse(iso);
    if (Number.isFinite(t)) return t;
  }
  if (fallback) {
    const t = Date.parse(fallback);
    if (Number.isFinite(t)) return t;
  }
  return 0;
}

function _savedTripEntries() {
  const saves = getSavedTrips();
  const localServerIds = new Set(saves.map(s => s.serverId).filter(Boolean));
  const items = saves.map((t, i) => ({
    kind: 'local', idx: i, name: t.name, date: t.date, savedAt: t.savedAt,
    mode: t.mode || (t.state && (t.state.sm || t.state.serverMode)) || '',
    serverId: t.serverId || null,
    sortAt: _tripSortTime(t.savedAtIso, t.savedAt),
  }));
  const server = Array.isArray(S._serverTrips) ? S._serverTrips : [];
  server.forEach(t => {
    if (localServerIds.has(t.id)) return;
    items.push({
      kind: 'server', id: t.id, name: t.title || 'Trip',
      date: t.dateFrom ? `${fmtDate(t.dateFrom)} — ${fmtDate(t.dateTo)}` : '',
      savedAt: t.updatedAt ? new Date(t.updatedAt).toLocaleString() : '',
      sortAt: _tripSortTime(t.updatedAt, null),
      status: t.status || '',
      mode: t.planningMode || (t.legacySnapshot && (t.legacySnapshot.sm || t.legacySnapshot.serverMode)) || '',
    });
  });
  items.sort((a, b) => (b.sortAt || 0) - (a.sortAt || 0) || String(a.name).localeCompare(String(b.name)));
  return items;
}

function _refocusSavedModal() {
  const root = document.getElementById('savedTripsModal');
  if (!root) return;
  const target = root.querySelector('.saved-trip-item') || root.querySelector('.settings-close');
  if (target) target.focus({ preventScroll: true });
}

function cancelDeleteTrip(ev) {
  ev.stopPropagation();
  S._confirmDeleteTrip = null;
  renderSavedTripsModal();
  _refocusSavedModal();
}

function deleteTripEntry(kind, ref, ev) {
  ev.stopPropagation();
  const key = `${kind}:${ref}`;
  if (S._confirmDeleteTrip !== key) {
    S._confirmDeleteTrip = key;
    renderSavedTripsModal();
    const btn = document.querySelector('#savedTripsContent .saved-trip-del.confirm');
    if (btn) btn.focus({ preventScroll: true });
    return;
  }
  if (kind === 'local') {
    const saves = getSavedTrips();
    const entry = saves[ref];
    if (entry && entry.serverId && window.TripLibrary) {
      window.TripLibrary.deleteServerTrip(entry.serverId);
    }
    saves.splice(ref, 1);
    localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
  } else if (kind === 'server') {
    if (window.TripLibrary) window.TripLibrary.deleteServerTrip(ref);
    S._serverTrips = (S._serverTrips || []).filter(t => t.id !== ref);
  }
  S._confirmDeleteTrip = null;
  renderSavedTripsModal();
  _refocusSavedModal();
  showToast('Saved trip deleted');
}

function deleteSavedTrip(idx, ev) { return deleteTripEntry('local', idx, ev); }

function _openRestoredLegacy(restored) {
  Object.assign(S, restored);
  if (typeof _afterTripRestore === "function") _afterTripRestore();
  S.packingChecked = S.packingChecked || {};
  closeSavedTripsModal();
  render();
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (PHASES[S.phase].id === "summary") { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
}

function loadSavedTrip(idx) {
  const saves = getSavedTrips(); if (!saves[idx]) return;
  const restored = typeof _restoreSnapshot === "function" ? _restoreSnapshot(saves[idx].state) : saves[idx].state;
  if (saves[idx].serverId) { S._serverTripId = saves[idx].serverId; S._serverRevisionSeq = saves[idx].revisionSeq || null; }
  _openRestoredLegacy(restored);
}

async function loadRichDemoTrip() {
  if (!window.TripLibrary) { showToast('Trip Library API unavailable', 'error'); return; }
  try {
    // Always reload a pristine copy of the 5-day demo trip (previous demos may
    // have been edited by Review fixes / scenarios / bookings during a walkthrough).
    try { await window.TripLibrary.api('/trips/sample_bca_5d', { method: 'DELETE' }); } catch (_) {}
    const res = await window.TripLibrary.api('/trips/sample', { method: 'POST', body: JSON.stringify({}) });
    const trip = res && res.trip;
    if (!trip) throw new Error('Could not load demo trip');
    let ok = await window.TripLibrary.restoreLegacyFromServer(trip);
    if (!ok) {
      const fresh = await window.TripLibrary.fetchServerTrip(trip.id);
      ok = await window.TripLibrary.restoreLegacyFromServer(fresh);
    }
    if (!ok) throw new Error('Rich demo snapshot unavailable');
    S._summaryToolsOpen = false;
    S._summaryView = 'overview';
    closeSavedTripsModal();
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (PHASES[S.phase] && PHASES[S.phase].id === 'summary') { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
    showToast('Loaded 5-day Barcelona & Costa Brava demo');
  } catch (e) {
    showToast(e.message || 'Could not load demo trip', 'error');
  }
}
window.loadRichDemoTrip = loadRichDemoTrip;

async function loadServerTrip(id) {
  if (!window.TripLibrary) return;
  try {
    const trip = await window.TripLibrary.fetchServerTrip(id);
    const ok = await window.TripLibrary.restoreLegacyFromServer(trip);
    if (!ok) { showToast('This saved trip could not be opened in the trip screen.', 'error'); return; }
    closeSavedTripsModal();
    render();
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (PHASES[S.phase] && PHASES[S.phase].id === "summary") { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
  } catch (e) {
    showToast('Could not open trip from local library.', 'error');
  }
}

function showSavedTripsModal() {
  const search = document.getElementById('savedTripsSearch');
  if (search) search.value = S._savedSearch || '';
  openModal('savedTripsModal');
  renderSavedTripsList();
  if (window.TripLibrary) {
    window.TripLibrary.listServerTrips().then(list => {
      if (list) {
        S._serverTrips = list;
        const modal = document.getElementById('savedTripsModal');
        if (modal && modal.style.display !== 'none') renderSavedTripsList();
      }
    });
  }
}

function closeSavedTripsModal() { closeModal('savedTripsModal'); }

function renderSavedTripsModal() { renderSavedTripsList(); }

function _tripModeMeta(mode) {
  if (mode === 'jiuwenswarm') return { cls: 'deep', label: 'Deep Planning' };
  if (mode === 'openjiuwen') return { cls: 'quick', label: 'Quick Planning' };
  if (mode === 'sample') return { cls: 'instant', label: 'Instant Preview' };
  return { cls: 'unknown', label: 'Mode not recorded' };
}

function renderSavedTripsList() {
  const all = _savedTripEntries();
  const q = String(S._savedSearch || '').trim().toLowerCase();
  const items = q ? all.filter(t => `${t.name || ''} ${t.date || ''} ${t.savedAt || ''} ${_tripModeMeta(t.mode).label}`.toLowerCase().includes(q)) : all;
  const el = document.getElementById('savedTripsList') || document.getElementById('savedTripsContent');
  if (!el) return;
  const countEl = document.getElementById('savedTripsCount');
  if (countEl) {
    countEl.textContent = all.length
      ? `${items.length} of ${all.length} trip${all.length === 1 ? '' : 's'} · newest first`
      : 'No trips yet';
  }
  if (!all.length) {
    el.innerHTML = `<div class="empty-state" style="padding:32px 16px">
      <div class="empty-icon">${icon("folder")}</div>
      <div class="empty-title">${esc(typeof uiText==="function"?uiText("No saved trips yet"):"No saved trips yet")}</div>
      <div class="muted" style="font-size:13px">${esc(typeof uiText==="function"?uiText("Finish planning a trip and choose Save Trip on the summary to keep it here."):"Finish planning a trip and choose Save Trip on the summary to keep it here.")}</div>
    </div>`;
    return;
  }
  if (!items.length) {
    el.innerHTML = `<div class="empty-state" style="padding:28px 16px">
      <div class="empty-icon">${icon("search")}</div>
      <div class="empty-title">No trips match “${esc(q)}”</div>
      <div class="muted" style="font-size:13px">Try a destination name or date, or clear the search.</div>
    </div>`;
    return;
  }
  el.innerHTML = items.map((t) => {
    const key = `${t.kind}:${t.kind === 'local' ? t.idx : t.id}`;
    const confirming = S._confirmDeleteTrip === key;
    const openCall = t.kind === 'local' ? `loadSavedTrip(${t.idx})` : `loadServerTrip('${esc(t.id)}')`;
    const delCall = `deleteTripEntry('${t.kind}', ${t.kind === 'local' ? t.idx : `'${esc(t.id)}'`}, event)`;
    return `<div class="saved-trip-item" role="button" tabindex="0" onclick="${openCall}" onkeydown="cardKey(event)">
      <span class="saved-trip-ico" aria-hidden="true">${icon("map")}</span>
      <div style="flex:1;min-width:0">
        <div class="saved-trip-name">${esc(t.name)}<span class="mode-badge mode-${_tripModeMeta(t.mode).cls}"><span class="mode-dot" aria-hidden="true"></span>${esc(_tripModeMeta(t.mode).label)}</span>${t.kind === 'local' && t.serverId ? ' <span class="badge" title="Synced to local Trip Library">Sync</span>' : ''}${t.status === 'draft' ? ' <span class="badge">Draft</span>' : ''}</div>
        <div class="saved-trip-meta">${icon("calendar")} ${esc(t.date)} · saved ${esc(t.savedAt)}</div>
      </div>
      <div class="saved-trip-actions">
      ${confirming
        ? `<button type="button" class="saved-trip-del confirm" onclick="${delCall}" aria-label="Confirm delete ${esc(t.name)}">Delete?</button>
           <button type="button" class="saved-trip-cancel" onclick="cancelDeleteTrip(event)" aria-label="Cancel delete">Cancel</button>`
        : `<span class="saved-trip-open">Open</span><button type="button" class="saved-trip-del" onclick="${delCall}" aria-label="Delete saved trip ${esc(t.name)}" title="Delete trip">${icon("trash")}</button>`}
      </div>
    </div>`;
  }).join('');
}

/* ── Active trip snapshot for offline PWA fallback ─────────────────── */
const _ACTIVE_TRIP_KEY = 'tripwise_active_trip';

function saveActiveTripSnapshot() {
  try {
    if (typeof S === 'undefined' || S.selectedDest == null || !S.destinations || !S.destinations[S.selectedDest]) return;
    if (!S.itinerary) return;
    const payload = {
      state: _compactSnapshot(),
      serverId: S._serverTripId || null,
      revisionSeq: S._serverRevisionSeq || null,
      savedAtIso: new Date().toISOString(),
    };
    localStorage.setItem(_ACTIVE_TRIP_KEY, JSON.stringify(payload));
  } catch (_) { /* storage full / private mode */ }
}

function restoreActiveTripOffline() {
  try {
    if (typeof navigator === 'undefined' || navigator.onLine !== false) return false;
    const raw = localStorage.getItem(_ACTIVE_TRIP_KEY);
    if (!raw) return false;
    const payload = JSON.parse(raw);
    if (!payload || !payload.state) return false;
    const restored = typeof _restoreSnapshot === 'function' ? _restoreSnapshot(payload.state) : payload.state;
    Object.assign(S, restored);
    if (payload.serverId) S._serverTripId = payload.serverId;
    if (payload.revisionSeq) S._serverRevisionSeq = payload.revisionSeq;
    S.phase = 9;
    S.maxPhase = Math.max(Number(S.maxPhase) || 9, 9);
    S._summaryToolsOpen = false;
    S._summaryView = 'overview';
    if (typeof _afterTripRestore === 'function') _afterTripRestore();
    S.packingChecked = S.packingChecked || {};
    return true;
  } catch (_) { return false; }
}
window.saveActiveTripSnapshot = saveActiveTripSnapshot;
window.restoreActiveTripOffline = restoreActiveTripOffline;
