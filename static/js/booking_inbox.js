/* ── S3 Booking Inbox: paste/load confirmation, parse, conflicts, reconcile ── */
(function () {
  function ui() {
    if (!S._bookingUI) S._bookingUI = { text: "", filename: "", document: null, booking: null, conflicts: [], proposedPatch: null, redactions: 0, applied: null, error: null, busy: false };
    return S._bookingUI;
  }
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  function renderBookingInboxCard() {
    return `<div class="card booking-inbox-bar" id="bookingInboxBar" data-testid="booking-inbox-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">Booking Inbox</div>
          <div class="muted review-sub">Paste or load a hotel/flight confirmation — TripWise parses it, flags mismatches and reconciles the plan.</div>
        </div>
        <button type="button" class="btn small" id="bookingInboxOpen" onclick="openBookingInbox()">Open Booking Inbox</button>
      </div>
    </div>`;
  }

  function openBookingInbox() {
    const u = ui();
    const ta = document.getElementById('bookingPaste');
    if (ta && !ta.value) ta.value = u.text || '';
    openModal('bookingInboxModal');
    _refreshBooking();
  }
  function closeBookingInboxModal() { closeModal('bookingInboxModal'); }

  function _bufferToBase64(buf) {
    let binary = '';
    const bytes = new Uint8Array(buf);
    const chunk = 0x8000;
    for (let i = 0; i < bytes.length; i += chunk) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    return btoa(binary);
  }

  async function _parseBinaryDocument(contentBase64, filename) {
    const u = ui();
    let tripId;
    try { tripId = await window._tripEnsureBackend(); }
    catch (e) { u.busy = false; u.error = { message: e.message || 'Local library unavailable' }; _refreshBooking(); return; }
    u.busy = 'parse'; u.error = null; u.applied = null; _refreshBooking();
    try {
      const docRes = await window.TripLibrary.api(`/trips/${tripId}/documents`, {
        method: 'POST', body: JSON.stringify({ contentBase64, filename }),
      });
      u.document = docRes.document;
      u.redactions = docRes.redactions || 0;
      u.filename = filename;
      u.text = (docRes.document && docRes.document.textExcerpt) || '';
      const ta = document.getElementById('bookingPaste');
      if (ta) ta.value = '';
      u.booking = docRes.booking;
      const rec = await window.TripLibrary.api(`/trips/${tripId}/bookings/reconcile`, {
        method: 'POST', body: JSON.stringify({ booking: docRes.booking }),
      });
      u.booking = rec.booking || docRes.booking;
      u.conflicts = rec.conflicts || [];
      u.proposedPatch = rec.proposedPatch || null;
      u.busy = false;
      _refreshBooking();
    } catch (e) {
      u.busy = false;
      u.booking = null; u.conflicts = []; u.proposedPatch = null;
      u.error = { message: (e && e.message) || 'Could not parse confirmation' };
      _refreshBooking();
    }
  }

  function loadBookingFile(input) {
    const file = input && input.files && input.files[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) { showToast('File is larger than 5 MB.', 'error'); return; }
    const filename = file.name || 'confirmation.txt';
    const isBinary = /\.(pdf|eml|png|jpe?g)$/i.test(filename);
    const reader = new FileReader();
    if (isBinary) {
      const u = ui();
      u.busy = 'parse'; u.error = null; u.applied = null; u.filename = filename; _refreshBooking();
      reader.onload = () => { _parseBinaryDocument(_bufferToBase64(reader.result), filename); };
      reader.onerror = () => { const uu = ui(); uu.busy = false; uu.error = { message: 'Could not read file' }; _refreshBooking(); };
      reader.readAsArrayBuffer(file);
      return;
    }
    reader.onload = () => {
      const u = ui();
      u.text = String(reader.result || '');
      u.filename = filename;
      const ta = document.getElementById('bookingPaste');
      if (ta) ta.value = u.text;
      _refreshBooking();
    };
    reader.readAsText(file);
  }

  function _bookingStatusHtml() {
    const u = ui();
    if (u.busy) {
      const busyText = u.busy === 'apply'
        ? 'Reconciling booking with the plan…'
        : (/\.(png|jpe?g|pdf)$/i.test(u.filename || '')
          ? 'Reading text from scan/photo (OCR) and parsing confirmation…'
          : 'Parsing confirmation and checking conflicts…');
      return `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> ${_esc(busyText)}</div></div>`;
    }
    if (u.error) return `<div class="review-result conflict" role="alert" data-testid="booking-error">
      <div class="review-result-title">Could not parse this confirmation</div>
      <div class="review-result-text">${_esc(u.error.message || 'Try a hotel or flight confirmation with confirmation code, dates and total.')}</div>
    </div>`;
    if (u.applied) {
      return `<div class="review-result applied" data-testid="booking-applied" role="status">
        <div class="review-result-title">Booking confirmed · ${_esc(u.applied.confirmation || '')}</div>
        <div class="review-result-text">${_esc(u.applied.provider || '')} (${_esc(u.applied.type || '')}) reconciled with the plan${u.applied.conflicts && u.applied.conflicts.length ? ` · ${plural(u.applied.conflicts.length, 'mismatch', 'mismatches')} applied` : ' · no conflicts'}.</div>
        <div class="replan-actions">
          <button type="button" class="btn small" id="bookingUndo" onclick="undoBookingInbox()">Undo</button>
        </div>
      </div>`;
    }
    const b = u.booking;
    if (!b) return '';
    const conflicts = u.conflicts || [];
    const conflictHtml = conflicts.length
      ? `<div class="booking-conflicts" data-testid="booking-conflicts">${conflicts.map(c => `<div class="booking-conflict-row sev-${_esc(c.severity || 'warning')}">
          <span class="booking-conflict-type">${_esc(c.type || c.conflictId)}</span>
          <span>${_esc(c.message || '')}</span>
        </div>`).join('')}</div>`
      : `<div class="booking-match">Matches your plan — no conflicts found.</div>`;
    return `<div class="booking-parsed" data-testid="booking-parsed">
      <div class="booking-parsed-head">
        <strong>Parsed ${_esc(b.type)} booking</strong>
        <span class="booking-redact-badge">Payment details removed (${u.redactions || 0})</span>
      </div>
      <div class="booking-fields">
        <label>Provider<input value="${_esc(b.provider || '')}" oninput="updateBookingField('provider', this.value)"></label>
        <label>Confirmation<input value="${_esc(b.confirmation || '')}" oninput="updateBookingField('confirmation', this.value)"></label>
        <label>Check-in<input type="date" value="${_esc(b.checkIn || '')}" oninput="updateBookingField('checkIn', this.value)"></label>
        <label>Check-out<input type="date" value="${_esc(b.checkOut || '')}" oninput="updateBookingField('checkOut', this.value)"></label>
        <label>Total (${_esc(b.currency || 'USD')})<input type="number" min="0" step="0.01" value="${_esc(b.price != null ? b.price : '')}" oninput="updateBookingField('price', this.value)"></label>
      </div>
      ${(b.contact || b.phone || b.email || b.url || b.address) ? `<div class="booking-match booking-contact-line">Contact saved: ${_esc([b.contact, b.phone, b.email, b.url, b.address].filter(Boolean).join(' · '))}</div>` : ''}
      ${conflictHtml}
      <div class="replan-actions">
        <button type="button" class="btn small primary" id="bookingReconcile" onclick="applyBookingInbox()">${conflicts.length ? 'Reconcile booking' : 'Mark as confirmed'}</button>
        <button type="button" class="btn small" onclick="resetBookingInbox()">Clear</button>
      </div>
    </div>`;
  }

  function _refreshBooking() {
    const el = document.getElementById('bookingStatus');
    if (el) { el.innerHTML = _bookingStatusHtml(); if (typeof translateDom === "function") translateDom(el); }
  }

  function updateBookingField(field, value) {
    const u = ui();
    if (!u.booking) return;
    if (field === 'price') u.booking.price = Math.max(0, parseFloat(value || '0') || 0);
    else u.booking[field] = value;
  }

  function resetBookingInbox() {
    S._bookingUI = { text: "", filename: "", document: null, booking: null, conflicts: [], proposedPatch: null, redactions: 0, applied: null, error: null, busy: false };
    const ta = document.getElementById('bookingPaste');
    if (ta) ta.value = '';
    _refreshBooking();
  }

  async function parseBookingInbox() {
    const u = ui();
    if (u.busy) return;
    const ta = document.getElementById('bookingPaste');
    const text = (ta ? ta.value : u.text || '').trim();
    if (!text) { showToast('Paste a confirmation or load a text file first.', 'error'); return; }
    u.text = text; u.error = null; u.applied = null; u.busy = 'parse'; _refreshBooking();
    let tripId;
    try { tripId = await window._tripEnsureBackend(); }
    catch (e) { u.busy = false; u.error = { message: e.message || 'Local library unavailable' }; _refreshBooking(); return; }
    try {
      const docRes = await window.TripLibrary.api(`/trips/${tripId}/documents`, {
        method: 'POST', body: JSON.stringify({ text, filename: u.filename || 'confirmation.txt' }),
      });
      u.document = docRes.document;
      u.redactions = docRes.redactions || 0;
      u.booking = docRes.booking;
      const rec = await window.TripLibrary.api(`/trips/${tripId}/bookings/reconcile`, {
        method: 'POST', body: JSON.stringify({ booking: docRes.booking }),
      });
      u.booking = rec.booking || docRes.booking;
      u.conflicts = rec.conflicts || [];
      u.proposedPatch = rec.proposedPatch || null;
      u.busy = false;
      _refreshBooking();
    } catch (e) {
      u.busy = false;
      u.booking = null; u.conflicts = []; u.proposedPatch = null;
      u.error = { message: (e && e.message) || 'Could not parse confirmation' };
      _refreshBooking();
    }
  }

  async function applyBookingInbox() {
    const u = ui();
    if (u.busy || !u.booking || !S._serverTripId) return;
    u.busy = 'apply'; u.error = null; _refreshBooking();
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      const patchOps = (u.proposedPatch && u.proposedPatch.ops) || [];
      if (patchOps.length) window._applyOpsToLegacy(patchOps);
      if (u.booking.type === 'hotel' && S.selectedHotel != null && S.hotels && S.hotels[S.selectedHotel]) {
        S.hotels[S.selectedHotel].confirmedCode = u.booking.confirmation;
      } else if (u.booking.type === 'flight' && S.selectedFlight != null && S.flights && S.flights[S.selectedFlight]) {
        S.flights[S.selectedFlight].confirmedCode = u.booking.confirmation;
      }
      window._updateSavedSnapshot();
      const legacySnapshot = _compactSnapshot();
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/bookings/apply`, {
        method: 'POST',
        body: JSON.stringify({
          booking: u.booking, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot,
        }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      window._updateSavedSnapshot();
      u.busy = false;
      u.applied = { confirmation: u.booking.confirmation, provider: u.booking.provider, type: u.booking.type, conflicts: res.conflicts || u.conflicts || [] };
      u.backup = backupS;
      showToast(`Booking confirmed · ${u.booking.confirmation}`);
      _refreshBooking();
      render();
      openBookingInbox();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      u.busy = false;
      u.error = { message: (e && e.message) || 'Could not reconcile booking' };
      _refreshBooking();
    }
  }

  async function undoBookingInbox() {
    const u = ui();
    if (!S._serverTripId || !window.TripLibrary) return;
    try {
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/undo`, { method: 'POST', body: JSON.stringify({}) });
      S._serverRevisionSeq = (res.revision && res.revision.seq) || S._serverRevisionSeq;
      let ok = window._refreshRichLegacyView ? await window._refreshRichLegacyView() : false;
      if (!ok) ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
      if (!ok && u.backup) Object.assign(S, u.backup);
      window._updateSavedSnapshot();
      u.applied = null; u.booking = null; u.conflicts = []; u.proposedPatch = null;
      showToast('Booking reconciliation undone');
      render();
    } catch (e) { showToast(e.message || 'Could not undo', 'error'); }
  }

  window.renderBookingInboxCard = renderBookingInboxCard;
  window.openBookingInbox = openBookingInbox;
  window.closeBookingInboxModal = closeBookingInboxModal;
  window.loadBookingFile = loadBookingFile;
  window.parseBookingInbox = parseBookingInbox;
  window.updateBookingField = updateBookingField;
  window.applyBookingInbox = applyBookingInbox;
  window.undoBookingInbox = undoBookingInbox;
  window.resetBookingInbox = resetBookingInbox;
})();
