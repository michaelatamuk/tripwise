/* ── Summary hero banner (Wikipedia image + graceful gradient fallback) ── */
async function fetchDestHeroImage(){
  const dest=S.destinations[S.selectedDest]; if(!dest) return;
  S.destHeroImage=null;
  const query=encodeURIComponent(dest.name);
  try{
    const ctrl=new AbortController();
    const timer=setTimeout(()=>ctrl.abort(),8000);
    const res=await fetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${query}`,{signal:ctrl.signal});
    clearTimeout(timer);
    if(!res.ok) return;
    const data=await res.json();
    const img=(data.originalimage&&data.originalimage.source)||(data.thumbnail&&data.thumbnail.source);
    if(img){ S.destHeroImage=img; if(PHASES[S.phase]?.id==="summary") render(); }
  }catch(_){}
}

function renderSummaryHero(){
  const dest=S.destinations[S.selectedDest];
  const img=S.destHeroImage;
  const b=computeBudget();
  const origin=S.profile.origin||"Home";
  const nights=plural(Math.max(0,b.nights),"night");
  const tdays=plural(b.days,"day");
  const tv=plural(numTravelers(),"traveler");
  const initial=esc((dest?.name||"?").trim().slice(0,1).toUpperCase());
  // Provenance lives in the side note / summary footer / Settings, not over the destination.
  // AI modes keep a subtle planner badge; the sample preview hero stays clean and viewer-focused.
  const eyebrow=S.serverMode==="sample"
    ? ""
    : `${icon("bot")} Planned with AI · ${esc(modeDisplay(S.serverMode))}`;
  const countdown=_countdownText();
  return `<section class="summary-hero ${img?"":"summary-hero-fallback"}" id="sm-overview" aria-label="Trip overview">
    ${img?`<img src="${esc(img)}" class="summary-hero-img" alt="${esc(dest?.name||"")}" onerror="this.remove();this.parentElement.classList.add('summary-hero-fallback')">`:""}
    ${img?"":`<span class="hero-initial" aria-hidden="true">${initial}</span>`}
    <div class="summary-hero-shade"></div>
    <div class="summary-hero-content">
      ${eyebrow?`<div class="hero-eyebrow">${eyebrow}</div>`:""}
      <h1 class="hero-title">${esc(dest?.name||"Your trip")}${dest?.country?` <span class="hero-country">${esc(dest.country)}</span>`:""}</h1>
      <div class="hero-chips">
        <span class="hero-chip">${icon("plane")} ${esc(origin)} → ${esc(dest?.name||"")}</span>
        <span class="hero-chip">${icon("calendar")} ${esc(fmtDate(S.budget.dateFrom))} – ${esc(fmtDate(S.budget.dateTo))} <span class="hero-chip-dim">· ${nights} · ${tdays}</span></span>
        <span class="hero-chip">${icon("users")} ${tv}</span>
        <span class="hero-chip">${icon("wallet")} ${fmtMoney(b.total)} <span class="hero-chip-dim">of ${fmtMoney(b.budget)}</span></span>
        ${countdown?`<span class="hero-chip hero-chip-countdown">${icon("clock")} <span id="departureCountdown" class="hero-countdown${countdown.urgent?" urgent":""}">${esc(countdown.text)}</span></span>`:""}
      </div>
      ${renderTripActions()}
    </div>
  </section>`;
}
/* Backwards-compatible alias */
function renderDestHeroBanner(){ return renderSummaryHero(); }
