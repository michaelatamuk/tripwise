/* ── Destination photos (Wikipedia / MediaWiki) ────────────────────────────── */
async function _destPhoto(name){
  for(const title of [...new Set([name, (name||"").split("(")[0].trim()].filter(Boolean))]){
    try{
      const api=`https://en.wikipedia.org/w/api.php?action=query&titles=${encodeURIComponent(title)}&prop=pageimages&pithumbsize=800&format=json&origin=*`;
      const res=await fetch(api);
      if(res.ok){
        const data=await res.json();
        const pages=(data.query&&data.query.pages)||{};
        const page=Object.values(pages)[0];
        const src=page&&page.thumbnail&&page.thumbnail.source;
        if(src) return src;
      }
    }catch(_){}
    try{
      const res=await fetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${encodeURIComponent(title)}`);
      if(res.ok){
        const data=await res.json();
        const src=(data.thumbnail&&data.thumbnail.source)||(data.originalimage&&data.originalimage.source);
        if(src) return src;
      }
    }catch(_){}
  }
  return null;
}
async function fetchDestinationImages(){
  if(!S.destinations||S.destinations.length===0) return;
  S.destImages={};
  const results=await Promise.all(S.destinations.map(async d=>[d.name, await _destPhoto(d.name)]));
  let changed=false;
  for(const [name,src] of results){
    if(src){ S.destImages[name]=src; changed=true; }
  }
  if(changed && S.phase===3) render();
}

function _destMedia(d){
  const img=S.destImages&&S.destImages[d.name];
  const initial=esc((d.name||"?").trim().slice(0,1).toUpperCase());
  const country=d.country?`<span class="dest-card-country">${esc(d.country)}</span>`:"";
  if(img){
    return `<div class="dest-card-media">
      <img src="${esc(img)}" alt="${esc(d.name)}" loading="lazy" onerror="this.parentElement.classList.add('dest-card-media-fallback');this.remove();">
      <div class="dest-card-media-fade"></div>${country}
    </div>`;
  }
  return `<div class="dest-card-media dest-card-media-fallback">
    <span class="dest-card-initial">${initial}</span>${country}
  </div>`;
}

/* ── phase renderer destinations ──────────────────────────────────────────────── */
function renderDestinations(){
  const hasFlights=S.flights.length>0&&!S.flightsSkipped;
  const selDest=window.TripStore?TripStore.getSelections().destination:S.selectedDest;
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("globe")} ${esc(typeof i18nT==="function"?i18nT("phase.destinations","Destinations"):"Destinations")}</div>
    <h2 class="title">Your Top Destinations</h2>
    <p class="desc">Matches based on your profile, budget, and preferences. Pick one to build your trip around.</p>
  </div>
  ${!S.destinations.length && !S.loading ? `<div class="card empty-state">
    <div class="empty-icon">${icon("globe")}</div>
    <div class="empty-title">No destinations yet</div>
    <div class="muted">Run the destination search to see matches for your trip.</div>
    <button type="button" class="btn primary" onclick="findDestinations()">${icon("search")} Find Destinations</button>
  </div>` : ""}
  <div class="grid-2">${S.destinations.map((d,i)=>`
    <div class="card selectable ${selDest===i?"selected":""}" role="button" tabindex="0" aria-pressed="${selDest===i?"true":"false"}" onclick="selectDestination(${i})" onkeydown="cardKey(event)">
      ${selDest===i?`<div class="badge">${icon("check")} Selected</div>`:""}
      ${_destMedia(d)}
      <div class="card-title">${esc(d.name)}</div>
      <div class="muted card-desc">${esc(d.description)}</div>
      <div class="score-row">${scoreCircle(d.matchScore,"Match")}${scoreCircle(d.budgetScore,"Budget")}${scoreCircle(d.weatherScore,"Weather")}</div>
      <div>${(d.highlights||[]).map(h=>`<span class="chip">${esc(h)}</span>`).join("")}</div>
      <div class="card-meta">${icon("plane")} ~${fmtMoney(d.estFlightCost)} · ${icon("bed")} ~${fmtMoney(d.estHotelPerNight)}/night</div>
    </div>`).join("")}
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(2)">← Back</button>
    <button type="button" class="btn primary" onclick="${hasFlights?"setPhase(4)":"findFlights()"}" ${selDest==null?"disabled":""}>${hasFlights?"Continue to Flights →":"Find Flights →"}</button>
  </div>
</div>`;}
