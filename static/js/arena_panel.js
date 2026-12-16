/* ── S2 Plan Arena — live Quick vs Deep comparison for the current trip ── */
(function () {
  function ui() {
    if (!S._arenaUI) S._arenaUI = { running: false, workflow: [], arena: null, error: null, busy: false, steps: [], startedAt: null, cancelled: false, controller: null, _timer: null };
    return S._arenaUI;
  }
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k, d) { return typeof i18nT === "function" ? i18nT(k, d) : d; }
  function _u(s) { return typeof uiText === "function" ? uiText(s) : s; }
  function _fmtElapsed(sec) {
    const s = Math.max(0, Math.round(sec || 0));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }
  function _tickArenaElapsed(u) {
    const el = document.getElementById('arenaElapsed');
    if (el && u && u.startedAt) el.textContent = _fmtElapsed((Date.now() - u.startedAt) / 1000);
  }
  function _startArenaTimer(u) {
    _stopArenaTimer(u);
    u._timer = setInterval(() => _tickArenaElapsed(u), 500);
  }
  function _stopArenaTimer(u) {
    if (u && u._timer) { clearInterval(u._timer); u._timer = null; }
  }

  function renderArenaPanel() {
    const u = ui();
    return `<div class="card arena-bar" id="arenaBar" data-testid="arena-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${esc(_t("summary.planArena", "Quick vs Deep"))}</div>
          <div class="muted review-sub">${esc(_t("arena.sub", "Runs Quick Planning and Deep Planning live on this trip — real time, token usage and results. Your trip is not changed."))}</div>
        </div>
        <div class="arena-head-actions">
          <button type="button" class="btn small" id="arenaRunBtn" onclick="runPlanArena()" ${u.running || u.busy ? 'disabled' : ''}>${esc(_t("arena.showReplay", "Run live comparison"))}</button>
          <button type="button" class="btn small" id="arenaStopBtn" onclick="stopPlanArena()" ${u.running ? '' : 'hidden'}>${esc(_t("arena.stop", "Stop"))}</button>
        </div>
      </div>
      <div id="arenaStatus" aria-live="polite">${_arenaStatusHtml()}</div>
    </div>`;
  }

  function _fmtMs(ms) {
    if (ms == null) return '—';
    return ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`;
  }

  function _wfHtml(events) {
    if (!events || !events.length) return '';
    return `<div class="workflow-canvas" data-testid="workflow-canvas">
      <div class="workflow-title">${esc(_t("arena.liveWorkflowTitle", "Live engine runs"))}</div>
      <div class="workflow-nodes">
        ${events.map(w => `<div class="workflow-node status-${_esc(w.status)}" data-agent-id="${_esc(w.agentId)}">
          <div class="workflow-node-top"><span class="workflow-dot"></span><span class="workflow-name">${esc(_u(w.agentName || w.agentId))}</span><span class="workflow-status">${esc(_u(w.status))}</span></div>
          <div class="workflow-summary">${esc(_u(w.summary || ''))}</div>
        </div>`).join('')}
      </div>
    </div>`;
  }

  function _engineError(kind, err) {
    const code = err && err.code;
    if (kind === 'quick' && code === 'missing_key') {
      return _t("arena.quickMissingKey", "Quick Planning is unavailable: no model API key. Add one in Settings → Quick Planning.");
    }
    if (kind === 'deep' && code === 'gateway_unavailable') {
      return _t("arena.deepUnavailable", "Deep Planning is unavailable: the local JiuwenSwarm gateway is not reachable. Start it and try again.");
    }
    if (kind === 'deep' && code === 'gateway_busy') {
      return _t("arena.deepBusy", "Deep Planning is busy: the local JiuwenSwarm gateway queue is full. Wait a moment and try again.");
    }
    const prefix = kind === 'quick'
      ? _t("arena.quickFailed", "Quick Planning failed")
      : _t("arena.deepFailed", "Deep Planning failed");
    const detail = (err && (err.message || '')) || '';
    return detail ? `${prefix}: ${_u(detail)}` : prefix;
  }

  function _checkLabel(c) {
    switch (c && c.key) {
      case 'validJson': return _t("arena.check.validJson", "Valid JSON plan");
      case 'coversDays': return _t("arena.check.coversDays", "All trip days covered");
      case 'withinBudget': return _t("arena.check.withinBudget", "Within budget");
      default: return c && c.key ? String(c.key) : '';
    }
  }

  function _checkDetail(c) {
    if (!c) return '';
    if (c.key === 'coversDays') return `${c.actual ?? 0}/${c.expected ?? 0}`;
    if (c.key === 'withinBudget') {
      const cost = c.cost != null ? `$${Number(c.cost).toLocaleString()}` : '—';
      const budget = c.budget != null ? ` / $${Number(c.budget).toLocaleString()}` : '';
      return cost + budget;
    }
    return c.passed ? _t("arena.pass", "Passed") : _t("arena.fail", "Not met");
  }

  function _metricsCard(title, data, kind) {
    const ok = data && data.status === 'ok';
    if (!ok) {
      const badge = (data && data.status === 'unavailable')
        ? _t("arena.unavailable", "Unavailable")
        : _t("arena.failed", "Failed");
      return `<div class="arena-card arena-card-offline" data-testid="arena-card-${kind}">
        <div class="arena-card-head"><strong>${esc(_t(title === 'Quick Planning' ? "arena.quick" : "arena.deep", title))}</strong><span class="arena-badge arena-badge-warn">${esc(badge)}</span></div>
        <div class="arena-card-error">${esc(_engineError(kind, { code: data && data.code, message: data && data.error }))}</div>
      </div>`;
    }
    const tokens = data.tokensReported && data.tokens != null ? `${Number(data.tokens).toLocaleString()} ${_u("tokens")}` : `— ${_u("tokens")}`;
    const cost = data.costReported && data.costUsd != null ? `$${data.costUsd}` : `— ${_u("cost")}`;
    const checks = data.checks || [];
    const met = checks.filter(c => c.passed).length;
    const badge = [data.engine ? _u(data.engine) : '', data.model || ''].filter(Boolean).join(' · ');
    return `<div class="arena-card" data-testid="arena-card-${kind}">
      <div class="arena-card-head"><strong>${esc(_t(title === 'Quick Planning' ? "arena.quick" : "arena.deep", title))}</strong>${badge ? `<span class="arena-badge">${esc(badge)}</span>` : ''}</div>
      <div class="arena-metric"><span>${esc(_u("Elapsed"))}</span><strong>${_fmtMs(data.elapsedMs)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Usage"))}</span><strong>${esc(tokens)} · ${esc(cost)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Tool calls"))}</span><strong>${esc(data.toolCalls ?? 0)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Checks passed"))}</span><strong>${met}/${checks.length}</strong></div>
      ${checks.length ? `<div class="arena-checks">${checks.map(c => `<div class="arena-check-row ${c.passed ? 'is-pass' : 'is-fail'}">
        <span class="arena-check-icon" aria-hidden="true">${c.passed ? '✓' : '✕'}</span>
        <span class="arena-check-label">${esc(_checkLabel(c))}</span>
        <span class="arena-check-detail">${esc(_checkDetail(c))}</span>
      </div>`).join('')}</div>` : ''}
    </div>`;
  }

  function _resultCard(title, kind, res, score, err) {
    const label = _t(title === 'Quick Planning' ? "arena.quick" : "arena.deep", title);
    if (!score || score.status !== 'ok') {
      return `<div class="arena-result-card arena-result-card-offline" data-testid="arena-result-${kind}">
        <div class="arena-result-card-head"><strong>${esc(label)}</strong><span class="arena-badge arena-badge-warn">${esc(_t("arena.noResultShort", "No result"))}</span></div>
        <div class="arena-result-error">${esc(_engineError(kind, err || { code: score && score.code, message: score && score.error }))}</div>
      </div>`;
    }
    if (!res) {
      return `<div class="arena-result-card" data-testid="arena-result-${kind}">
        <div class="arena-result-card-head"><strong>${esc(label)}</strong><span class="arena-badge">${esc(_t("arena.noResultShort", "No result"))}</span></div>
        <div class="arena-result-error">${esc(_t("arena.noResult", "No usable plan returned"))}</div>
      </div>`;
    }
    if (!res.parsed) {
      return `<div class="arena-result-card" data-testid="arena-result-${kind}">
        <div class="arena-result-card-head"><strong>${esc(label)}</strong><span class="arena-badge arena-badge-warn">${esc(_t("arena.invalidOutput", "Invalid JSON"))}</span></div>
        <div class="arena-result-error">${esc(_t("arena.parseError", "The engine answered, but not with a usable itinerary JSON."))}</div>
        ${res.snippet ? `<pre class="arena-result-snippet">${esc(res.snippet)}</pre>` : ''}
      </div>`;
    }
    const costLine = res.totalEstimatedCost != null
      ? `<div class="arena-result-cost"><span>${esc(_u("Estimated total"))}</span><strong>${typeof fmtMoney === 'function' ? fmtMoney(res.totalEstimatedCost) : '$' + Number(res.totalEstimatedCost).toLocaleString()}</strong></div>`
      : '';
    const days = (res.days || []).map(d => `<div class="arena-result-day">
      <div class="arena-result-day-head"><span class="arena-day-num">${esc(_t("arena.day", "Day"))} ${esc(d.day)}</span><strong>${esc(d.title || '')}</strong><span class="muted">${esc((d.itemCount || (d.items || []).length))} ${_esc((d.itemCount || (d.items || []).length) === 1 ? _u("stop") : _u("stops"))}</span></div>
      <div class="arena-result-day-items">${(d.items || []).map(x => `<span class="arena-result-item">${esc(x)}</span>`).join('')}</div>
    </div>`).join('');
    return `<div class="arena-result-card" data-testid="arena-result-${kind}">
      <div class="arena-result-card-head"><strong>${esc(label)}</strong><span class="arena-badge">${esc(_t("arena.actualResult", "Actual result"))}</span></div>
      ${res.title ? `<div class="arena-result-title">${esc(res.title)}</div>` : ''}
      ${res.summary ? `<div class="arena-result-summary">${esc(res.summary)}</div>` : ''}
      ${costLine}
      ${days ? `<div class="arena-result-days">${days}</div>` : ''}
    </div>`;
  }

  function _verdictText(a) {
    const v = a.verdict || {};
    const total = v.total || 0;
    switch (v.kind) {
      case 'deep_more':
        return `${_t("arena.verdict.deepMore", "Deep Planning passed more checks on this trip")} (${v.deepMet}/${total} vs ${v.quickMet}/${total}).`;
      case 'quick_more':
        return `${_t("arena.verdict.quickMore", "Quick Planning passed more checks on this trip")} (${v.quickMet}/${total} vs ${v.deepMet}/${total}).`;
      case 'tie':
        return `${_t("arena.verdict.tie", "Both engines passed the same number of checks on this trip")} (${v.quickMet}/${total} vs ${v.deepMet}/${total}).`;
      case 'only_quick':
        return _t("arena.verdict.onlyQuick", "Deep Planning could not run, so only Quick Planning's real result is shown.");
      case 'only_deep':
        return _t("arena.verdict.onlyDeep", "Quick Planning could not run, so only Deep Planning's real result is shown.");
      case 'none':
        return _t("arena.verdict.none", "Neither engine could complete this run. See the messages above.");
      default:
        return _u(a.deepWin || '');
    }
  }

  function _arenaStatusHtml() {
    const u = ui();
    if (u.running) {
      const steps = (u.steps && u.steps.length) ? u.steps : [{ name: _t("arena.runningLive", "Running live comparison…"), status: "running" }];
      const elapsed = u.startedAt ? (Date.now() - u.startedAt) / 1000 : 0;
      return `<div class="review-progress arena-progress" data-testid="arena-progress">
        <div class="arena-progress-head">
          <div class="replan-progress-line"><span class="replan-step-dot"></span><span>${esc(_t("arena.runningLive", "Running live comparison…"))}</span></div>
          <strong class="arena-elapsed" id="arenaElapsed" aria-label="${esc(_t("arena.elapsedLabel", "Elapsed time"))}">${_fmtElapsed(elapsed)}</strong>
        </div>
        <div class="arena-steps">
          ${steps.map(s => {
            const st = s.status || 'running';
            const ms = s.elapsedMs != null ? ` · ${_fmtMs(s.elapsedMs)}` : '';
            let stateLabel;
            if (st === 'running') stateLabel = _t("arena.stepRunning", "working…");
            else if (st === 'done') stateLabel = _t("arena.stepDone", "done") + ms;
            else if (s.engineStatus === 'unavailable') stateLabel = _t("arena.stepUnavailable", "unavailable") + ms;
            else stateLabel = _t("arena.stepError", "failed") + ms;
            return `<div class="replan-step ${esc(st)} arena-step" data-arena-step="${esc(s.key || '')}">
              <span class="replan-step-dot"></span><span class="arena-step-name">${esc(s.name || '')}</span><span class="arena-step-state">${esc(stateLabel)}</span>
            </div>`;
          }).join('')}
        </div>
        <div class="muted arena-progress-hint">${esc(_t("arena.progressHint", "Both engines run in parallel. Quick Planning usually takes 20–90 seconds; Deep Planning can take a few minutes. You can stop at any time — stopping aborts the calls and saves no results."))}</div>
      </div>`;
    }
    if (u.busy) return `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> ${esc(_t("arena.working", "Working…"))}</div></div>`;
    if (u.cancelled) return `<div class="review-result conflict arena-stopped" role="status" data-testid="arena-stopped"><div class="review-result-title">${esc(_t("arena.stoppedTitle", "Comparison stopped"))}</div><div class="review-result-text">${esc(_t("arena.stoppedNote", "The run was cancelled. In-flight engine calls are aborted and no results were saved."))}</div></div>`;
    if (u.error) return `<div class="review-result conflict" role="alert" data-testid="arena-error"><div class="review-result-title">${esc(_t("arena.errorTitle", "Could not complete comparison"))}</div><div class="review-result-text">${esc(u.error.message || _t("arena.errorRetry", "Try again."))}</div></div>`;
    const a = u.arena;
    if (!a) return '';
    const sc = a.scorecard || {};
    return `<div class="arena-result" data-testid="arena-result" data-source="${esc(a.source || 'live')}">
      <div class="arena-live-head">
        <span class="arena-replay-badge">${esc(_t("arena.liveBadge", "Live run on this trip"))}${a.tripTitle ? ` · ${esc(a.tripTitle)}` : ''}</span>
        <span class="arena-replay-note" data-testid="arena-live-note">${esc(_t("arena.liveNote", "Actual results from the configured engines. Your trip stays unchanged."))}</span>
      </div>
      ${_wfHtml(a.workflow || u.workflow)}
      <div class="arena-cards">
        ${_metricsCard('Quick Planning', sc.quick || {}, 'quick')}
        ${_metricsCard('Deep Planning', sc.deep || {}, 'deep')}
      </div>
      <div class="arena-win">${esc(_verdictText(a))}</div>
      <div class="arena-results-title">${esc(_t("arena.resultsTitle", "What each engine produced"))}</div>
      <div class="arena-results-grid">
        ${_resultCard('Quick Planning', 'quick', a.results && a.results.quick, sc.quick, a.errors && a.errors.quick)}
        ${_resultCard('Deep Planning', 'deep', a.results && a.results.deep, sc.deep, a.errors && a.errors.deep)}
      </div>
    </div>`;
  }

  function _refreshArena() {
    const el = document.getElementById('arenaStatus');
    if (el) {
      el.innerHTML = _arenaStatusHtml();
      if (typeof translateDom === 'function') translateDom(el);
    }
    const btn = document.getElementById('arenaRunBtn');
    const stopBtn = document.getElementById('arenaStopBtn');
    const u = ui();
    if (btn) btn.disabled = !!(u.running || u.busy);
    if (stopBtn) stopBtn.hidden = !u.running;
  }

  function stopPlanArena(silent) {
    const u = ui();
    if (!u.running && !u.controller) return;
    u.cancelled = true;
    u.running = false;
    u.workflow = [];
    u.steps = [];
    u.arena = null;
    u.error = null;
    _stopArenaTimer(u);
    if (u.controller) {
      try { u.controller.abort(); } catch (_) {}
      u.controller = null;
    }
    _refreshArena();
  }

  async function runPlanArena() {
    const u = ui();
    if (u.running || u.busy) return;
    _stopArenaTimer(u);
    u.running = true; u.cancelled = false; u.startedAt = Date.now();
    u.workflow = []; u.steps = []; u.arena = null; u.error = null;
    u.controller = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    _startArenaTimer(u);
    _refreshArena();
    let tripId;
    try { tripId = await window._tripEnsureBackend(); }
    catch (e) {
      if (!u.cancelled) { u.running = false; u.error = { message: e.message || 'Local library unavailable' }; }
      _stopArenaTimer(u); _refreshArena(); return;
    }
    if (u.cancelled) { _stopArenaTimer(u); _refreshArena(); return; }
    try {
      const opts = {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tripId, language: (typeof getLocale === 'function' ? getLocale() : (S.locale || 'en')) }),
      };
      if (u.controller) opts.signal = u.controller.signal;
      const res = await fetch('/api/travel/arena/stream', opts);
      if (!res.ok) {
        let data = null; try { data = await res.json(); } catch (_) {}
        throw new Error((data && data.error && data.error.message) || 'Arena request failed');
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let gotArena = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if (u.cancelled) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim(); buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (u.cancelled) break;
          if (evt.type === 'step') {
            const key = evt.key || evt.name;
            const existing = u.steps.find(s => (s.key || s.name) === key);
            if (existing) {
              existing.status = evt.status || 'done';
              if (evt.elapsedMs != null) existing.elapsedMs = evt.elapsedMs;
              if (evt.engineStatus) existing.engineStatus = evt.engineStatus;
            } else {
              u.steps.push({ key, name: evt.name || 'Running…', status: evt.status || 'running', elapsedMs: evt.elapsedMs, engineStatus: evt.engineStatus });
            }
            _refreshArena();
          } else if (evt.type === 'workflow') {
            u.workflow.push(evt); _refreshArena();
          } else if (evt.type === 'arena') {
            u.arena = evt; u.workflow = evt.workflow || u.workflow; u.running = false; gotArena = true; _refreshArena();
          } else if (evt.type === 'error') {
            u.error = { message: evt.message || 'Arena failed' }; u.running = false; _refreshArena();
          } else if (evt.type === 'done') {
            u.running = false; _refreshArena();
          }
        }
      }
      if (!gotArena && u.running && !u.cancelled) { u.running = false; u.error = { message: 'Comparison stream ended early.' }; _refreshArena(); }
    } catch (e) {
      if (!u.cancelled && !(e && e.name === 'AbortError')) {
        u.running = false; u.error = { message: e.message || 'Arena request failed' }; _refreshArena();
      }
    } finally {
      _stopArenaTimer(u);
      u.controller = null;
      if (u.cancelled) _refreshArena();
    }
  }

  window.renderArenaPanel = renderArenaPanel;
  window.runPlanArena = runPlanArena;
  window.stopPlanArena = stopPlanArena;
  window.arenaCancelIfRunning = function () { if (ui().running) stopPlanArena(true); };
  window.addEventListener('pagehide', () => { if (ui().running && ui().controller) { try { ui().controller.abort(); } catch (_) {} } });
  window.mergeArenaDay = function () {};
})();
