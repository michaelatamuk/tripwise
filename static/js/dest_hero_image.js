/* ── Summary hero banner (Wikipedia image + graceful gradient fallback) ── */
async function fetchDestHeroImage(){
  const hsel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const hres=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=(hres.destinations&&hres.destinations[hsel.destination])||(S.destinations&&S.destinations[S.selectedDest]);
  if(!dest||!dest.name) return;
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
    if(img){
      S.destHeroImage=img;
      if(PHASES[S.phase]?.id==="summary"){
        const patched=typeof _patchSummaryHero==="function"?_patchSummaryHero(img,dest.name):false;
        if(!patched) render();
      }
    }
  }catch(_){}
}
function _summaryHeroImg(dest){
  return S.destHeroImage || (dest&&S.destImages&&S.destImages[dest.name]) || "";
}

function renderSummaryHero(){
  const hsl=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const hrs=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const hin=window.TripStore?TripStore.getInput():{origin:S.profile.origin,budget:S.budget};
  const dest=hrs.destinations[hsl.destination] || (S.destinations && S.destinations[S.selectedDest]);
  const img=_summaryHeroImg(dest);
  const b=computeBudget();
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  const origin=hin.origin||_u("Home");
  const nights=plural(Math.max(0,b.nights),"night");
  const tdays=plural(b.days,"day");
  const tv=plural(numTravelers(),"traveler");
  const displayTitle=typeof tripDisplayTitle==="function"?tripDisplayTitle(dest):`${dest?.name||"Your trip"}${dest?.country?" "+dest.country:""}`;
  const initial=esc((dest?.name||"?").trim().slice(0,1).toUpperCase());
  // Keep the destination hero clean and viewer-focused for every planning mode —
  // engine/mode details live in Settings / Agent Activity, not over the trip cover.
  const countdown=_countdownText();
  return `<section class="summary-hero ${img?"":"summary-hero-fallback"}" id="sm-overview" aria-label="Your trip">
    ${img?`<img src="${esc(img)}" class="summary-hero-img" alt="${esc(dest?.name||"")}" onerror="this.remove();this.parentElement.classList.add('summary-hero-fallback')">`:""}
    ${img?"":`<span class="hero-initial" aria-hidden="true">${initial}</span>`}
    <div class="summary-hero-shade"></div>
    <div class="summary-hero-content">
      <h1 class="hero-title">${esc(displayTitle)}</h1>
      <div class="hero-chips">
        <span class="hero-chip">${icon("plane")} ${esc(origin)} → ${esc(dest?.name||"")}</span>
        <span class="hero-chip">${icon("calendar")} ${esc(fmtDate(hin.budget.dateFrom))} – ${esc(fmtDate(hin.budget.dateTo))} <span class="hero-chip-dim">· ${nights} · ${tdays}</span></span>
        <span class="hero-chip">${icon("users")} ${tv}</span>
        <span class="hero-chip">${icon("wallet")} ${fmtMoney(b.total)} <span class="hero-chip-dim">${esc(_u("of"))} ${fmtMoney(b.budget)}</span></span>
        ${countdown?`<span class="hero-chip hero-chip-countdown">${icon("clock")} <span id="departureCountdown" class="hero-countdown${countdown.urgent?" urgent":""}">${esc(countdown.text)}</span></span>`:""}
      </div>
      ${renderTripActions()}
    </div>
  </section>`;
}
/* Backwards-compatible alias */
function renderDestHeroBanner(){ return renderSummaryHero(); }
