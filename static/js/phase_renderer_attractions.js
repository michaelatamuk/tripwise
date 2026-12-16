/* ── Wikipedia image fetch for attractions ────────────────────────────────── */
async function _wikiImageTitle(title){
  try{
    const api=`https://en.wikipedia.org/w/api.php?action=query&titles=${encodeURIComponent(title)}&prop=pageimages&pithumbsize=800&format=json&origin=*`;
    const res=await fetch(api);
    if(!res.ok) return null;
    const data=await res.json();
    const pages=(data.query&&data.query.pages)||{};
    const page=Object.values(pages)[0];
    return (page&&page.thumbnail&&page.thumbnail.source)||null;
  }catch(_){ return null; }
}
async function _wikiImageSearch(query){
  try{
    const api=`https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch=${encodeURIComponent(query)}&gsrlimit=1&prop=pageimages&pithumbsize=800&format=json&origin=*`;
    const res=await fetch(api);
    if(!res.ok) return null;
    const data=await res.json();
    const pages=(data.query&&data.query.pages)||{};
    const page=Object.values(pages)[0];
    return (page&&page.thumbnail&&page.thumbnail.source)||null;
  }catch(_){ return null; }
}
async function _attractionPhoto(name, destName){
  const cleaned=(name||"").replace(/\s+(Walking Tour|Experience|Tour|Ticket|Tickets)$/i,"").trim()||name;
  for(const t of [...new Set([name, cleaned].filter(Boolean))]){
    const src=await _wikiImageTitle(t);
    if(src) return src;
  }
  for(const q of [...new Set([destName?`${cleaned} ${destName}`:cleaned, cleaned, destName?`${name} ${destName}`:name, name].filter(Boolean))]){
    const src=await _wikiImageSearch(q);
    if(src) return src;
  }
  return null;
}
async function fetchAttractionImages(){
  if(!S.attractions||S.attractions.length===0) return;
  S.attractionImages={};
  const dest=S.destinations[S.selectedDest];
  const results=await Promise.all(S.attractions.map(async a=>[a.name, await _attractionPhoto(a.name, dest?dest.name:"")]));
  for(const [name, src] of results){
    if(src) S.attractionImages[name]=src;
  }
  if(S.phase===9){
    if(typeof _patchSummaryBookingMedia==="function"){ _patchSummaryBookingMedia(); return; }
    render();
  } else if(S.phase===7) render();
}

/* ── phase renderer attractions ──────────────────────────────────────────────── */
function renderAttractions(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const d=S.destinations[S.selectedDest];
  const selAttractions=window.TripStore?TripStore.getSelections().attractions:S.selectedAttractions;

  if(S.attractionsSkipped && !S.loading){
    return `<div class="column">
  <div class="card empty-state">
    <div class="empty-icon">${icon("ticket")}</div>
    <h2 class="title" style="margin:0">${esc(_t("step.attractionsSkip.title","Attractions: skipped"))}</h2>
    <p class="desc" style="max-width:440px;margin:0">The itinerary will be built with general activities instead. Change your mind? Browse attractions anytime.</p>
    <button type="button" class="btn secondary" onclick="findAttractions()">${icon("search")} Browse Attractions Anyway</button>
  </div>
</div>`;}

  if(!S.attractions.length && !S.loading){
    return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(_t("step.attractions.title","What's on your must-see list?"))}</h2>
  </div>
  <div class="card empty-state">
    <div class="empty-icon">${icon("ticket")}</div>
    <div class="empty-title">No attractions loaded yet</div>
    <div class="muted">Discover things to do in ${esc(d?.name||"your destination")}. Select Next below to search, or skip attractions and let the planner choose.</div>
  </div>
</div>`;}

  return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(_t("step.attractions.title","What's on your must-see list?"))}</h2>
  </div>
  <div class="grid-2">${S.attractions.map((a,i)=>{
    const sel=selAttractions.includes(i);
    const img=S.attractionImages&&S.attractionImages[a.name];
    const initial=esc((a.name||"?").trim().slice(0,1).toUpperCase());
    const imgContent=img
      ?`<img src="${img}" alt="${esc(a.name)}" loading="lazy" onerror="this.style.display='none';this.parentElement.classList.add('media-fallback')">`
      :`<span class="media-initial">${initial}</span><span class="media-fallback-ico">${icon("ticket")}</span>`;
    const linkBtn=a.url
      ?`<a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer" class="learn-more" onclick="event.stopPropagation()">${icon("external")} Learn more</a>`
      :'';
    const selBadge=sel?`<div class="badge">${icon("check")} Selected</div>`:`<div class="select-hint">${icon("check")} ${esc(typeof i18nT==="function"?i18nT("wizard.select","Select"):"Select")}</div>`;
    return `<div class="card selectable ${sel?"selected":""}" role="button" tabindex="0" aria-pressed="${sel?"true":"false"}" onclick="toggleAttraction(${i})" onkeydown="cardKey(event)">
      <div class="media-box media-box-sm">
        ${imgContent}
        ${selBadge}
      </div>
      <div class="card-title-row">
        <div style="min-width:0">
          <div class="card-title" style="font-size:15px">${esc(a.name)}</div>
          <div class="accent" style="font-size:12px">${esc(a.type)} · ${esc(a.duration)}</div>
        </div>
        <div class="card-price-top">
          <span class="price-md">${a.estimatedCost===0?"Free":fmtMoney(a.estimatedCost)}</span>
          <span class="card-rating" aria-label="${esc(a.rating)} out of 5 stars">${"★".repeat(Math.round(a.rating))}${"☆".repeat(5-Math.round(a.rating))}</span>
        </div>
      </div>
      <div class="muted card-desc">${esc(a.description)}</div>
      <div class="tip-line">${icon("lightning")} ${esc(a.tips)}</div>
      ${linkBtn}
    </div>`;}).join("")}
  </div>
</div>`;}
