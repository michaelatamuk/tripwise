/* ── S5 Trip Tools: Offline Pack, ICS, Spend Tracker, Travel Memory ── */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function spendUI() { if (!S._spendUI) S._spendUI = { list: [], summary: null, split: null, busy: false }; return S._spendUI; }
  function memUI() { if (!S._memUI) S._memUI = { list: [], appliedKeys: [], busy: false }; return S._memUI; }
  const MEM_LABEL = {
    avoid_rental_car: 'No rental car by default',
    no_activities_before_0930: 'Activities start 09:30+',
    walkable_neighborhoods: 'Walkable central stays',
    vegetarian_friendly_dining: 'Vegetarian-friendly dining',
  };

  function renderCalendarSyncPanel() {
    const T=(k,d)=>typeof i18nT==='function'?i18nT(k,d):d;
    setTimeout(()=>{ if(typeof window.ensureCalendarSyncInline==='function') window.ensureCalendarSyncInline(); }, 0);
    return `<div class="card edit-inline-card" id="calendarSyncPanel" data-testid="calendar-sync-panel">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${icon("refresh")} ${_esc(T("summary.calendarSync","Calendar sync"))}</div>
          <div class="muted review-sub">${_esc(T("work.desc.calendarSync","Match calendar events with bookings — only apply after preview."))}</div>
        </div>
      </div>
      <div id="calendarSyncContent" class="calendar-sync-inline" data-testid="calendar-sync-inline"></div>
    </div>`;
  }
  function renderOfflineCalendarPanel() { return renderCalendarSyncPanel(); }

  function renderTripToolsCard() {
    const T=(k,d)=>typeof i18nT==='function'?i18nT(k,d):d;
    const labelOfflinePack=T("tools.offlinePack","Download Offline Pack");
    const labelMulticity=T("tools.multicity","Multi-city plan");
    const tile=(id,ico,labelKey,labelDef,descKey,descDef,onclick)=>`<button type="button" class="tool-tile" id="${id}" onclick="${onclick}">
        <span class="tool-tile-ico" aria-hidden="true">${icon(ico)}</span>
        <span class="tool-tile-text"><span class="tool-tile-title">${_esc(T(labelKey,labelDef))}</span><span class="tool-tile-desc">${_esc(T(descKey,descDef))}</span></span>
      </button>`;
    return `<div class="card trip-tools-bar" id="tripToolsBar" data-testid="trip-tools-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${_esc(T("tools.title","Trip Tools"))}</div>
          <div class="muted review-sub">${_esc(T("tools.sub","Take the trip offline, add it to your calendar, track actual spend and manage your local travel preferences."))}</div>
        </div>
      </div>
      <div class="tool-groups">
        <div class="tool-group">
          <div class="tool-group-title">${_esc(T("tools.groupOffline","Offline & files"))}</div>
          <div class="tool-grid">
            ${tile("offlinePackBtn","save","tools.offlinePack",labelOfflinePack,"tools.offlinePackDesc","One HTML file with your plan, bookings, phrases and checklist.","downloadOfflinePack()")}
            ${tile("icsBtn","calendar","tools.addCalendar","Add to Calendar (.ics)","tools.icsDesc","Add the itinerary to any calendar app.","downloadTripIcs()")}
            ${tile("calendarSyncBtn","refresh","tools.calendarSync","Calendar sync","tools.calendarSyncDesc","Match calendar events with bookings — only apply after preview.","openCalendarSync()")}
            ${tile("offlineQueueBtn","clock","tools.offlineQueue","Offline queue","tools.offlineQueueDesc","Notes, expense drafts and dismissals saved on this device until sync.","openOfflineQueueModal()")}
          </div>
        </div>
        <div class="tool-group">
          <div class="tool-group-title">${_esc(T("tools.groupMoney","Spending & planning"))}</div>
          <div class="tool-grid">
            ${tile("spendOpenBtn","wallet","tools.spend","Spend Tracker","tools.spendDesc","Log real costs and see what is left for the trip.","openSpendModal()")}
            ${tile("optimizerOpenBtn","sparkles","tools.optimize","Optimize plan","tools.optimizerDesc","Preview a better stop order or optional trims.","openOptimizerModal()")}
          </div>
        </div>
        <div class="tool-group">
          <div class="tool-group-title">${_esc(T("tools.groupMemory","Memory & feedback"))}</div>
          <div class="tool-grid">
            ${tile("memoryToolBtn","heart","tools.memory","For You — Memory","tools.memoryDesc","Travel preferences used to prefill future plans.","openMemoryModal()")}
            ${tile("debriefOpenBtn","star","tools.saveMemory","Save a memory","tools.debriefDesc","Remember what worked well for next time.","openDebriefModal()")}
            ${tile("feedbackOpenBtn","chat","feedback.button","Send feedback","tools.feedbackDesc","Tell us what to improve — stored with your data only.","openFeedbackModal()")}
          </div>
        </div>
        <div class="tool-group">
          <div class="tool-group-title">${_esc(T("tools.groupMulti","Multi-city"))}</div>
          <div class="tool-grid">
            ${tile("multicityOpenBtn","compass","tools.multicity",labelMulticity,"tools.multicityDesc","Sketch an open-jaw or one-way route with estimates.","openMulticityModal()")}
          </div>
        </div>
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
      const lang = (typeof getLocale === 'function' ? getLocale() : (S.locale || 'en'));
      const res = await fetch(`/api/trips/${tripId}/offline-pack`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ language: lang }) });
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

  async function downloadRegionManifest() {
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const lang = (typeof getLocale === 'function' ? getLocale() : 'en');
      const res = await fetch(`/api/trips/${tripId}/offline-map-pack?language=${encodeURIComponent(lang)}`);
      if (!res.ok) throw new Error('Could not load region map manifest');
      const data = await res.json();
      const blob = new Blob([JSON.stringify(data.manifest || data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `tripwise-${tripId}-region-manifest.json`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      showToast(typeof i18nT === 'function' ? i18nT('debrief.manifestDownloaded', 'Region map manifest downloaded') : 'Region map manifest downloaded');
    } catch (e) { showToast(e.message || 'Could not download region manifest', 'error'); }
  }

  // Calendar sync: read-only feed link + local .ics matching
  function _calUI() {
    if (!S._calUI) S._calUI = { text: '', matches: [], result: '', error: '', busy: false, feedUrl: '', feedMsg: '', connections: [], connMessage: '', connName: '', connUrl: '', connAuto: true };
    return S._calUI;
  }
  const _CAL_FIELD_LABELS = {
    hotel: { checkInTime: 'Hotel check-in time', checkInEndTime: 'Hotel check-in window ends', checkOutTime: 'Hotel check-out time', checkOutEndTime: 'Hotel check-out window ends' },
    flight: { depart: 'Flight departure', arrive: 'Flight arrival', returnDepart: 'Return departure', returnArrive: 'Return arrival' },
    car: { pickupTime: 'Car pickup time', pickupEndTime: 'Car pickup window ends', returnTime: 'Car return time', returnEndTime: 'Car return window ends' },
  };
  function _calFieldsHtml(m) {
    const rows = [];
    Object.keys(m.fields || {}).forEach(section => {
      Object.keys(m.fields[section] || {}).forEach(field => {
        const label = (_CAL_FIELD_LABELS[section] || {})[field] || field;
        const cur = m.current && m.current[section] ? (m.current[section][field] || 'not set') : 'not set';
        const prop = m.fields[section][field];
        rows.push(`<div class="cal-change-row"><span class="cal-change-label">${_esc(label)}</span><span class="muted">${_esc(cur)}</span><span>→</span><strong>${_esc(prop)}</strong></div>`);
      });
    });
    return rows.join('');
  }
  function _renderCalendarSync() {
    const el = document.getElementById('calendarSyncContent');
    if (!el) return;
    const u = _calUI();
    const _prevName = document.getElementById('calConnName');
    const _prevUrl = document.getElementById('calConnUrl');
    const _prevAuto = document.getElementById('calConnAuto');
    if (_prevName) u.connName = _prevName.value;
    if (_prevUrl) u.connUrl = _prevUrl.value;
    if (_prevAuto) u.connAuto = !!_prevAuto.checked;
    const matches = (u.matches || []).map(m => `<div class="cal-match" data-testid="calendar-match" data-kind="${_esc(m.kind)}">
      <div class="cal-match-head"><strong>${_esc(m.summary || m.kind)}</strong><span class="muted">${_esc(m.kind)} · confirmation ${_esc(m.confirmation || '-')}${m.eventStart ? ' · ' + _esc(m.eventStart) : ''}</span></div>
      <div class="cal-match-changes">${_calFieldsHtml(m)}</div>
      <div class="settings-data-actions">
        <button type="button" class="btn small primary" id="calApply-${_esc(m.id)}" onclick="applyCalendarMatch('${_esc(m.id)}')" ${u.busy ? 'disabled' : ''}>Apply changes</button>
        <button type="button" class="btn small" id="calDismiss-${_esc(m.id)}" onclick="dismissCalendarMatch('${_esc(m.id)}')" ${u.busy ? 'disabled' : ''}>Dismiss</button>
      </div>
    </div>`).join('');
    el.innerHTML = `<p class="muted" style="font-size:12.5px;line-height:1.5;margin:0">Paste or load a calendar file (.ics). TripWise matches events to your confirmed hotel, flight or car by confirmation or flight number and proposes time updates. Nothing changes until you press Apply.</p>
      ${u.error ? `<div class="review-warning" data-testid="calendar-error">${_esc(u.error)}</div>` : ''}
      <textarea id="calPaste" class="textarea" rows="5" style="width:100%;box-sizing:border-box;margin-top:8px" placeholder="Paste .ics calendar text here." aria-label="Calendar text">${_esc(u.text || '')}</textarea>
      <div class="booking-inbox-controls">
        <label class="btn small booking-file-label">Load calendar file<input type="file" id="calFile" accept=".ics,text/calendar" onchange="loadCalendarFile(this)" hidden></label>
        <button type="button" class="btn small primary" id="calScanBtn" onclick="scanCalendarIcs()" ${u.busy ? 'disabled' : ''}>Find booking updates</button>
      </div>
      <div id="calResult" class="muted settings-test-result" data-testid="calendar-result">${_esc(u.result || '')}</div>
      ${matches ? `<div class="cal-matches" data-testid="calendar-matches">${matches}</div>` : `<div class="muted" data-testid="calendar-no-matches" style="font-size:12.5px;margin:6px 0">No pending booking updates.</div>`}
      <details class="cal-secondary" style="margin-top:12px">
        <summary>Calendar links &amp; connections (optional)</summary>
      <div class="settings-group-sub" id="calConnections" style="margin-top:12px">
        <div class="label" style="margin-bottom:4px"><strong>Calendar connections</strong></div>
        <div class="muted" style="font-size:12.5px">Read-only .ics links (your calendar, a booking feed or a TripWise subscription link). Auto-refresh connections are checked in the background; press Sync now to refresh immediately.</div>
        ${(u.connections || []).length ? (u.connections || []).map(c => `<div class="cal-match" data-testid="calendar-connection" data-conn-id="${_esc(c.id)}">
          <div class="cal-match-head"><strong>${_esc(c.name || c.url)}</strong><span class="muted">${_esc(c.url)}</span></div>
          <div class="muted" style="font-size:12px;margin-bottom:6px">${c.lastStatus === 'ok'
            ? `Last checked ${_esc(String(c.lastFetchedAt || '').replace('T', ' ').replace('Z', ''))} · ${_esc(plural(c.lastEvents || 0, 'event'))} · ${_esc(plural(c.lastMatches || 0, 'new match', 'new matches'))}`
            : `Last check failed: ${_esc(c.lastError || 'unknown error')}`} · auto-refresh ${c.autoRefresh ? 'on' : 'off'}</div>
          <div class="settings-data-actions">
            <button type="button" class="btn small" id="calConnSync-${_esc(c.id)}" onclick="syncCalendarConnection('${_esc(c.id)}')" ${u.busy ? 'disabled' : ''}>Sync now</button>
            <button type="button" class="btn small" id="calConnDel-${_esc(c.id)}" onclick="deleteCalendarConnection('${_esc(c.id)}')" ${u.busy ? 'disabled' : ''}>Remove</button>
          </div>
        </div>`).join('') : '<div class="muted" data-testid="calendar-connections-empty" style="font-size:12.5px;margin:4px 0">No connected calendars yet.</div>'}
        <div class="spend-quick" style="margin-top:6px">
          <input id="calConnName" class="input" type="text" maxlength="120" placeholder="Name (optional)" aria-label="Calendar connection name" value="${_esc(u.connName || '')}">
          <input id="calConnUrl" class="input" type="url" maxlength="2048" placeholder="https://example.com/calendar.ics" aria-label="Calendar feed URL" value="${_esc(u.connUrl || '')}">
        </div>
        <label class="muted" style="font-size:12px;display:inline-flex;align-items:center;gap:4px;margin:4px 0"><input type="checkbox" id="calConnAuto" ${u.connAuto === false ? '' : 'checked'}> Auto-refresh</label>
        <div class="settings-data-actions"><button type="button" class="btn small" id="calConnAddBtn" data-testid="calendar-connection-add" onclick="addCalendarConnection()" ${u.busy ? 'disabled' : ''}>Add &amp; fetch</button></div>
        <div id="calConnResult" class="muted settings-test-result" data-testid="calendar-conn-result">${_esc(u.connMessage || '')}</div>
      </div>
      <div class="settings-group-sub" id="calFeed" style="margin-top:12px">
        <div class="label" style="margin-bottom:4px"><strong>Read-only calendar link</strong></div>
        <div class="muted" style="font-size:12.5px">Subscribe in Google, Outlook or Apple Calendar to see your trip plan. The link is read-only, but anyone who has it can view this trip's calendar. Use "New link" to revoke an old one.</div>
        ${u.feedUrl ? `<div class="settings-data-actions" style="margin-top:6px"><input id="calFeedUrl" type="text" readonly value="${_esc(u.feedUrl)}" style="flex:1;min-width:180px;font-size:12px" aria-label="Read-only calendar link"><button type="button" class="btn small" id="calCopyFeedBtn" onclick="copyCalendarFeed()">Copy link</button><button type="button" class="btn small" id="calRotateFeedBtn" onclick="rotateCalendarFeed()">New link</button></div>` : '<div class="muted" style="font-size:12px;margin-top:4px">Calendar link not ready yet.</div>'}
        <div id="calFeedMsg" class="muted settings-test-result" data-testid="calendar-feed-msg">${_esc(u.feedMsg || '')}</div>
      </div>
      </details>`;
  }
  async function addCalendarConnection() {
    const u = _calUI();
    if (u.busy) return;
    const nameEl = document.getElementById('calConnName');
    const urlEl = document.getElementById('calConnUrl');
    const autoEl = document.getElementById('calConnAuto');
    const name = nameEl ? String(nameEl.value || '').trim() : '';
    const url = urlEl ? String(urlEl.value || '').trim() : '';
    if (!url) { u.connMessage = 'Enter a calendar .ics link first.'; _renderCalendarSync(); return; }
    u.busy = true; u.connMessage = 'Fetching calendar feed…'; _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/calendar/connections`, {
        method: 'POST', body: JSON.stringify({ name, url, autoRefresh: !!(autoEl && autoEl.checked) }),
      });
      u.busy = false;
      if (res.ok) {
        u.connMessage = `Connected and checked ${(res.connection && res.connection.name) || 'calendar'}: ${plural((res.connection ? res.connection.lastEvents : 0) || 0, 'event')}, ${plural(res.matches || 0, 'new match', 'new matches')}.`;
        u.connName = ''; u.connUrl = '';
        showToast('Calendar connection added');
      } else {
        u.connMessage = 'Saved the connection, but fetching failed: ' + (res.error || 'unknown error');
      }
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.connMessage = (e && e.message) || 'Could not add calendar connection';
      _renderCalendarSync();
    }
  }
  async function syncCalendarConnection(id) {
    const u = _calUI();
    if (u.busy) return;
    u.busy = true; u.connMessage = 'Syncing calendar feed…'; _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/calendar/connections/${id}/sync`, { method: 'POST', body: JSON.stringify({}) });
      u.busy = false;
      u.connMessage = res.ok ? `Synced: ${plural((res.connection ? res.connection.lastEvents : 0) || 0, 'event')}, ${plural(res.matches || 0, 'new match', 'new matches')}.` : ('Sync failed: ' + (res.error || 'unknown error'));
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.connMessage = (e && e.message) || 'Could not sync calendar feed';
      _renderCalendarSync();
    }
  }
  async function deleteCalendarConnection(id) {
    const u = _calUI();
    if (u.busy) return;
    u.busy = true; _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/calendar/connections/${id}`, { method: 'DELETE' });
      u.busy = false; u.connMessage = 'Calendar connection removed.'; u.result = '';
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.connMessage = (e && e.message) || 'Could not remove calendar connection';
      _renderCalendarSync();
    }
  }
  async function loadCalendarSync() {
    const u = _calUI();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const [m, f, cRes] = await Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/calendar/matches?status=pending`),
        window.TripLibrary.api(`/trips/${tripId}/calendar-token`),
        window.TripLibrary.api(`/trips/${tripId}/calendar/connections`).catch(() => ({ connections: [] })),
      ]);
      u.matches = (m && m.matches) || [];
      u.feedUrl = f && f.path ? window.location.origin + f.path : '';
      u.connections = (cRes && cRes.connections) || [];
      u.busy = false;
      _renderCalendarSync();
    } catch (e) {
      u.busy = false;
      u.error = e.message || 'Could not load calendar data';
      _renderCalendarSync();
    }
  }
  function ensureCalendarSyncInline() {
    const el = document.getElementById('calendarSyncContent');
    if (!el) return;
    const u = _calUI();
    u.result = ''; u.error = '';
    _renderCalendarSync();
    loadCalendarSync();
  }
  function openCalendarSync() {
    const u = _calUI();
    u.result = ''; u.error = '';
    if (S._summaryView === 'manage' && document.getElementById('calendarSyncContent')) {
      ensureCalendarSyncInline();
      return;
    }
    S._summaryView = 'manage'; S._summaryToolsOpen = true; S._editTool = 'offline';
    if (typeof render === 'function') render();
  }
  function closeCalendarSync() { /* Calendar sync now lives inline in Work on trip */ }
  function loadCalendarFile(input) {
    const file = input && input.files && input.files[0];
    if (!file) return;
    const u = _calUI();
    const reader = new FileReader();
    reader.onload = () => { u.text = String(reader.result || ''); u.result = `Loaded ${file.name}`; u.error = ''; _renderCalendarSync(); };
    reader.onerror = () => { u.error = 'Could not read calendar file'; _renderCalendarSync(); };
    reader.readAsText(file);
  }
  async function scanCalendarIcs() {
    const u = _calUI();
    if (u.busy) return;
    const ta = document.getElementById('calPaste');
    if (ta) u.text = ta.value;
    if (!String(u.text || '').trim()) { u.error = 'Paste or load an .ics calendar file first.'; u.result = ''; _renderCalendarSync(); return; }
    u.busy = true; u.error = ''; u.result = 'Scanning calendar events…';
    _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/calendar/import`, { method: 'POST', body: JSON.stringify({ icsText: u.text }) });
      u.result = (res.matches && res.matches.length)
        ? `Scanned ${plural(res.events || 0, 'calendar event')}: ${plural(res.matches.length, 'proposed update')}. Review and press Apply to confirm.`
        : `Scanned ${plural(res.events || 0, 'calendar event')} — no new booking time updates found.`;
      u.busy = false;
      showToast('Calendar scanned');
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.result = ''; u.error = e.message || 'Could not read this calendar file';
      _renderCalendarSync();
    }
  }
  async function applyCalendarMatch(id) {
    const u = _calUI();
    if (u.busy) return;
    u.busy = true; u.error = '';
    _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const legacySnapshot = typeof _compactSnapshot === 'function' ? _compactSnapshot() : undefined;
      const res = await window.TripLibrary.api(`/trips/${tripId}/calendar/matches/${id}/apply`, {
        method: 'POST',
        body: JSON.stringify({ baseRevisionSeq: S._serverRevisionSeq, legacySnapshot }),
      });
      S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
      u.result = `Applied: ${(res.match && res.match.summary) || 'calendar event'} — trip times updated. Calendar exports now use the confirmed time.`;
      u.busy = false;
      showToast('Calendar time confirmed');
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.error = e.message || 'Could not apply calendar update';
      _renderCalendarSync();
    }
  }
  async function dismissCalendarMatch(id) {
    const u = _calUI();
    if (u.busy) return;
    u.busy = true; u.error = '';
    _renderCalendarSync();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/calendar/matches/${id}/dismiss`, { method: 'POST', body: JSON.stringify({}) });
      u.result = 'Proposal dismissed — trip times were not changed.';
      u.busy = false;
      await loadCalendarSync();
    } catch (e) {
      u.busy = false; u.error = e.message || 'Could not dismiss proposal';
      _renderCalendarSync();
    }
  }
  async function copyCalendarFeed() {
    const u = _calUI();
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) await navigator.clipboard.writeText(u.feedUrl);
      else {
        const el = document.getElementById('calFeedUrl');
        if (el) { el.select(); document.execCommand('copy'); }
      }
      u.feedMsg = 'Calendar link copied.';
    } catch (_) { u.feedMsg = 'Could not copy — select the link and copy it manually.'; }
    _renderCalendarSync();
  }
  async function rotateCalendarFeed() {
    const u = _calUI();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/calendar-token/rotate`, { method: 'POST', body: JSON.stringify({}) });
      u.feedUrl = window.location.origin + res.path;
      u.feedMsg = 'New calendar link created — the old link no longer works.';
      _renderCalendarSync();
    } catch (e) { u.feedMsg = e.message || 'Could not create a new calendar link'; _renderCalendarSync(); }
  }

  // ── Spend Tracker ────────────────────────────────────────────────
  function _spendHost() { return document.getElementById('spendInlineContent') || document.getElementById('spendContent'); }
  function renderSpendInlineBody() {
    if (!S._spendUI || !S._spendUI.summary) return '<div class="muted" style="padding:16px 2px">Loading spend…</div>';
    return _spendHtml();
  }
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
      <div class="spend-row-right"><span>${_esc(typeof fmtMoney==='function'?fmtMoney(e.amountBase,{decimals:2}):('$'+Number(e.amountBase).toFixed(2)))}</span><button type="button" class="lock-btn" aria-label="Delete expense" onclick="deleteSpend('${_esc(e.id)}')">${typeof _UNLOCK_SVG !== 'undefined' ? '' : '×'}</button></div>
    </div>`).join('');
    const sp = u.split || null;
    const spMembers = (sp && sp.members) || [];
    const splitHtml = `<div class="spend-shared" data-testid="spend-split">
      <div class="spend-shared-head"><strong>${_esc(typeof uiText==='function'?uiText('Shared expenses — who owes whom'):'Shared expenses — who owes whom')}</strong><span class="muted"> ${_esc(typeof uiText==='function'?uiText('in'):'in')} ${_esc(sp && sp.currency ? sp.currency : (typeof _ccyCode==='function'?_ccyCode():'USD'))}</span></div>
      ${spMembers.length ? `
      <div class="spend-quick">
        <input id="spendSharedAmount" type="number" min="0" step="0.01" placeholder="Amount (${_esc(typeof _ccyCode==='function'?_ccyCode():'USD')})" aria-label="Shared expense amount">
        <input id="spendSharedNote" type="text" placeholder="What for (e.g. dinner)" aria-label="Shared expense note">
        <select id="spendSharedPayer" aria-label="Who paid">${spMembers.map(m => `<option value="${_esc(m)}">Paid by ${_esc(m)}</option>`).join('')}</select>
      </div>
      <div class="spend-split-people" style="display:flex;flex-wrap:wrap;gap:10px;margin:6px 0">${spMembers.map(m => `<label style="display:inline-flex;gap:4px;align-items:center;font-size:12.5px"><input type="checkbox" class="spend-split-person" value="${_esc(m)}" checked> ${_esc(m)}</label>`).join('')}</div>
      <div class="spend-toolbar"><button type="button" class="btn small" id="spendAddSharedBtn" onclick="addSharedSpend()">Add &amp; split</button></div>
      ${(sp.balances || []).length ? `<div class="spend-split-balances" data-testid="spend-split-balances" style="margin-top:6px">${sp.balances.map(b => `<div class="spend-row"><span>${_esc(b.person)}</span><strong style="color:${b.balance >= 0 ? 'var(--accent2)' : 'var(--accent)'}">${b.balance >= 0 ? '+' : '-'}${_esc(typeof fmtMoney==='function'?fmtMoney(Math.abs(Number(b.balance)),{decimals:2}):('$'+Math.abs(Number(b.balance)).toFixed(2)))}</strong></div>`).join('')}</div>` : ''}
      ${(sp.settlements || []).length ? `<div class="spend-settlements" data-testid="spend-settlements" style="margin-top:6px">${sp.settlements.map(s => `<div class="muted" style="font-size:12.5px">${_esc(s.from)} pays ${_esc(s.to)}: <strong>${_esc(typeof fmtMoney==='function'?fmtMoney(s.amount,{decimals:2}):('$'+Number(s.amount).toFixed(2)))}</strong></div>`).join('')}</div>` : '<div class="muted" style="font-size:12.5px;margin-top:6px">No shared costs yet — add one above and it will show who owes whom.</div>'}` : `<div class="muted" style="font-size:12.5px">No shared group yet — <button type="button" class="tg-link-btn" onclick="openTripGroupModal()">open Plan together</button> to invite people and split shared costs (requires an account).</div>`}
    </div>`;
    return `<div class="spend-summary" data-testid="spend-summary">
      <div class="arena-metric"><span>Budget total</span><strong>${s ? _esc(fmtMoney(s.budgetTotal)) : '—'}</strong></div>
      <div class="arena-metric"><span>Planned all-in</span><strong>${s ? _esc(fmtMoney(s.plannedAllIn)) : '—'}</strong></div>
      <div class="arena-metric"><span>Actual logged</span><strong>${s ? _esc(fmtMoney(s.actual,{decimals:2})) : '0.00'}</strong></div>
      <div class="arena-metric"><span>Remaining</span><strong>${s ? _esc(fmtMoney(s.remaining,{decimals:2})) : '—'}</strong></div>
    </div>
    <div class="spend-extra" data-testid="spend-extra">
      <div class="arena-metric"><span>End-of-trip forecast</span><strong>${s ? _esc(fmtMoney(s.forecast)) : '—'}</strong></div>
      <div class="arena-metric"><span>Remaining / day${s && s.daysLeft ? ` (${s.daysLeft}d)` : ''}</span><strong>${s ? _esc(fmtMoney(s.dailyAllowance,{decimals:2})) : '—'}</strong></div>
    </div>
    ${s && s.suggestion ? `<div class="review-warning spend-suggestion" data-testid="spend-suggestion"><span>${_esc(s.suggestion)}</span>${s.suggestionPatch ? `<button type="button" class="btn small" id="spendApplySuggestion" onclick="applySpendSuggestion()">Apply saving${s.suggestionDelta ? ` (${_esc(fmtMoney(Math.abs(Number(s.suggestionDelta))))})` : ''}</button>` : ''}</div>` : ''}
    ${(() => {
      const cats = Object.entries((s && s.byCategory) || {}).filter(([, v]) => Number(v) > 0).sort((a, b) => Number(b[1]) - Number(a[1]));
      if (!cats.length) return '';
      const max = Math.max(...cats.map(([, v]) => Number(v)));
      return `<div class="spend-cats" data-testid="spend-categories">${cats.map(([cat, val]) => `<div class="spend-cat-row"><span class="spend-cat-name">${_esc(cat)}</span><span class="spend-cat-bar"><span style="width:${Math.max(6, Math.round(Number(val) / max * 100))}%"></span></span><span class="spend-cat-val">${_esc(fmtMoney(val,{decimals:2}))}</span></div>`).join('')}</div>`;
    })()}
    <div class="spend-quick">
      <input id="spendQuickInput" type="text" placeholder="e.g. Dinner €48 for two, taxi €14" aria-label="Quick add expense">
      <button type="button" class="btn small" id="spendQuickAdd" onclick="quickAddSpend()">Add spend</button>
    </div>
    <div class="spend-toolbar"><button type="button" class="btn small" id="spendCsvBtn" onclick="downloadSpendCsv()">Export CSV</button></div>
    ${splitHtml}
    <div class="spend-list" data-testid="spend-list">${rows || '<div class="muted" style="font-size:12.5px">No expenses logged yet.</div>'}</div>`;
  }

  function _renderSpend() {
    const el = _spendHost();
    if (el) el.innerHTML = _spendHtml();
  }

  async function loadSpendData() {
    const el = _spendHost();
    if (el && !(S._spendUI && S._spendUI.summary)) el.innerHTML = '<div class="muted" style="padding:16px 2px">Loading spend…</div>';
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
    if (typeof OfflineQueue !== 'undefined' && navigator.onLine === false && S._serverTripId) {
      OfflineQueue.enqueue(S._serverTripId, 'expense_draft', { text, spentAt: new Date().toISOString() });
      if (input) input.value = '';
      showToast(typeof i18nT === 'function' ? i18nT('offlineQueue.savedExpense', 'Expense saved offline — will sync when online') : 'Expense saved offline — will sync when online');
      return;
    }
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
        body: JSON.stringify({ amount, currency: (typeof _ccyCode==='function'?_ccyCode():'USD'), category: 'other', note: note || 'Shared expense', paidBy, splitWith }),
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

  // ── Post-trip debrief: deterministic summary + approval-only memory proposals ──
  function _debriefT(k, d) { return typeof i18nT === 'function' ? i18nT(k, d) : d; }

  async function loadDebriefSummary() {
    const el = document.getElementById('debriefSummary');
    if (!el) return;
    const T = _debriefT;
    el.innerHTML = `<div class="muted" style="font-size:12.5px">${_esc(T('debrief.loading', 'Loading your trip debrief…'))}</div>`;
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/debrief`);
      const d = (res && res.debrief) || {};
      const highlights = (d.highlights || []).map(h => `<li>${_esc(typeof uiText === 'function' ? uiText(h) : h)}</li>`).join('');
      const suggestions = (d.suggestions || []).map(s => `<div class="debrief-suggestion" data-debrief-key="${_esc(s.key)}" style="display:flex;gap:8px;align-items:flex-start;justify-content:space-between;border-top:1px solid var(--border);padding:7px 0">
        <div style="min-width:0"><strong style="font-size:13px">${_esc(s.value)}</strong><div class="muted" style="font-size:12px;line-height:1.45">${_esc(s.reason || '')}</div></div>
        <button type="button" class="btn small" data-debrief-propose="${_esc(s.key)}" onclick="proposeDebriefMemory('${_esc(s.key)}', this)">${_esc(T('debrief.propose', 'Propose to remember'))}</button>
      </div>`).join('');
      const statusLine = d.isPast ? T('debrief.past', 'Trip finished') : T('debrief.preview', 'Upcoming trip preview');
      el.innerHTML = `<div style="border:1px solid var(--border);border-radius:12px;padding:10px 12px;background:rgba(255,255,255,.025)">
        <div class="muted" style="font-size:12px;margin-bottom:4px">${_esc(statusLine)} · ${_esc(plural(d.daysCount || 0, 'day'))} · ${_esc(plural(d.itemsCount || 0, 'item'))}</div>
        <div class="muted" style="font-size:12px;line-height:1.5">${_esc(T('debrief.spend', 'Planned {planned} — logged {actual}').replace('{planned}', typeof fmtMoney === 'function' ? fmtMoney((d.spend && d.spend.plannedAllIn) || 0) : ('$' + Number((d.spend && d.spend.plannedAllIn) || 0).toFixed(0))).replace('{actual}', typeof fmtMoney === 'function' ? fmtMoney((d.spend && d.spend.actual) || 0) : ('$' + Number((d.spend && d.spend.actual) || 0).toFixed(0))))}</div>
        ${highlights ? `<ul style="margin:5px 0 7px;padding-inline-start:18px;font-size:12.5px;line-height:1.5">${highlights}</ul>` : ''}
        ${!d.isPast ? `<div class="muted" style="font-size:12px;line-height:1.45;margin-bottom:4px" data-testid="debrief-preview-note">${_esc(T('debrief.previewNote', 'Preview only — log expenses or come back after the trip for post-trip insights.'))}</div>` : ''}
        <div class="muted" style="font-size:12px;line-height:1.4;margin-bottom:4px">${_esc(T('debrief.note', 'Suggestions become pending memory proposals; nothing changes until you approve them in Assistant.'))}</div>
        <div data-testid="debrief-suggestions">${suggestions || `<div class="muted" style="font-size:12.5px" data-testid="debrief-no-suggestions">${_esc(d.isPast ? T('debrief.noSuggestions', 'No new suggestions right now.') : T('debrief.previewNoSuggestions', 'Memory suggestions appear after the trip is complete.'))}</div>`}</div>
        <div id="debriefSummaryMsg" class="muted" style="font-size:12px;margin-top:4px" role="status"></div>
      </div>`;
    } catch (e) {
      el.innerHTML = `<div class="muted" style="font-size:12.5px">${_esc(T('debrief.unavailable', 'Debrief is unavailable right now — save the trip first or try again.'))}</div>`;
    }
  }

  async function proposeDebriefMemory(key, btn) {
    const msg = document.getElementById('debriefSummaryMsg');
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      await window.TripLibrary.api(`/trips/${tripId}/debrief/memory`, {
        method: 'POST', body: JSON.stringify({ key }),
      });
      if (btn) { btn.disabled = true; btn.textContent = _debriefT('debrief.proposed', 'Proposal created'); }
      const text = _debriefT('debrief.proposedNote', 'Proposal created — approve or dismiss it in Assistant → Proposals.');
      if (msg) msg.textContent = text;
      showToast(text);
    } catch (e) { showToast(e.message || 'Could not create memory proposal', 'error'); }
  }

  function openDebriefModal() {
    openModal('debriefModal');
    loadDebriefSummary();
    setTimeout(() => { const el = document.getElementById('debriefOpenMemoryBtn') || document.querySelector('#debriefModal .settings-close'); if (el) el.focus(); }, 80);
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
  // Travel memory now renders inline in Settings → Travel memory.
  function openMemoryModal() {
    if (typeof showSettingsModal === 'function' && typeof settingsSelectPane === 'function') {
      showSettingsModal();
      settingsSelectPane('memory');
    } else if (typeof loadMemories === 'function') {
      loadMemories();
    }
  }
  function closeMemoryModal() { if (typeof closeSettingsModal === 'function') closeSettingsModal(); }

  function _memHtml() {
    const u = memUI();
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    const rows = (u.list || []).map(m => {
      const keyLabel = MEM_LABEL[m.key] ? _u(MEM_LABEL[m.key]) : m.key;
      const confLine = `${keyLabel} · ${_u("confidence")} ${Math.round((m.confidence || 0) * 100)}%${m.userEdited ? ' · ' + _u("edited") : ''}`;
      return `<div class="memory-row${m.enabled ? '' : ' disabled'}" data-memory-id="${_esc(m.id)}" data-memory-key="${_esc(m.key)}">
      <div class="memory-row-main"><strong>${_esc(_u(m.value))}</strong><div class="muted">${_esc(confLine)}</div></div>
      <div class="memory-row-actions">
        <button type="button" class="btn small memory-toggle" onclick="toggleMemory('${_esc(m.id)}', ${m.enabled ? 'false' : 'true'})">${_esc(m.enabled ? _u('On') : _u('Off'))}</button>
        <button type="button" class="btn small memory-delete" onclick="deleteMemoryItem('${_esc(m.id)}')">${_esc(_u('Delete'))}</button>
      </div>
    </div>`;
    }).join('');
    const applied = (u.appliedKeys || []).filter(k => MEM_LABEL[k]);
    const appliedHtml = applied.length
      ? `<div class="memory-applied" data-testid="memory-applied"><div class="muted memory-applied-label">${_esc(_u('Applied to new plans'))}</div><div class="memory-applied-chips">${applied.map(k => `<span class="chip">${_esc(_u(MEM_LABEL[k]))}</span>`).join('')}</div></div>`
      : '';
    return `${appliedHtml}
      <div class="memory-list" data-testid="memory-list">${rows || `<div class="muted">${_esc(_u('No saved memories yet.'))}</div>`}</div>
      <div class="memory-add">
        <input id="memoryNewValue" type="text" placeholder="${_esc(_u('Add a preference (e.g. Prefer quiet hotels)'))}" aria-label="${_esc(_u('New memory'))}">
        <button type="button" class="btn small primary" id="memoryAddBtn" onclick="addMemoryItem()">${_esc(_u('Add memory'))}</button>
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

  window.loadMemoryDefaults = loadMemoryDefaults;

  async function loadMemories() {
    const el = document.getElementById('memoryContent');
    const loadingText = typeof uiText === 'function' ? uiText('Loading memories…') : 'Loading memories…';
    if (el) el.innerHTML = `<div class="muted memory-inline-loading">${_esc(loadingText)}</div>`;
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
  window.renderOfflineCalendarPanel = renderOfflineCalendarPanel;
  window.renderCalendarSyncPanel = renderCalendarSyncPanel;
  window.ensureCalendarSyncInline = ensureCalendarSyncInline;
  window.renderSpendInlineBody = renderSpendInlineBody;
  window.loadSpendData = loadSpendData;
  window.downloadOfflinePack = downloadOfflinePack;
  window.downloadRegionManifest = downloadRegionManifest;
  window.proposeDebriefMemory = proposeDebriefMemory;
  window.downloadTripIcs = downloadTripIcs;
  window.openCalendarSync = openCalendarSync;
  window.addCalendarConnection = addCalendarConnection;
  window.syncCalendarConnection = syncCalendarConnection;
  window.deleteCalendarConnection = deleteCalendarConnection;
  window.closeCalendarSync = closeCalendarSync;
  window.loadCalendarFile = loadCalendarFile;
  window.scanCalendarIcs = scanCalendarIcs;
  window.applyCalendarMatch = applyCalendarMatch;
  window.dismissCalendarMatch = dismissCalendarMatch;
  window.copyCalendarFeed = copyCalendarFeed;
  window.rotateCalendarFeed = rotateCalendarFeed;
  window.openSpendModal = openSpendModal;
  window.closeSpendModal = closeSpendModal;
  window.quickAddSpend = quickAddSpend;
  window.addSharedSpend = addSharedSpend;
  window.deleteSpend = deleteSpend;
  window.downloadSpendCsv = downloadSpendCsv;
  window.applySpendSuggestion = applySpendSuggestion;
  window.openMemoryModal = openMemoryModal;
  window.closeMemoryModal = closeMemoryModal;
  window.loadMemories = loadMemories;
  window.openDebriefModal = openDebriefModal;
  window.loadDebriefSummary = loadDebriefSummary;
  window.closeDebriefModal = closeDebriefModal;
  window.saveDebriefMemory = saveDebriefMemory;
  window.toggleMemory = toggleMemory;
  window.deleteMemoryItem = deleteMemoryItem;
  window.addMemoryItem = addMemoryItem;
})();
