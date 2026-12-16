/* ── S4 Today / Live Companion + day re-plan + Trip Watch alerts ──── */
(function () {
  function ui() {
    if (!S._liveUI) S._liveUI = { open: false, day: 1, time: "09:30", tab: 'today', today: null, watch: null, flightStatus: null, flightStatusLiveMessage: '', events: [], notifications: [], channels: null, proposal: null, error: null, busy: false, applied: null, noteSaved: '' };
    return S._liveUI;
  }
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k,d){ return typeof i18nT === "function" ? i18nT(k,d) : d; }
  function _u(s){ return typeof uiText === "function" ? uiText(s) : s; }

  function renderLiveTripCard() {
    setTimeout(() => {
      if (!document.getElementById('todayInlineContent')) return;
      const u = ui();
      if ((u.tab || 'today') === 'testday') {
        if (typeof window.ensureTestDayInline === 'function') window.ensureTestDayInline();
        return;
      }
      if (u.today) _renderTodayContent();
      else if (!u.loading) openTodayInline(false);
    }, 0);
    const tab = ui().tab === 'testday' ? 'testday' : 'today';
    const tabBtn = (id, label) => `<button type="button" class="insight-tab${tab === id ? ' active' : ''}" role="tab" aria-selected="${tab === id ? 'true' : 'false'}" data-today-tab="${id}" onclick="todaySetTab('${id}')">${_esc(label)}</button>`;
    return `<div class="card live-trip-bar" id="liveTripBar" data-testid="live-trip-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${_esc(_t("today.cardTitle","Today & alerts"))}</div>
          <div class="muted review-sub">${_esc(_t("today.cardSub","Day-of view, disruption re-planning (rain, delay, less walking) and recovery alerts with a preview-time control."))}</div>
        </div>
        <button type="button" class="btn small" id="todayOpenBtn" onclick="openTodayInline(true)" ${tab === 'testday' ? 'hidden' : ''}>${_esc(_t("today.refresh","Refresh Today"))}</button>
      </div>
      <div class="insight-tabs today-tabs" role="tablist" aria-label="${_esc(_t("today.tabsLabel","Today sections"))}">
        ${tabBtn('today', _t("today.tabToday","Today"))}
        ${tabBtn('testday', _t("insights.tabDay","Test a day"))}
      </div>
      <div id="todayInlineContent" class="today-inline" data-testid="today-inline" ${tab === 'testday' ? 'hidden' : ''}></div>
      <div id="testDayInlineContent" class="testday-inline" data-testid="testday-inline" ${tab === 'today' ? 'hidden' : ''}></div>
    </div>`;
  }

  function todaySetTab(id) {
    const u = ui();
    const next = id === 'testday' ? 'testday' : 'today';
    u.tab = next;
    const todayEl = document.getElementById('todayInlineContent');
    const testEl = document.getElementById('testDayInlineContent');
    if (todayEl) todayEl.hidden = next === 'testday';
    if (testEl) testEl.hidden = next !== 'testday';
    const refresh = document.getElementById('todayOpenBtn');
    if (refresh) refresh.hidden = next === 'testday';
    document.querySelectorAll('[data-today-tab]').forEach(b => {
      const on = b.dataset.todayTab === next;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    if (next === 'testday') {
      if (typeof window.ensureTestDayInline === 'function') window.ensureTestDayInline();
    } else if (!u.today && !u.loading) {
      openTodayInline(false);
    }
  }

  function closeTodayModal() { closeModal('todayModal'); S._liveUI.open = false; }

  async function openTodayModal() {
    const u = ui();
    u.open = true;
    u.applied = null; u.error = null; u.proposal = null; u.noteSaved = '';
    openModal('todayModal');
    await loadLiveModal();
  }

  async function openTodayInline(force) {
    const u = ui();
    if (u.loading) return;
    u.open = true;
    if (force) { u.applied = null; u.error = null; u.proposal = null; u.noteSaved = ''; }
    await loadLiveModal();
  }

  async function loadLiveModal() {
    const u = ui();
    if (u.loading) return;
    u.loading = true;
    const el = document.getElementById('todayInlineContent') || document.getElementById('todayContent');
    if (el) el.innerHTML = '<div class="muted" style="padding:18px 4px">Loading today view…</div>';
    try {
      const tripId = await window._tripEnsureBackend();
      const q = `?demoDay=${u.day}&demoTime=${encodeURIComponent(u.time)}`;
      if (S._serverTripId && S.itinerary && !S._richDemo && typeof syncCurrentTripToBackend === "function") {
        await syncCurrentTripToBackend("Synced current trip for Today");
      }
      const loadAll = () => Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/today${q}`),
        window.TripLibrary.api(`/trips/${tripId}/watch`),
        window.TripLibrary.api(`/trips/${tripId}/flight-status`).catch(() => null),
        window.TripLibrary.api(`/trips/${tripId}/events`),
        window.TripLibrary.api(`/trips/${tripId}/notifications`).catch(() => ({ notifications: [], channels: null })),
      ]);
      let today, watch, flightStatus, eventsRes, notifRes;
      try {
        [today, watch, flightStatus, eventsRes, notifRes] = await loadAll();
      } catch (e) {
        const msg = String((e && (e.message || e.code)) || "");
        // A draft saved earlier from the Assistant rail may predate the finished itinerary.
        if (!S._richDemo && S.itinerary && typeof syncCurrentTripToBackend === "function" && /itinerary|invalid_schema|no itinerary/i.test(msg)) {
          await syncCurrentTripToBackend("Synced current trip for Today");
          [today, watch, flightStatus, eventsRes, notifRes] = await loadAll();
        } else {
          throw e;
        }
      }
      u.today = today; u.watch = watch; u.flightStatus = flightStatus; u.events = (eventsRes && eventsRes.events) || [];
      u.notifications = (notifRes && notifRes.notifications) || [];
      u.channels = (notifRes && notifRes.channels) || null;
      u.error = null;
      u.loading = false;
      _renderTodayContent();
    } catch (e) {
      u.error = { message: e.message || 'Could not load Today view' };
      u.loading = false;
      _renderTodayContent();
    }
  }

  async function todaySetDay(di) {
    const u = ui();
    u.day = Math.max(0, di);
    await loadLiveModal();
  }

  async function todaySetTime(val) {
    const u = ui();
    u.time = val || "09:30";
    await loadLiveModal();
  }

  function _statusChip(s) {
    const labels = { done: _u("Done"), now: _u("Now"), upcoming: _u("Upcoming") };
    return `<span class="today-status status-${_esc(s)}">${_esc(labels[s] || s)}</span>`;
  }

  function _todayHtml() {
    const u = ui();
    const t = u.today;
    if (!t) return '';
    const dayCount = Math.max(1, (S.itinerary && S.itinerary.days ? S.itinerary.days.length : 1));
    const dayChips = Array.from({ length: dayCount }, (_, i) => `<button type="button" class="pill today-day-chip${u.day === i ? ' selected' : ''}" onclick="todaySetDay(${i})">${_esc(_u("Day"))} ${i + 1}</button>`).join('');
    const next = t.next;
    const items = (t.items || []).map(it => `<div class="today-item status-${_esc(it.status)}" data-today-item="${_esc(it.id)}">
      <div class="today-time">${_esc(it.time)}</div>
      <div class="today-main">
        <div class="today-activity">${_esc(it.activity)}${it.locked ? ` <span class="today-lock" title="${_esc(_u("Protected (booked)"))}">${_esc(_u("Protected (booked)"))}</span>` : ''}</div>
        <div class="muted today-meta">${_esc(it.location || '')}${it.cost > 0 ? ` · ${_esc(typeof fmtMoney === 'function' ? fmtMoney(it.cost) : ('$' + it.cost))}` : ''}</div>
      </div>
      ${_statusChip(it.status)}
    </div>`).join('');
    const reviews = (t.bookingCodes || []).map(b => `<div class="today-code"><span>${_esc(b.type)}</span><strong>${_esc(b.confirmation)}</strong></div>`).join('');
    return `<div class="today-head">
        <div>
          <div class="today-title">${_esc(_u("Day"))} ${t.dayNumber}: ${_esc(t.dayTitle)}</div>
          <div class="muted today-sub">${_esc(t.dateLocal || '')} · ${_esc(t.nowLocal)} local · ${_esc(t.destination || '')}</div>
        </div>
        <div class="today-clock-controls">
          ${t.demoClock ? `<span class="today-demo-badge" title="${_esc(_u("Preview time (not real)"))}">${_esc(_u("Preview time (not real)"))}</span>` : ''}
          <label class="today-time-label">${_esc(_u("Time"))} <input type="time" value="${_esc(u.time)}" onchange="todaySetTime(this.value)"></label>
        </div>
      </div>
      <div class="today-day-chips">${dayChips}</div>
      <div class="today-now-next">
        <div class="today-next-card" data-testid="today-next">
          <div class="muted today-next-label">${next ? (next.status === 'now' ? _esc(_u("Now")) : _esc(_u("Next"))) : _esc(_u("Next"))}</div>
          <div class="today-next-title">${_esc(next ? next.activity : _u("No more activities today"))}</div>
          <div class="muted today-meta">${next ? `${_esc(next.time)}${next.location ? ' · ' + _esc(next.location) : ''}` : ''}</div>
        </div>
        <div class="today-budget">
          <div class="muted today-next-label">${_esc(_u("Remaining budget"))}</div>
          <div class="today-budget-value${Number(t.remainingBudget) < 0 ? ' is-over' : ''}">${_esc(typeof fmtMoney === 'function' ? fmtMoney(t.remainingBudget) : ('$' + t.remainingBudget))}</div>
          <div class="muted today-meta">${_esc(_u("All-in"))} ${_esc(typeof fmtMoney === 'function' ? fmtMoney(t.allIn) : ('$' + t.allIn))} ${_esc(_u("of"))} ${_esc(typeof fmtMoney === 'function' ? fmtMoney(t.budgetTotal) : ('$' + t.budgetTotal))}</div>
        </div>
      </div>
      ${reviews ? `<div class="today-codes">${reviews}</div>` : ''}
      <div class="today-items">${items}</div>
      ${_todayLegsHtml(t)}`;
  }

  function _todayLegsHtml(t) {
    const lp = (t && t.legs) || {};
    const legs = lp.legs || [];
    if (!legs.length) return '';
    const rows = legs.map(l => `<div class="today-leg" data-testid="today-leg">
      <span class="today-leg-route">${_esc(l.fromName || _u('Stop'))} → ${_esc(l.toName || _u('Next stop'))}</span>
      <span class="muted today-meta">${_esc(typeof formatDistanceKm === 'function' ? formatDistanceKm(l.distanceKm) : ((l.distanceKm || 0) + ' km'))} · ~${Math.round(Number(l.minutes) || 0)} ${_esc(_u("min"))} · ${_esc(_u(l.mode || ''))}</span>
      <span class="today-alert-badge" title="${_esc(l.sourceLabel || '')}">${l.sourceType === 'live' ? _esc(_t("today.live","Live")) : _esc(_t("today.estimate","Estimate"))}</span>
    </div>`).join('');
    const summary = lp.liveCount
      ? `${lp.liveCount} ${_t("today.live","Live").toLowerCase()} · ${lp.estimateCount} ${_t("today.estimate","Estimate").toLowerCase()}`
      : _esc(_t("today.estimatesOnly","Estimates only — not live traffic or schedules"));
    return `<div class="today-legs" data-testid="today-legs" style="margin:8px 0;padding:8px;border:1px solid var(--border);border-radius:10px">
      <div class="today-watch-head"><div><strong>${_esc(_t("today.gettingAround","Getting around today"))}</strong><div class="muted today-meta">${_esc(summary)}${lp.mode ? ` · ${_esc(_u("Mode"))}: ${_esc(_u(lp.mode))}` : ''}</div></div></div>
      <div class="today-leg-list">${rows}</div>
      <div class="muted today-meta">${_esc(_u("Total"))} ~${_esc(Math.round(Number(lp.totalMinutes) || 0))} ${_esc(_u("min"))} · ${_esc(typeof formatDistanceKm === 'function' ? formatDistanceKm(lp.totalKm || 0) : ((lp.totalKm || 0) + ' km'))}</div>
    </div>`;
  }

  function _flightStatusHtml() {
    const u = ui();
    const fs = u.flightStatus || {};
    const labels = { unknown: _u('Not set'), on_time: _u('On time'), delayed: _u('Delayed'), cancelled: _u('Cancelled'), gate_changed: _u('Gate changed') };
    const st = fs.status || 'unknown';
    const flightLabel = (fs.airline ? fs.airline + ' ' : '') + (fs.flightNo || '') || _u('Your flight');
    const sourceNote = fs.sourceType === 'live'
      ? `${_esc(_t("today.liveStatusVia", "Live status via"))} ${_esc(fs.provider || 'provider')}`
      : _esc(_u("entered by you"));
    const cur = fs.set ? `<div class="muted today-meta" data-testid="flight-status-current">${_esc(_u("Current status"))}: <strong>${_esc(labels[st] || st)}</strong>${fs.delayMin ? ` · ${_esc(fs.delayMin)} ${_esc(_u("min"))}` : ''}${fs.gate ? ` · ${_esc(_u("Gate"))} ${_esc(fs.gate)}` : ''}${fs.terminal ? ` · ${_esc(_u("Terminal"))} ${_esc(fs.terminal)}` : ''} · ${sourceNote} · ${_esc(_u("updated"))} ${_esc(String(fs.updatedAt || '').replace('T', ' ').replace('Z', ''))}</div>` : `<div class="muted today-meta" data-testid="flight-status-current">${_esc(_u("No flight status entered yet."))}</div>`;
    const liveMsg = u.flightStatusLiveMessage ? `<div class="muted today-meta" data-testid="flight-status-live-message" role="status">${_esc(u.flightStatusLiveMessage)}</div>` : '';
    const hasFlight = !!(fs.flightNo || fs.airline);
    const delayBanner = st === 'delayed'
      ? `<div class="today-delay-banner" data-testid="flight-delay-banner">${_esc(_u("Flight delayed by"))} <strong>${_esc(fs.delayMin || 30)} ${_esc(_u("min"))}</strong>. ${_esc(_u("Shift today's plans by this delay with extra buffer?"))} <button type="button" class="btn small" id="flightDelayReplanBtn" onclick="runDayReplan('flight_delay')">${_esc(_t("today.flightDelayReplan","Re-plan this day"))}</button></div>`
      : (st === 'cancelled'
        ? `<div class="today-delay-banner" data-testid="flight-delay-banner">${_esc(_u("Flight marked"))} <strong>${_esc(_u("cancelled"))}</strong>. ${_esc(_u("Check the airline, then re-plan the day or pick a recovery option below."))} <button type="button" class="btn small" id="flightDelayReplanBtn" onclick="runDayReplan('flight_delay')">${_esc(_t("today.flightDelayReplan","Re-plan this day"))}</button></div>`
        : '');
    return `<div class="today-flight-status" data-testid="flight-status-section" style="margin:8px 0;padding:8px;border:1px solid var(--border);border-radius:10px">
      <div class="today-watch-head"><div><strong>${_esc(_t("today.flightStatusTitle","Flight status"))} — ${_esc(flightLabel)}</strong><div class="muted today-meta">${_esc(_u("Enter the status shown by the airline; this is saved as your own note, not a live airline feed."))}</div></div></div>
      ${cur}
      ${liveMsg}
      ${delayBanner}
      <div class="spend-quick" style="margin-top:6px">
        <select id="flightStatusSelect" class="select" aria-label="${_esc(_u("Flight status"))}">
          ${Object.entries(labels).filter(([k])=>k!=='unknown').map(([k,v])=>`<option value="${k}" ${st===k?'selected':''}>${v}</option>`).join('')}
        </select>
        <input id="flightDelayMin" class="input" type="number" min="0" max="1440" placeholder="${_esc(_u("Delay (min)"))}" value="${_esc(fs.delayMin || '')}" aria-label="${_esc(_u("Delay minutes"))}">
        <input id="flightGate" class="input" type="text" maxlength="40" placeholder="${_esc(_u("Gate"))}" value="${_esc(fs.gate || '')}" aria-label="${_esc(_u("Gate"))}">
        <input id="flightTerminal" class="input" type="text" maxlength="40" placeholder="${_esc(_u("Terminal"))}" value="${_esc(fs.terminal || '')}" aria-label="${_esc(_u("Terminal"))}">
      </div>
      <div class="today-watch-sim"><button type="button" class="btn small" id="flightStatusSaveBtn" onclick="saveFlightStatus()">${_esc(_t("today.saveFlightStatus","Save flight status"))}</button>${hasFlight ? `<button type="button" class="btn small" id="flightStatusRefreshBtn" onclick="refreshLiveFlightStatus()">${_esc(_t("today.refreshLiveStatus","Refresh live status"))}</button>` : ''}<span class="muted today-meta">${_esc(_u("Also adds an in-app notification"))}</span></div>
    </div>`;
  }

  function _transitNoteHtml() {
    const u = ui();
    const note = (u.today && u.today.transitNote) || '';
    return `<div class="today-transit-note" data-testid="transit-note-section" style="margin:8px 0;padding:8px;border:1px solid var(--border);border-radius:10px">
      <div class="today-watch-head"><div><strong>${_esc(_t("today.transitNoteTitle","Transit note for this day"))}</strong><div class="muted today-meta">${_esc(_u("Optional reminder for today, e.g. metro line closure, ticket tip or taxi pickup point. Saved on this trip only."))}</div></div></div>
      <textarea id="todayTransitNote" class="textarea" aria-label="${_esc(_u("Transit note for this day"))}" rows="2" maxlength="500" style="width:100%;box-sizing:border-box;margin-top:6px" placeholder="${_esc(_u("Example: Metro L2 closed - take bus 46 from Placa Catalunya."))}">${_esc(note)}</textarea>
      <div class="today-watch-sim"><button type="button" class="btn small" id="todayNoteSaveBtn" onclick="saveTransitNote()">${_esc(_t("today.saveNote","Save transit note"))}</button><span class="muted today-meta" id="todayNoteStatus">${_esc(u.noteSaved || (note ? _u('Saved') : _u('No note yet')))}</span></div>
    </div>`;
  }

  async function saveTransitNote() {
    const u = ui();
    const offline = typeof OfflineQueue !== 'undefined' && navigator.onLine === false;
    const tripId = S._serverTripId || (offline ? null : await window._tripEnsureBackend());
    const el = document.getElementById('todayTransitNote');
    const note = el ? String(el.value || '').trim() : '';
    if (offline && tripId) {
      OfflineQueue.enqueue(tripId, 'transit_note', { dayIndex: u.day, note });
      if (u.today) u.today.transitNote = note;
      const st = document.getElementById('todayNoteStatus');
      if (st) st.textContent = (typeof i18nT === 'function' ? i18nT('offlineQueue.status.pending', 'Pending') : 'Pending');
      showToast(typeof i18nT === 'function' ? i18nT('offlineQueue.savedNote', 'Saved offline — will sync when online') : 'Saved offline — will sync when online');
      return;
    }
    try {
      const res = await window.TripLibrary.api(`/trips/${tripId}/today/note`, {
        method: 'PUT', body: JSON.stringify({ dayIndex: u.day, note }),
      });
      if (u.today) u.today.transitNote = res.note || '';
      u.noteSaved = 'Saved';
      const st = document.getElementById('todayNoteStatus'); if (st) st.textContent = 'Saved';
      showToast('Transit note saved');
    } catch (e) { showToast(e.message || 'Could not save transit note', 'error'); }
  }

  function _appliedBannerHtml() {
    const u = ui();
    if (!u.applied) return '';
    return `<div class="review-result proposal today-applied-banner" data-testid="today-applied-banner" style="margin:8px 0">
      <div class="review-result-title">${_esc(u.applied.label || 'Change applied')}</div>
      <div class="replan-actions"><button type="button" class="btn small" id="todayUndoBtn" onclick="undoLiveChange()">${_esc(_t("today.undo","Undo"))}</button></div>
    </div>`;
  }

  async function undoLiveChange() {
    const u = ui();
    const tripId = S._serverTripId || await window._tripEnsureBackend();
    try {
      const res = await window.TripLibrary.api(`/trips/${tripId}/undo`, { method: 'POST', body: JSON.stringify({}) });
      S._serverRevisionSeq = (res.revision && res.revision.seq) || S._serverRevisionSeq;
      let ok = window._refreshRichLegacyView ? await window._refreshRichLegacyView() : false;
      if (!ok) ok = await window.TripLibrary.restoreLegacyFromServer(res.trip);
      window._updateSavedSnapshot();
      u.applied = null;
      showToast('Change undone');
      render();
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Could not undo change', 'error'); }
  }

  async function refreshLiveFlightStatus() {
    const u = ui();
    const tripId = S._serverTripId || await window._tripEnsureBackend();
    try {
      const res = await window.TripLibrary.api(`/trips/${tripId}/flight-status/refresh`, {
        method: 'POST', body: JSON.stringify({}),
      });
      if (res && res.status) u.flightStatus = res.status;
      if (res && res.ok) {
        u.flightStatusLiveMessage = _t("today.liveStatusRefreshSaved", "Live flight status updated");
        showToast(u.flightStatusLiveMessage);
      } else if (res && res.reason === 'provider_not_configured') {
        u.flightStatusLiveMessage = _t("today.liveStatusUnavailable", "Live flight status is not configured — your manual note is kept.");
      } else {
        u.flightStatusLiveMessage = _t("today.liveStatusUnavailable", "Live flight status is not configured — your manual note is kept.");
      }
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Could not refresh live flight status', 'error'); }
  }

  async function saveFlightStatus() {
    const u = ui();
    const tripId = S._serverTripId || await window._tripEnsureBackend();
    const statusEl = document.getElementById('flightStatusSelect');
    const delayEl = document.getElementById('flightDelayMin');
    const gateEl = document.getElementById('flightGate');
    const termEl = document.getElementById('flightTerminal');
    try {
      const res = await window.TripLibrary.api(`/trips/${tripId}/flight-status`, {
        method: 'PUT',
        body: JSON.stringify({
          status: statusEl ? statusEl.value : 'on_time',
          delayMin: delayEl ? Number(delayEl.value || 0) : 0,
          gate: gateEl ? gateEl.value : '',
          terminal: termEl ? termEl.value : '',
        }),
      });
      u.flightStatus = res;
      u.flightStatusLiveMessage = '';
      showToast('Flight status saved');
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Could not save flight status', 'error'); }
  }

  function _eventsHtml() {
    const u = ui();
    const open = (u.events || []).filter(e => e.status === 'open');
    const w = u.watch || {};
    const watchOn = !!w.active;
    const lf = w.liveForecast || {};
    const lfLine = lf.status === 'ok'
      ? `<div class="today-live-forecast" data-testid="live-forecast-status"><span class="today-alert-badge">${_esc(_t("today.liveForecastBadge", "Live forecast (Open-Meteo)"))}</span> <span class="muted today-meta">${_esc(lf.summary || '')}</span></div>`
      : `<div class="muted today-meta" data-testid="live-forecast-status">${_esc(lf.summary || (w.forecastEligible ? _t("today.liveForecastNotChecked", "Live forecast not checked yet") : _t("today.liveForecastUnavailable", "Outside 15-day forecast window — live forecast unavailable")))}</div>`;
    const alerts = open.map(ev => {
      const d = ev.detail || {};
      const opts = (d.options || []).map(o => `<button type="button" class="btn small today-watch-option" data-watch-option="${_esc(o.id)}" onclick="applyWatchOption('${_esc(ev.id)}','${_esc(o.id)}')">${_esc(o.label)}</button>`).join('');
      return `<div class="today-alert" data-testid="watch-alert-card" data-event-id="${_esc(ev.id)}">
        <div class="today-alert-head"><strong>${_esc(ev.title)}</strong><span class="today-alert-badge">${_esc(d.label || (d.source === 'simulated' ? _t('today.simulatedAlertTest', 'Simulated alert (test)') : _u('Alert')))}</span></div>
        <div class="muted today-alert-meta">${_esc(d.window || '')}${d.probability != null ? ` · ${Math.round(d.probability * 100)}% ${_esc(_u('precipitation'))}` : ''}</div>
        <div class="today-alert-actions">${opts}<button type="button" class="btn small" onclick="dismissWatchEvent('${_esc(ev.id)}')">${_esc(_u('Dismiss'))}</button></div>
      </div>`;
    }).join('');
    return `<div class="today-watch" data-testid="watch-section">
      <div class="today-watch-head">
        <div><strong>${_esc(_t("today.tripWatch","Trip Watch"))}</strong><div class="muted today-meta">${w.forecastEligible ? _esc(_u('Within 15-day forecast window')) : _esc(_u('Outside 15-day forecast window — live alerts disabled'))}</div></div>
        <button type="button" class="btn small${watchOn ? ' primary' : ''}" id="watchToggleBtn" onclick="toggleWatch()">${watchOn ? _esc(_u('Watch on')) : _esc(_u('Watch this trip'))}</button>
      </div>
      ${lfLine}
      <div class="today-watch-sim">
        <button type="button" class="btn small" id="watchLiveCheckBtn" onclick="checkLiveWatch()" ${w.forecastEligible ? '' : 'disabled'}>${_esc(_u("Check live forecast"))}</button>
        <span class="muted today-meta">${_esc(_u("Open-Meteo · 15-day window"))}</span>
      </div>
      <div class="today-watch-sim">
        <button type="button" class="btn small" id="watchSimulateBtn" onclick="simulateWatchAlert()">${_esc(_t("today.simulateRainTest","Simulate rain alert (test)"))}</button>
        <span class="muted today-meta">${_esc(_t("today.testOnlyNote","Test only — clearly labeled simulated"))}</span>
      </div>
      ${alerts}
      ${(() => {
        const ch = u.channels || {};
        const onOff = (x) => x && x.configured ? _u("on") : _u("not configured");
        const chLine = `<div class="today-notify-channels" data-testid="notification-channels"><span class="muted today-meta">${_esc(_t("today.alertsLine", "Alerts: In-app on · Email {email} · Phone webhook {phone} · Browser push {push}").replace("{email}", onOff(ch.email)).replace("{phone}", onOff(ch.webhook)).replace("{push}", onOff(ch.push)))}</span></div>`;
        const rows = (u.notifications || []).slice(0, 5).map(n => `<div class="today-notification-row"><span class="today-notification-channel">${_esc(n.channel)}</span><span class="muted">${_esc(n.status)}</span> <span>${_esc(n.title)}</span>${n.eventId ? ` <button type="button" class="btn small secondary today-notification-open" onclick="openNotificationFromAlert()">${_esc(_t("today.openAlert","Open"))}</button>` : ""}</div>`).join('');
        return chLine + (rows ? `<div class="today-notifications" data-testid="watch-notifications">${rows}</div>` : '');
      })()}
    </div>`;
  }

  function _proposalHtml() {
    const u = ui();
    if (!u.proposal) return '';
    const p = u.proposal;
    const rows = (p.changes || []).map(c => `<div class="replan-change-row"><span class="replan-change-before">${_esc(c.before || '')}</span><span class="replan-arrow">→</span><span class="replan-change-after">${_esc(c.after || '')}</span></div>`).join('');
    return `<div class="review-result proposal" data-testid="day-replan-proposal">
      <div class="review-result-title">${_esc(p.summary || p.why || 'Proposed day change')}</div>
      ${rows}
      <div class="replan-actions">
        <button type="button" class="btn small primary" id="dayReplanApply" onclick="applyDayReplan()">${_esc(_t("today.applyDay","Apply day change"))}</button>
        <button type="button" class="btn small" onclick="discardDayReplan()">${_esc(_t("today.discard","Discard"))}</button>
      </div>
    </div>`;
  }

  function _renderTodayContent() {
    const u = ui();
    const el = document.getElementById('todayInlineContent') || document.getElementById('todayContent');
    if (!el) return;
    if (u.error) {
      el.innerHTML = `<div class="review-result conflict" role="alert"><div class="review-result-title">Could not load Today view</div><div class="review-result-text">${_esc(u.error.message || '')}</div></div>`;
      return;
    }
    if (!u.today) return;
    el.innerHTML = `${_appliedBannerHtml()}
      ${_todayHtml()}
      ${_flightStatusHtml()}
      ${_transitNoteHtml()}
      <div class="today-change" data-testid="something-changed">
        <div class="today-change-title">${_esc(_t("today.somethingChanged","Something changed?"))}</div>
        <div class="replan-chips">
          <button type="button" class="pill replan-chip" onclick="runDayReplan('rain')">${_esc(_t("today.rain","Rain"))}</button>
          <button type="button" class="pill replan-chip" onclick="runDayReplan('flight_delay')">${_esc(_t("today.flightDelay","Flight delay"))}</button>
          <button type="button" class="pill replan-chip" onclick="runDayReplan('skip_walking')">${_esc(_t("today.skipWalking","Skip walking"))}</button>
          <button type="button" class="pill replan-chip" onclick="runDayReplan('cut_cost')">${_esc(_t("today.cutCost","Cut today's cost"))}</button>
        </div>
        <div id="dayReplanStatus">${_proposalHtml()}</div>
      </div>
      ${_eventsHtml()}`;
  }

  function _refreshDayReplan() {
    const el = document.getElementById('dayReplanStatus');
    if (el) el.innerHTML = _proposalHtml();
  }

  async function runDayReplan(reason) {
    const u = ui();
    if (u.busy) return;
    u.busy = true; u.proposal = null; u.error = null;
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await fetch('/api/travel/replan-day/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tripId, dayIndex: u.day, reason, mode: 'sample',
          delayMin: (reason === 'flight_delay' && u.flightStatus && u.flightStatus.status === 'delayed') ? Number(u.flightStatus.delayMin || 0) || undefined : undefined,
        }),
      });
      if (!res.ok) {
        let msg = 'Could not re-plan this day';
        try { const j = await res.json(); msg = (j && j.error && j.error.message) || j.message || msg; } catch (_) {}
        throw new Error(msg);
      }
      const reader = res.body.getReader(); const decoder = new TextDecoder(); let buffer = ''; let got = false;
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true }); let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim(); buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (evt.type === 'proposal') { u.proposal = evt; got = true; }
          else if (evt.type === 'error') { u.error = { message: evt.message || 'Could not re-plan this day' }; u.proposal = null; got = true; }
        }
      }
      if (!got) u.error = { message: 'Day re-plan stream ended early.' };
    } catch (e) {
      u.error = { message: e.message || 'Day re-plan failed' };
    } finally {
      u.busy = false;
      _renderTodayContent();
    }
  }

  function discardDayReplan() { const u = ui(); u.proposal = null; _refreshDayReplan(); showToast('Day change discarded'); }

  function _syncStoreFromLegacy() {
    if (!window.TripStore) return;
    if (typeof TripStore.syncInputFromLegacy === 'function') TripStore.syncInputFromLegacy();
    if (typeof TripStore.syncSelectionsFromLegacy === 'function') TripStore.syncSelectionsFromLegacy();
    if (typeof TripStore.syncResultsFromLegacy === 'function') TripStore.syncResultsFromLegacy();
  }

  async function applyDayReplan() {
    const u = ui();
    if (!u.proposal || !u.proposal.patch || u.busy) return;
    u.busy = true;
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      window._applyOpsToLegacy(u.proposal.patch.ops || []);
      const legacySnapshot = _compactSnapshot();
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/patches/apply`, {
        method: 'POST',
        body: JSON.stringify({ patch: u.proposal.patch, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      u.busy = false; u.proposal = null; u.applied = { label: 'Day change applied.' };
      showToast('Day updated');
      render();
      await loadLiveModal();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      _syncStoreFromLegacy();
      u.busy = false; u.error = { message: (e && e.message) || 'Could not apply day change' };
      _renderTodayContent();
    }
  }

  async function toggleWatch() {
    const u = ui();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/watch`, {
        method: 'PUT', body: JSON.stringify({ active: !(u.watch && u.watch.active) }),
      });
      u.watch = res;
      showToast(res.active ? 'Trip Watch is on' : 'Trip Watch is off');
      _renderTodayContent();
    } catch (e) { showToast(e.message || 'Could not update watch', 'error'); }
  }

  async function checkLiveWatch() {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/watch/check`, { method: 'POST', body: JSON.stringify({}) });
      const f = (res && res.forecast) || {};
      if (f.status === 'ok') {
        showToast(res.created ? 'Live forecast alert created' : (f.summary || 'Live forecast checked — no new rain alert'));
      } else {
        showToast(f.summary || 'Live forecast unavailable — check connection', 'error');
      }
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Live forecast unavailable — check connection', 'error'); }
  }

  async function simulateWatchAlert() {
    const u = ui();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/watch/simulate`, {
        method: 'POST', body: JSON.stringify({ dayIndex: u.day, type: 'rain' }),
      });
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Could not simulate alert', 'error'); }
  }

  async function applyWatchOption(eventId, optionId) {
    const u = ui();
    const ev = (u.events || []).find(e => e.id === eventId);
    const opt = ev && ev.detail && (ev.detail.options || []).find(o => o.id === optionId);
    if (!ev || !opt) return;
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      if (opt.patch && opt.patch.ops) window._applyOpsToLegacy(opt.patch.ops);
      const legacySnapshot = _compactSnapshot();
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/events/${eventId}/apply`, {
        method: 'POST',
        body: JSON.stringify({ optionId, baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      if (window._updateSavedSnapshot) window._updateSavedSnapshot();
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      u.applied = { label: 'Recovery applied — you can undo it below.' };
      showToast('Recovery applied');
      render();
      await loadLiveModal();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      _syncStoreFromLegacy();
      showToast(e.message || 'Could not apply recovery', 'error');
    }
  }

  async function dismissWatchEvent(eventId) {
    if (typeof OfflineQueue !== 'undefined' && navigator.onLine === false && S._serverTripId) {
      OfflineQueue.enqueue(S._serverTripId, 'watch_dismiss', { eventId });
      const u = ui();
      u.events = (u.events || []).filter((ev) => ev.id !== eventId);
      _renderTodayContent && _renderTodayContent();
      showToast(typeof i18nT === 'function' ? i18nT('offlineQueue.savedDismiss', 'Dismissal saved offline — will sync when online') : 'Dismissal saved offline — will sync when online');
      return;
    }
    try {
      await window.TripLibrary.api(`/trips/${S._serverTripId}/events/${eventId}/dismiss`, { method: 'POST', body: JSON.stringify({}) });
      await loadLiveModal();
    } catch (e) { showToast(e.message || 'Could not dismiss alert', 'error'); }
  }

  async function openNotificationFromAlert() {
    try {
      if (typeof window.openAgentSheet === 'function') {
        await window.openAgentSheet();
        const overlay = document.getElementById('agentSheetOverlay');
        if (overlay && !overlay.hidden) return;
      }
    } catch (_) {}
    if (typeof openTodayInline === 'function') openTodayInline(true);
  }

  window.openNotificationFromAlert = openNotificationFromAlert;
  window.renderLiveTripCard = renderLiveTripCard;
  window.openTodayModal = openTodayModal;
  window.openTodayInline = openTodayInline;
  window.closeTodayModal = closeTodayModal;
  window.todaySetDay = todaySetDay;
  window.todaySetTime = todaySetTime;
  window.todaySetTab = todaySetTab;
  window.runDayReplan = runDayReplan;
  window.applyDayReplan = applyDayReplan;
  window.discardDayReplan = discardDayReplan;
  window.saveFlightStatus = saveFlightStatus;
  window.saveTransitNote = saveTransitNote;
  window.undoLiveChange = undoLiveChange;
  window.toggleWatch = toggleWatch;
  window.checkLiveWatch = checkLiveWatch;
  window.simulateWatchAlert = simulateWatchAlert;
  window.applyWatchOption = applyWatchOption;
  window.dismissWatchEvent = dismissWatchEvent;
})();
