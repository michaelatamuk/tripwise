/* Before you go — general pre-travel checklist + curated destination-specific official links. */
(function () {
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function renderBeforeYouGoCard() {
    const sel = window.TripStore ? TripStore.getSelections() : { destination: S.selectedDest };
    const res = window.TripStore ? TripStore.getResults() : { destinations: S.destinations };
    const dest = res.destinations[sel.destination];
    const place = dest && dest.name ? dest.name : "";
    const title = (S.itinerary && S.itinerary.title) || "";
    setTimeout(() => {
      if (typeof loadDestinationOfficialInfo === "function") loadDestinationOfficialInfo(place || title);
    }, 0);
    return `<div class="card info-card before-you-go" data-testid="before-you-go">
      <div class="info-card-head"><span class="info-card-title">${icon("info")} Before you go${place ? ` — ${_esc(place)}` : ""}</span></div>
      <div class="muted" style="font-size:12px;margin-bottom:6px">General checklist — always confirm with official government, airline and hotel sources before you travel.</div>
      <ul style="margin:0;padding-left:18px;font-size:12.5px;line-height:1.55">
        <li><strong>Passport &amp; visa:</strong> check expiry, blank pages and entry rules for your nationality — <a href="https://www.iatatravelcentre.com/" target="_blank" rel="noopener noreferrer">IATA Travel Centre</a>.</li>
        <li><strong>Travel advisories:</strong> check your government's current advice — <a href="https://www.gov.uk/foreign-travel-advice" target="_blank" rel="noopener noreferrer">UK Foreign travel advice</a>.</li>
        <li><strong>Health:</strong> check official health and vaccination guidance — <a href="https://wwwnc.cdc.gov/travel" target="_blank" rel="noopener noreferrer">CDC Travelers' Health</a>.</li>
        <li><strong>Insurance &amp; emergency:</strong> save your policy number and local embassy contact; in the EU/UK call <strong>112</strong> in an emergency.</li>
      </ul>
      <div id="bygCountryInfo" data-testid="byg-country-info" class="byg-country-info" style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)"><div class="muted" style="font-size:12px">Loading destination-specific official sources…</div></div>
    </div>`;
  }
  async function loadDestinationOfficialInfo(destination) {
    const el = document.getElementById("bygCountryInfo");
    if (!el) return;
    try {
      const q = encodeURIComponent(String(destination || ""));
      const res = await fetch(`/api/travel-info?destination=${q}`);
      if (!res.ok) throw new Error("unavailable");
      const data = await res.json();
      const p = data && data.profile;
      if (!p) {
        el.innerHTML = `<div class="muted" style="font-size:12px;line-height:1.5">${_esc((data && data.note) || "No curated destination-specific source pack yet — use the general official links above.")}</div>`;
        return;
      }
      const links = (p.links || []).map(l => `<li><a href="${_esc(l.url)}" target="_blank" rel="noopener noreferrer">${_esc(l.label)}</a></li>`).join("");
      el.innerHTML = `<div style="font-size:12.5px"><strong>Official sources for ${_esc(p.country)}</strong> <span class="muted" style="font-size:11.5px">links checked ${_esc(p.checkedAt)}</span></div>
        <ul style="margin:4px 0 4px;padding-left:18px;font-size:12.5px;line-height:1.55">${links}</ul>
        <div class="muted" style="font-size:12px;line-height:1.5">Emergency: <strong>${_esc(p.emergency)}</strong> · ${_esc(p.embassyHint)}</div>
        <div class="muted" style="font-size:11.5px;line-height:1.45;margin-top:3px">${_esc(p.note)}</div>`;
    } catch (_) {
      el.innerHTML = '<div class="muted" style="font-size:12px;line-height:1.5">Destination-specific sources are unavailable offline — use the general official links above.</div>';
    }
  }
  window.renderBeforeYouGoCard = renderBeforeYouGoCard;
  window.loadDestinationOfficialInfo = loadDestinationOfficialInfo;
})();
