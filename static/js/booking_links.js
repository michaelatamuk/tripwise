/* P6-1 Book with provider handoff links (dates/guests prefilled, local click audit). */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k,d){ return typeof i18nT === "function" ? i18nT(k,d) : d; }
  function _ui() {
    if (!S._handoffUI) S._handoffUI = { links: [], disclosures: [], error: "", loadedFor: "", partnerTagsConfigured: false };
    return S._handoffUI;
  }
  function renderBookingHandoffsPanel() {
    setTimeout(() => { if (typeof loadBookingHandoffs === "function") loadBookingHandoffs(); }, 0);
    return `<div class="card review-bar" id="bookingHandoffPanel" data-testid="booking-handoff-panel">
      <div class="review-head">
        <div class="review-head-text">
          <div class="review-title">${_esc(_t("handoff.title","Book with provider"))}</div>
          <div class="muted review-sub">${_esc(_t("handoff.sub","Open the provider's website to check live prices and book. TripWise does not collect or store card details; link clicks are saved in a local audit log on this device."))}</div>
        </div>
      </div>
      <div id="handoffLinks" data-testid="handoff-links" class="handoff-links"><div class="muted" style="font-size:12.5px">Loading provider links…</div></div>
    </div>`;
  }
  async function loadBookingHandoffs() {
    const u = _ui();
    const tripId = S._serverTripId || await window._tripEnsureBackend();
    try {
      const res = await window.TripLibrary.api(`/trips/${tripId}/booking-links`);
      u.links = (res && res.links) || [];
      u.disclosures = (res && res.disclosures) || [];
      u.partnerTagsConfigured = !!(res && res.partnerTagsConfigured);
      u.error = "";
      u.loadedFor = tripId;
    } catch (e) {
      u.links = []; u.disclosures = []; u.error = e.message || "Could not load provider links";
    }
    _renderHandoffLinks(tripId);
  }
  function _renderHandoffLinks(tripId) {
    const el = document.getElementById("handoffLinks");
    if (!el) return;
    const u = _ui();
    if (u.error) { el.innerHTML = `<div class="review-warning">${_esc(u.error)}</div>`; return; }
    const links = u.links || [];
    if (!links.length) {
      el.innerHTML = `<div class="muted" data-testid="handoff-empty" style="font-size:12.5px">No hotel, flight or car selected yet. Choose an option in your plan to see provider booking links.</div>`;
      return;
    }
    const rows = links.map(l => `<div class="handoff-row" data-testid="handoff-row" data-kind="${_esc(l.kind)}">
      <div class="handoff-row-main">
        <div><strong>${_esc(l.label)}</strong> <span class="chip">${_esc(l.provider)}</span>${l.tagConfigured ? ' <span class="chip">partner link</span>' : ''}</div>
        <div class="muted handoff-summary">${_esc(l.summary || "")}</div>
      </div>
      <a class="btn small" data-testid="handoff-link-${_esc(l.kind)}" href="/api/trips/${encodeURIComponent(tripId)}/booking-links/${encodeURIComponent(l.kind)}/go" target="_blank" rel="noopener noreferrer">${_esc(_t("handoff.cta","Book with provider ↗"))}</a>
    </div>`).join("");
    const disc = (u.disclosures || []).map(d => `<div class="muted handoff-disclosure" data-testid="handoff-disclosure">${_esc(d)}</div>`).join("");
    el.innerHTML = rows + (disc ? `<div class="handoff-disclosures">${disc}</div>` : "");
    if (typeof translateDom === "function") translateDom(el);
  }
  window.renderBookingHandoffsPanel = renderBookingHandoffsPanel;
  window.loadBookingHandoffs = loadBookingHandoffs;
})();
