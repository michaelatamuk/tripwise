/* ── S2 Plan Arena + workflow/critic metrics panel ────────────────── */
(function () {
  function ui() {
    if (!S._arenaUI) S._arenaUI = { running: false, workflow: [], arena: null, error: null, busy: false };
    return S._arenaUI;
  }
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function _t(k, d) { return typeof i18nT === "function" ? i18nT(k, d) : d; }
  function _u(s) { return typeof uiText === "function" ? uiText(s) : s; }

  function renderArenaPanel() {
    const u = ui();
    return `<div class="card arena-bar" id="arenaBar" data-testid="arena-bar">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">Plan Arena</div>
          <div class="muted review-sub">${esc(_t("arena.sub", "A recorded example of Quick Planning vs Deep Planning on a sample trip. It replays saved benchmark results — it does not run live Deep agents."))}</div>
        </div>
        <button type="button" class="btn small" id="arenaRunBtn" onclick="runPlanArena()" ${u.running || u.busy ? 'disabled' : ''}>${esc(_t("arena.showReplay", "Show replayed comparison"))}</button>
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
      <div class="workflow-title">${esc(_u("Orchestration · Critic loop"))}</div>
      <div class="workflow-nodes">
        ${events.map(w => `<div class="workflow-node status-${_esc(w.status)}" data-agent-id="${_esc(w.agentId)}">
          <div class="workflow-node-top"><span class="workflow-dot"></span><span class="workflow-name">${esc(_u(w.agentName || w.agentId))}</span><span class="workflow-status">${esc(_u(w.status))}</span></div>
          <div class="workflow-summary">${esc(_u(w.summary || ''))}</div>
        </div>`).join('')}
      </div>
    </div>`;
  }

  function _metricsCard(title, data, badge) {
    const tokens = data.tokensReported && data.tokens != null ? `${data.tokens.toLocaleString()} ${_u("tokens")}` : `— ${_u("tokens")}`;
    const cost = data.costReported && data.costUsd != null ? `$${data.costUsd}` : `— ${_u("cost")}`;
    const constraints = data.constraintsMet || {};
    const okCount = Object.values(constraints).filter(Boolean).length;
    return `<div class="arena-card">
      <div class="arena-card-head"><strong>${esc(_u(title))}</strong>${badge ? `<span class="arena-badge">${esc(_u(badge))}</span>` : ''}</div>
      <div class="arena-metric"><span>${esc(_u("Elapsed"))}</span><strong>${_fmtMs(data.elapsedMs)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Usage"))}</span><strong>${esc(tokens)} · ${esc(cost)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Critic revisions"))}</span><strong>${esc(data.criticRevisions ?? 0)}</strong></div>
      <div class="arena-metric"><span>${esc(_u("Constraints met"))}</span><strong>${okCount}/${Object.keys(constraints).length || 0}</strong></div>
    </div>`;
  }

  function _arenaStatusHtml() {
    const u = ui();
    if (u.running) return `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> ${esc(_u("Running Quick and Deep benchmark…"))}</div></div>`;
    if (u.busy) return `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> ${esc(_u("Merging chosen day…"))}</div></div>`;
    if (u.error) return `<div class="review-result conflict" role="alert" data-testid="arena-error"><div class="review-result-title">${esc(_u("Could not complete comparison"))}</div><div class="review-result-text">${esc(u.error.message || _u("Try again."))}</div></div>`;
    const a = u.arena;
    if (!a) return '';
    const sc = a.scorecard || {};
    return `<div class="arena-result" data-testid="arena-result">
      <div class="arena-replay-badge">${esc(_u(a.label || 'Replayed benchmark'))}</div>
      <div class="arena-replay-note" data-testid="arena-replay-note">${esc(_t("arena.replayNote", "Saved benchmark results from a fixed sample trip — this is a replay, not a new Deep Planning run."))}</div>
      ${_wfHtml(u.workflow)}
      <div class="arena-cards">
        ${_metricsCard('Quick Planning', sc.quick || {}, 'fast')}
        ${_metricsCard('Deep Planning', sc.deep || {}, 'critic revision')}
      </div>
      <div class="arena-win">${esc(_u(a.deepWin || ''))}</div>
      <div class="replan-actions">
        <button type="button" class="btn small" id="arenaMergeBtn" onclick="mergeArenaDay()">${esc(_u("Merge Deep Day 2"))}</button>
      </div>
    </div>`;
  }

  function _refreshArena() {
    const el = document.getElementById('arenaStatus');
    if (el) el.innerHTML = _arenaStatusHtml();
    const btn = document.getElementById('arenaRunBtn');
    const u = ui();
    if (btn) btn.disabled = !!(u.running || u.busy);
  }

  async function runPlanArena() {
    const u = ui();
    if (u.running || u.busy) return;
    u.running = true; u.workflow = []; u.arena = null; u.error = null;
    _refreshArena();
    let tripId;
    try { tripId = await window._tripEnsureBackend(); }
    catch (e) { u.running = false; u.error = { message: e.message || 'Local library unavailable' }; _refreshArena(); return; }
    try {
      const res = await fetch('/api/travel/arena/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tripId }),
      });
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
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim(); buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (evt.type === 'workflow') { u.workflow.push(evt); _refreshArena(); }
          else if (evt.type === 'arena') { u.arena = evt; u.running = false; gotArena = true; _refreshArena(); }
          else if (evt.type === 'error') { u.error = { message: evt.message || 'Arena failed' }; u.running = false; _refreshArena(); }
          else if (evt.type === 'done') { u.running = false; _refreshArena(); }
        }
      }
      if (!gotArena && u.running) { u.running = false; u.error = { message: 'Benchmark stream ended early.' }; _refreshArena(); }
    } catch (e) {
      u.running = false; u.error = { message: e.message || 'Arena request failed' }; _refreshArena();
    }
  }

  async function mergeArenaDay() {
    const u = ui();
    if (u.busy || !u.arena || !S._serverTripId) return;
    u.busy = true; u.error = null; _refreshArena();
    const backupS = JSON.parse(JSON.stringify(S));
    try {
      // Local mirror for the canonical sample v2 IDs is a no-op on legacy samples;
      // the backend validates and applies the merge patch to the canonical trip.
      const res = await window.TripLibrary.api(`/trips/${S._serverTripId}/arena/merge`, {
        method: 'POST',
        body: JSON.stringify({
          baseRunId: (u.arena.runs && u.arena.runs[0] && u.arena.runs[0].id) || 'arena-deep-fixture',
          pickByDay: { "1": { source: "deep" } },
          baseRevisionSeq: S._serverRevisionSeq,
          legacySnapshot: _compactSnapshot(),
        }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (window._refreshRichLegacyView) await window._refreshRichLegacyView();
      window._updateSavedSnapshot();
      u.busy = false;
      showToast('Merged Deep Planning fix for Day 2');
      render();
    } catch (e) {
      Object.keys(S).forEach(k => { if (!(k in backupS)) delete S[k]; });
      Object.assign(S, backupS);
      u.busy = false;
      u.error = { message: (e && e.message) || 'No mergeable difference for this sample trip.' };
      _refreshArena();
    }
  }

  window.renderArenaPanel = renderArenaPanel;
  window.runPlanArena = runPlanArena;
  window.mergeArenaDay = mergeArenaDay;
})();
