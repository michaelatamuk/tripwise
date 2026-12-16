/* ── S6 Tradeoff Interrupts demo ───────────────────────────────────────────── */
(function () {
  function ui() {
    if (!S._decisionUI) S._decisionUI = { running: false, request: null, history: [], done: false, error: null, decisions: [] };
    return S._decisionUI;
  }
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _u(s) { return typeof uiText === "function" ? uiText(s) : s; }
  function _host() {
    return document.getElementById('tradeoffInlineContent') || document.getElementById('decisionContent');
  }

  function _bodyHtml() {
    const u = ui();
    if (u.error) {
      return `<div class="review-result conflict" role="alert"><div class="review-result-title">${esc(_u("Tradeoff demo failed"))}</div><div class="review-result-text">${_esc(u.error)}</div></div>`;
    }
    const req = u.request;
    let body = '';
    if (req) {
      const opts = (req.options || []).map(o => {
        const imp = o.impacts || {};
        const bits = [];
        if (imp.money) bits.push(`${imp.money > 0 ? '+' : '−'}${typeof fmtMoney === 'function' ? fmtMoney(Math.abs(imp.money)) : ('$' + Math.abs(imp.money))}`);
        if (imp.timeMin) bits.push(`${imp.timeMin > 0 ? '+' : '-'}${Math.abs(Math.round(imp.timeMin / 60 * 10) / 10)}h`);
        if (imp.note) bits.push(_u(imp.note));
        return `<button type="button" class="decision-option" data-decision-option="${_esc(o.id)}" onclick="chooseTradeoff('${_esc(o.id)}')">
          <span class="decision-option-label">${esc(_u(o.label))}</span>
          <span class="muted decision-option-impact">${_esc(bits.join(' · '))}</span>
        </button>`;
      }).join('');
      body = `<div class="decision-card" data-testid="decision-card">
        <div class="today-demo-badge">${esc(_u("Ask before committing"))}</div>
        <div class="decision-prompt">${esc(_u(req.prompt))}</div>
        <div class="decision-options">${opts}</div>
      </div>`;
    } else if (u.running) {
      body = `<div class="review-progress"><div class="review-progress-line"><span class="replan-step-dot"></span> ${esc(_u("Preparing next tradeoff."))}</div></div>`;
    }
    const hist = (u.history || []).map(h => `<div class="decision-history-item"><span class="muted">${esc(_u(h.status || 'chosen'))}</span> — ${esc(_u(h.prompt))} → <strong>${esc(_u(h.label || h.choiceId || ''))}</strong>${h.applied && h.applied.status === 'applied' ? ` <span class="chip">${esc(_u("Applied · rev #" + (_esc(h.applied.revisionSeq) || '')))}</span>` : (h.applied && h.applied.status === 'failed' ? ` <span class="muted">(${esc(_u("not applied"))}: ${_esc(h.applied.error || 'error')})</span>` : '')}</div>`).join('');
    const appliedCount = (u.history || []).filter(h => h.applied && h.applied.status === 'applied').length;
    const doneLine = `${plural(u.history.length, "decision")} resolved · ${plural(appliedCount, "plan change")} applied via Patch Engine. Max 2 gates per run.`;
    const done = u.done ? `<div class="review-result applied" data-testid="decision-done"><div class="review-result-title">${esc(_u("Tradeoff decisions recorded"))}</div><div class="review-result-text">${esc(_u(doneLine))}</div></div>` : '';
    return `${body}${hist ? `<div class="decision-history">${hist}</div>` : ''}${done}`;
  }

  function _renderDecision() {
    const el = _host();
    if (!el) return;
    el.innerHTML = _bodyHtml();
    if (typeof translateDom === 'function') translateDom(el);
  }

  function _reset() {
    S._decisionUI = { running: true, request: null, history: [], done: false, error: null, decisions: [] };
  }

  function openTradeoffDemo() {
    _reset();
    openModal('decisionModal');
    _renderDecision();
    _runDecisionDemo();
  }

  function startTradeoffInline() {
    const u = S._decisionUI;
    if (u && u.running) return;
    _reset();
    _renderDecision();
    _runDecisionDemo();
  }

  async function _runDecisionDemo() {
    const u = ui();
    try {
      const tripId = await window._tripEnsureBackend();
      const res = await fetch('/api/travel/decision-demo/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tripId, gates: 2 }),
      });
      if (!res.ok) throw new Error('Decision stream failed (' + res.status + ')');
      const reader = res.body.getReader(); const decoder = new TextDecoder(); let buffer = '';
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true }); let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, idx).trim(); buffer = buffer.slice(idx + 1);
          if (!line.startsWith('data: ')) continue;
          let evt; try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (evt.type === 'decision.request') {
            u.request = evt;
            u._activePrompt = evt.prompt;
            u._activeOptions = evt.options || [];
            _renderDecision();
          } else if (evt.type === 'decision.resolved') {
            const reqLabel = (u._activeOptions || []).find(o => o.id === evt.choiceId);
            const prompt = u._activePrompt || '';
            const appliedInfo = evt.applied || null;
            u.history.push({ prompt, choiceId: evt.choiceId, label: reqLabel ? reqLabel.label : evt.label, status: evt.status, applied: appliedInfo });
            if (appliedInfo && appliedInfo.status === 'applied' && appliedInfo.patch && !S._richDemo && window._applyOpsToLegacy) {
              try { window._applyOpsToLegacy(appliedInfo.patch.ops || []); if (window._updateSavedSnapshot) window._updateSavedSnapshot(); } catch (_) {}
            }
            u.request = null; u._activePrompt = ''; u._activeOptions = [];
            _renderDecision();
          } else if (evt.type === 'decisions') {
            u.decisions = evt.decisions || [];
          } else if (evt.type === 'done') {
            u.running = false; u.request = null; u.done = true;
            if (S._richDemo && window._refreshRichLegacyView) { try { await window._refreshRichLegacyView(); } catch (_) {} }
            if (window._updateSavedSnapshot) window._updateSavedSnapshot();
            render();
            _renderDecision();
          } else if (evt.type === 'error') {
            u.error = evt.message || 'Decision error'; u.running = false; _renderDecision();
          }
        }
      }
    } catch (e) {
      u.error = e.message || 'Decision demo failed'; u.running = false; _renderDecision();
    }
  }

  async function chooseTradeoff(choiceId) {
    const u = ui();
    if (!u.request) return;
    const id = u.request.id;
    u.request = null;
    _renderDecision();
    try {
      await window.TripLibrary.api('/travel/decisions', { method: 'POST', body: JSON.stringify({ id, choiceId }) });
    } catch (e) {
      u.error = e.message || 'Could not resolve decision'; _renderDecision();
    }
  }

  window.openTradeoffDemo = openTradeoffDemo;
  window.startTradeoffInline = startTradeoffInline;
  window.renderTradeoffInlineBody = _bodyHtml;
  window.closeDecisionModal = function () { closeModal('decisionModal'); };
  window.chooseTradeoff = chooseTradeoff;
})();
