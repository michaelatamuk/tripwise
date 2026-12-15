/* ── Before you go — general pre-travel checklist (no invented facts) ── */
(function () {
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function renderBeforeYouGoCard() {
    const sel = window.TripStore ? TripStore.getSelections() : { destination: S.selectedDest };
    const res = window.TripStore ? TripStore.getResults() : { destinations: S.destinations };
    const dest = res.destinations[sel.destination];
    const place = dest && dest.name ? dest.name : "";
    return `<div class="card info-card before-you-go" data-testid="before-you-go">
      <div class="info-card-head"><span class="info-card-title">${icon("info")} Before you go${place ? ` — ${_esc(place)}` : ""}</span></div>
      <div class="muted" style="font-size:12px;margin-bottom:6px">General checklist — always confirm with official government, airline and hotel sources before you travel.</div>
      <ul style="margin:0;padding-left:18px;font-size:12.5px;line-height:1.55">
        <li><strong>Passport &amp; visa:</strong> check expiry, blank pages and entry rules for your nationality — <a href="https://www.iatatravelcentre.com/" target="_blank" rel="noopener noreferrer">IATA Travel Centre</a>.</li>
        <li><strong>Travel advisories:</strong> check your government's current advice — <a href="https://www.gov.uk/foreign-travel-advice" target="_blank" rel="noopener noreferrer">UK Foreign travel advice</a>.</li>
        <li><strong>Health:</strong> check official health and vaccination guidance — <a href="https://wwwnc.cdc.gov/travel" target="_blank" rel="noopener noreferrer">CDC Travelers' Health</a>.</li>
        <li><strong>Insurance &amp; emergency:</strong> save your policy number and local embassy contact; in the EU/UK call <strong>112</strong> in an emergency.</li>
      </ul>
    </div>`;
  }
  window.renderBeforeYouGoCard = renderBeforeYouGoCard;
})();
