/* ── S0 plan editing: locks, inline item editing, revision history/undo ── */
const _LOCK_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/></svg>';
const _UNLOCK_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8 10V7.5a4 4 0 0 1 7.5-1.8"/></svg>';
const _EDIT_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z"/><path d="M13.5 6.5l3 3"/></svg>';
const _HIST_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.3-5.6"/><path d="M4 4v4h4"/><path d="M12 8v4l3 2"/></svg>';

function ensureTripLocks() {
  if (!S._locks || typeof S._locks !== "object") S._locks = { flight: false, hotel: false, car: false };
  if (!S._dayLocks || typeof S._dayLocks !== "object") S._dayLocks = {};
}
function isTripLocked(kind) { ensureTripLocks(); return !!S._locks[kind]; }
function isDayLocked(di) { ensureTripLocks(); return !!S._dayLocks[String(di)]; }

function _lockToggleHtml(kind, label) {
  const locked = isTripLocked(kind);
  const safe = String(label || kind).replace(/'/g, "\\'");
  return `<button type="button" class="lock-btn booking-lock${locked ? " locked" : ""}" data-lock-kind="${kind}" aria-pressed="${locked}" aria-label="${locked ? "Unlock" : "Lock"} ${esc(label || kind)}" title="${locked ? "Locked — changes must preserve it" : "Lock to protect from changes"}" onclick="toggleTripLock('${kind}', event)">${locked ? _LOCK_SVG : _UNLOCK_SVG}<span>${locked ? "Protected" : "Lock"}</span></button>`;
}

function _itineraryLockTarget(di, ii) {
  const day = S.itinerary && S.itinerary.days && S.itinerary.days[di];
  return day && day.items ? day.items[ii] : null;
}

function toggleTripLock(kind, ev) {
  if (ev) ev.stopPropagation();
  ensureTripLocks();
  if (kind === 'flight' && (S.selectedFlight == null || !S.flights || !S.flights[S.selectedFlight])) { showToast('No flight selected to lock.', 'error'); return; }
  if (kind === 'hotel' && (S.selectedHotel == null || !S.hotels || !S.hotels[S.selectedHotel])) { showToast('No hotel selected to lock.', 'error'); return; }
  if (kind === 'car' && (S.selectedCar == null || S.selectedCar < 0 || !S.carRentals || !S.carRentals[S.selectedCar])) { showToast('No car selected to lock.', 'error'); return; }
  S._locks[kind] = !S._locks[kind];
  const label = kind === 'flight' ? 'Flight' : kind === 'hotel' ? 'Hotel' : 'Car rental';
  showToast(`${label} ${S._locks[kind] ? 'locked — future changes must preserve it' : 'unlocked'}`);
  render();
  syncCurrentTripToBackend(`${label} ${S._locks[kind] ? 'locked' : 'unlocked'}`);
}

function toggleItemLock(di, ii, ev) {
  if (ev) ev.stopPropagation();
  const item = _itineraryLockTarget(di, ii);
  if (!item) return;
  item.locked = !item.locked;
  showToast(`${item.activity} ${item.locked ? 'locked' : 'unlocked'}`);
  render();
  syncCurrentTripToBackend(`${item.activity} ${item.locked ? 'locked' : 'unlocked'}`);
}

function toggleDayLock(di, ev) {
  if (ev) ev.stopPropagation();
  ensureTripLocks();
  S._dayLocks[String(di)] = !S._dayLocks[String(di)];
  const day = S.itinerary && S.itinerary.days && S.itinerary.days[di];
  showToast(`Day ${day ? day.day : di + 1} ${S._dayLocks[String(di)] ? 'locked' : 'unlocked'}`);
  render();
  syncCurrentTripToBackend(`Day ${di + 1} ${S._dayLocks[String(di)] ? 'locked' : 'unlocked'}`);
}

function openEditItem(di, ii, ev) {
  if (ev) ev.stopPropagation();
  const item = _itineraryLockTarget(di, ii);
  if (!item) return;
  if (item.locked) { showToast('Unlock this item before editing.', 'error'); return; }
  if (isDayLocked(di)) { showToast('Unlock this day before editing.', 'error'); return; }
  S._editItemRef = { di, ii };
  const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val == null ? "" : val; };
  set('editItemActivity', item.activity || '');
  set('editItemTime', item.time || '09:00');
  set('editItemLocation', item.location || '');
  set('editItemCost', item.cost == null ? '' : item.cost);
  set('editItemNotes', item.notes || '');
  openModal('editItemModal');
}

function saveEditItem() {
  const ref = S._editItemRef;
  if (!ref) return;
  const item = _itineraryLockTarget(ref.di, ref.ii);
  if (!item) { closeModal('editItemModal'); return; }
  const val = id => { const el = document.getElementById(id); return el ? el.value.trim() : ""; };
  const time = val('editItemTime') || item.time;
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) { showToast('Time must be HH:MM (e.g. 09:30).', 'error'); return; }
  const activity = val('editItemActivity');
  if (!activity) { showToast('Activity name is required.', 'error'); return; }
  const cost = parseFloat(val('editItemCost') || '0');
  if (!Number.isFinite(cost) || cost < 0) { showToast('Cost must be a positive number.', 'error'); return; }
  const changed = item.activity !== activity || item.time !== time || (item.location || '') !== val('editItemLocation') || Number(item.cost || 0) !== cost || (item.notes || '') !== val('editItemNotes');
  if (!changed) { closeModal('editItemModal'); return; }
  item.activity = activity;
  item.time = time;
  item.location = val('editItemLocation');
  item.cost = Math.round(cost * 100) / 100;
  item.notes = val('editItemNotes');
  closeModal('editItemModal');
  showToast(`Updated ${activity}`);
  render();
  syncCurrentTripToBackend(`Edited ${activity}`);
}

const _EDIT_TOOL_IDS = ['change', 'check', 'styles', 'arena', 'multicity', 'bookings', 'today', 'spending', 'offline'];
const _EDIT_TOOL_FOCUS = { change: 'replanInput', check: 'reviewRunBtn', styles: '', arena: 'arenaRunBtn', multicity: 'mcOrigin', bookings: 'bookingInboxOpen', today: 'todayOpenBtn', spending: 'spendQuickInput', offline: 'calPaste' };
function _editToolId(v) { return _EDIT_TOOL_IDS.includes(v) ? v : 'change'; }
function setEditTool(tool, opts) {
  const next = _editToolId(tool);
  S._workToolOpen = true;
  if (next !== 'arena' && typeof window.arenaCancelIfRunning === 'function') window.arenaCancelIfRunning();
  S._editTool = next;
  if (S._summaryView !== 'manage' || !document.getElementById('summaryTools')) {
    S._summaryView = 'manage';
    S._summaryToolsOpen = true;
    render();
  } else {
    document.querySelectorAll('.summary-tool-btn[data-edit-tool]').forEach(btn => {
      const on = btn.dataset.editTool === next;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const host = document.getElementById('editPanelHost');
    if (host && typeof window.renderEditPanelHtml === 'function') {
      host.innerHTML = `<section class="edit-panel active" data-edit-panel="${next}">${window.renderEditPanelHtml(next)}</section>`;
      if (typeof translateDom === 'function') translateDom(host);
    }
    if (typeof window._syncWorkRailAccordion === 'function') window._syncWorkRailAccordion();
    if (next === 'insights' && typeof window.loadInsightsInline === 'function') window.loadInsightsInline();
  }
  if (typeof window._syncWorkRailAccordion === 'function') window._syncWorkRailAccordion();
  const o = opts || {};
  if (o.focus) {
    setTimeout(() => {
      let el = document.getElementById(_EDIT_TOOL_FOCUS[next]);
      if (!el || el.closest('[hidden]')) {
        const panel = document.querySelector(`[data-edit-panel="${next}"]`);
        el = panel ? panel.querySelector('.review-title, .replan-title') : null;
        if (el && !el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
      }
      if (el && typeof el.focus === 'function') el.focus({ preventScroll: true });
      const panelHost = document.getElementById('editPanelHost');
      if (panelHost && typeof panelHost.scrollIntoView === 'function') {
        const r = panelHost.getBoundingClientRect();
        const topLimit = window.matchMedia('(max-width:820px)').matches ? 8 : 76;
        if (r.top < topLimit || r.top > window.innerHeight * 0.6) {
          panelHost.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
    }, 70);
  }
}
function openEditTool(tool) {
  S._summaryView = 'manage';
  S._workToolOpen = true;
  S._editTool = _editToolId(tool);
  setEditTool(S._editTool, { focus: true });
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
function closeEditTool() {
  S._workToolOpen = false;
  S._summaryView = 'manage';
  render();
  window.scrollTo({ top: 0, behavior: 'smooth' });
  setTimeout(() => {
    const el = document.querySelector('.work-hub-row');
    if (el && typeof el.focus === 'function') el.focus({ preventScroll: true });
  }, 60);
}
if (typeof window !== "undefined") { window.openEditTool = openEditTool; window.closeEditTool = closeEditTool; }
function setSummaryView(view) {
  const next = view === 'manage' ? 'manage' : 'overview';
  if (typeof window.arenaCancelIfRunning === 'function') window.arenaCancelIfRunning();
  S._summaryView = next;
  S._workToolOpen = false;
  S._summaryToolsOpen = next === 'manage';
  if (next === 'manage') S._editTool = _editToolId(S._editTool);
  render();
  window.scrollTo({ top: 0, behavior: 'smooth' });
  setTimeout(() => {
    const target = document.getElementById(next === 'manage' ? 'summaryManageTitle' : 'tripModeView');
    if (target && typeof target.focus === 'function') target.focus({ preventScroll: true });
  }, 60);
}
function openManageTrip() {
  S.phase = 9;
  S.maxPhase = Math.max(S.maxPhase || 0, 9);
  S.editingFromSummary = false;
  S._summaryView = 'manage';
  S._workToolOpen = false;
  S._summaryToolsOpen = true;
  S._editTool = _editToolId(S._editTool);
  S.error = ""; S.info = "";
  render();
  window.scrollTo({ top: 0, behavior: 'smooth' });
  setTimeout(() => {
    const el = document.getElementById('summaryManageTitle');
    if (el && typeof el.focus === 'function') el.focus({ preventScroll: true });
  }, 60);
}
function openSummaryTools(tool) {
  const map = { replan: 'change', review: 'check', arena: 'arena', tools: 'offline', bookings: 'bookings', today: 'today', spending: 'spending', spend: 'spending', multicity: 'multicity', offline: 'offline' };
  const next = map[tool] || 'change';
  S._summaryView = 'manage';
  S._summaryToolsOpen = true;
  S._workToolOpen = true;
  S._editTool = next;
  if (!document.getElementById('summaryTools')) render();
  else setEditTool(next);
  setTimeout(() => {
    const el = document.getElementById(_EDIT_TOOL_FOCUS[next]);
    if (el) el.focus({ preventScroll: true });
  }, 80);
}
function closeSummaryTools() {
  setSummaryView('overview');
}

async function _refreshRichLegacyView() {
  if (typeof S === "undefined" || !S._richDemo || !S._serverTripId || !window.TripLibrary) return false;
  try {
    const res = await window.TripLibrary.api(`/trips/${S._serverTripId}`);
    const trip = res && res.trip;
    if (!trip || !trip.legacySnapshot) return false;
    const snap = typeof _restoreSnapshot === "function" ? _restoreSnapshot(trip.legacySnapshot) : trip.legacySnapshot;
    Object.assign(S, snap);
    S._serverTripId = trip.id;
    S._serverRevisionSeq = trip.revisionSeq || S._serverRevisionSeq;
    if(window.TripStore){
      if(typeof TripStore.syncInputFromLegacy==="function") TripStore.syncInputFromLegacy();
      if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
      if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
    }
    return true;
  } catch (_) { return false; }
}
window._refreshRichLegacyView = _refreshRichLegacyView;

async function syncCurrentTripToBackend(label) {
  if (!window.TripLibrary || typeof S === "undefined") return;
  // Rich demo trips are updated through the real backend engines (Patch Engine,
  // Review fixes, Booking Inbox, Scenario apply...) and refreshed from the server.
  // Never overwrite the canonical rich state with a legacy-derived reconstruction.
  if (S._richDemo) return;
  try {
    const state = window.TripLibrary.canonicalStateFromLegacy(S._serverTripId || null);
    let res;
    if (S._serverTripId) {
      try {
        res = await window.TripLibrary.api(`/trips/${S._serverTripId}`, {
          method: "PUT",
          body: JSON.stringify({ state, baseRevisionSeq: S._serverRevisionSeq, label: label || "Plan updated", source: "manual" }),
        });
      } catch (err) {
        if (err.code !== "stale_revision" && err.code !== "not_found") throw err;
        res = await window.TripLibrary.api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
        S._serverTripId = res.trip.id;
      }
    } else {
      res = await window.TripLibrary.api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
      S._serverTripId = res.trip.id;
    }
    S._serverRevisionSeq = res.trip ? (res.trip.revisionSeq || res.revision?.seq || null) : res.revisionSeq || S._serverRevisionSeq;
    if (res.revision && res.revision.seq) S._serverRevisionSeq = res.revision.seq;
  } catch (_) {
    // offline/local-only mode: revision stays in the browser snapshot
  }
}

function _fmtRevTime(ts) {
  try { return new Date(ts).toLocaleString(); } catch (_) { return ts || ""; }
}

async function showHistoryModal() {
  openModal('historyModal');
  const el = document.getElementById('historyContent');
  if (el) el.innerHTML = '<div class="muted" style="padding:18px 4px">Loading history…</div>';
  if (!window.TripLibrary || !S._serverTripId) {
    if (el) el.innerHTML = `<div class="empty-state" style="padding:28px 14px">
      <div class="empty-icon">${_HIST_SVG}</div>
      <div class="empty-title">No saved history yet</div>
      <div class="muted" style="font-size:13px">Choose <strong>Save Trip</strong> to store this trip in the local library. Every edit, save and plan change then gets an undoable revision.</div>
    </div>`;
    return;
  }
  try {
    const revs = await window.TripLibrary.fetchRevisions(S._serverTripId);
    if (!el) return;
    if (!revs.length) { el.innerHTML = '<div class="muted" style="padding:18px 4px">No revisions stored yet.</div>'; return; }
    el.innerHTML = `
      <div class="history-head">
        <div class="muted" style="font-size:13px">${revs.length} revision${revs.length === 1 ? '' : 's'} · latest first</div>
        <button type="button" class="btn small primary" id="undoLastBtn" onclick="undoLastTripRevision()" ${revs.length < 2 ? 'disabled' : ''}>${icon("refresh")} Undo last change</button>
      </div>
      <div class="history-list">
        ${revs.map((r, i) => `<div class="history-row${i === 0 ? ' current' : ''}" data-rev-id="${esc(r.id)}" data-rev-seq="${r.seq}">
          <div class="history-seq">#${r.seq}</div>
          <div class="history-main">
            <div class="history-label">${esc(r.label || 'Revision')}${i === 0 ? ' <span class="badge">Current</span>' : ''}</div>
            <div class="history-meta">${esc(r.source || 'manual')} · ${esc(_fmtRevTime(r.createdAt))}</div>
          </div>
          ${i === 0 ? '' : `<button type="button" class="btn small history-restore" onclick="restoreTripRevision('${esc(r.id)}')">Restore</button>`}
        </div>`).join('')}
      </div>`;
  } catch (e) {
    if (el) el.innerHTML = `<div class="empty-state" style="padding:28px 14px"><div class="empty-title">Could not load history</div><div class="muted" style="font-size:13px">${esc(e.message || 'Local library unavailable')}</div></div>`;
  }
}

function closeHistoryModal() { closeModal('historyModal'); }

async function undoLastTripRevision() {
  if (!window.TripLibrary || !S._serverTripId) return;
  try {
    const res = await window.TripLibrary.undoServerTrip(S._serverTripId);
    const ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
    if (!ok) throw new Error("Trip has no legacy snapshot to restore");
    closeHistoryModal();
    render();
    showToast('Undid last change');
  } catch (e) { showToast(e.message || 'Could not undo', 'error'); }
}

async function restoreTripRevision(revisionId) {
  if (!window.TripLibrary || !S._serverTripId) return;
  try {
    const res = await window.TripLibrary.restoreRevision(S._serverTripId, revisionId);
    const ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
    if (!ok) throw new Error("Trip has no legacy snapshot to restore");
    closeHistoryModal();
    render();
    showToast('Revision restored');
  } catch (e) { showToast(e.message || 'Could not restore revision', 'error'); }
}

function closeEditItemModal() { closeModal('editItemModal'); S._editItemRef = null; }
