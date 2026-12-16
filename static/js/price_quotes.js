/* ── Live prices card (provider quotes foundation) ─────────────────── */
(function () {
  function ui() {
    if (!S._quotesUI) S._quotesUI = { busy: false, quotes: [], providers: [], message: '', loaded: false };
    return S._quotesUI;
  }
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k,d){ return typeof i18nT === "function" ? i18nT(k,d) : d; }

  function renderQuotePanel() {
    const u = ui();
    const rows = (u.quotes || []).map(q => `<div class="review-evidence-row" data-testid="live-quote-row">
      <span>${_esc(q.itemRef)} · ${_esc(q.provider)} · <span class="chip">Live price</span></span>
      <strong>${_esc(q.currency || "USD")} ${_esc(q.price)}</strong>
    </div>`).join("");
    return `<div class="card review-bar" id="quotePanel" data-testid="quote-panel">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${_esc(_t("quotes.title","Live prices"))}</div>
          <div class="muted review-sub">Prices in this plan are estimates until a live price provider is connected. Refresh to check live prices; nothing changes in your plan automatically.</div>
        </div>
        <button type="button" class="btn small" id="quoteRefreshBtn" onclick="refreshLiveQuotes()" ${u.busy ? 'disabled' : ''}>${u.busy ? "..." : _esc(_t("quotes.refresh","Refresh live prices"))}</button>
      </div>
      ${rows ? `<div class="muted" style="font-size:12.5px">Live quotes saved for this trip:</div>${rows}` : ''}
      ${u.message ? `<div class="muted review-sub" id="quoteResult" data-testid="quote-result">${_esc(u.message)}</div>` : ''}
    </div>`;
  }

  async function refreshLiveQuotes() {
    const u = ui();
    if (u.busy) return;
    u.busy = true; u.message = '';
    if (typeof _refreshQuotePanel === "function") _refreshQuotePanel();
    try {
      const tripId = S._serverTripId || await window._tripEnsureBackend();
      const res = await window.TripLibrary.api(`/trips/${tripId}/quotes/refresh`, { method: 'POST', body: JSON.stringify({}) });
      u.quotes = (res && res.quotes) || [];
      u.providers = (res && res.providers) || [];
      const errors = (res && res.errors) || [];
      const configured = (u.providers || []).filter(p => p.configured);
      u.busy = false;
      if (u.quotes.length) {
        u.message = `Got ${plural(u.quotes.length, "live quote")}.`;
        if (typeof showToast === "function") showToast('Live prices updated');
      } else if (!configured.length && errors.length && errors.every(e => e.code === 'provider_not_configured')) {
        u.message = 'Live prices are not configured yet — showing estimates only. Add provider keys in Settings when available.';
        if (typeof showToast === "function") showToast('Live prices are not configured yet — showing estimates');
      } else if (errors.length) {
        u.message = 'Live prices are temporarily unavailable — showing estimates only.';
        if (typeof showToast === "function") showToast('Live prices unavailable — estimates kept');
      } else {
        u.message = 'Nothing to refresh in this trip yet.';
      }
    } catch (e) {
      u.busy = false;
      u.message = (e && e.message) || 'Could not check live prices — showing estimates only.';
    }
    if (typeof _refreshQuotePanel === "function") _refreshQuotePanel();
  }

  function _refreshQuotePanel() {
    const el = document.getElementById('quotePanel');
    if (el) { el.outerHTML = renderQuotePanel(); const n = document.getElementById("quotePanel"); if (n && typeof translateDom === "function") translateDom(n); }
  }

  window.renderQuotePanel = renderQuotePanel;
  window.refreshLiveQuotes = refreshLiveQuotes;
  window._refreshQuotePanel = _refreshQuotePanel;
})();
