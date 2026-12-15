/* phase renderer profile */
function renderProfile(){
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const ro=S.serverMode==="sample";
  const inp=window.TripStore?TripStore.getInput():{travelers:{adults:S.profile.adults,children:S.profile.children},origin:S.profile.origin,childAges:S.profile.childAges,specialNeeds:S.profile.specialNeeds};
  const roAttrs=ro?'readonly aria-readonly="true"':'';
  const cls=`input${ro?" input-ro":""}`;
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("users")} ${esc(T("profile.eyebrow","Step 1 · Travelers"))}</div>
    <h2 class="title">${esc(T("profile.title","Who's traveling?"))}</h2>
    <p class="desc">${esc(T("profile.desc","Tell us about your travel group so we can tailor the trip."))}</p>
  </div>
  <div class="grid-2">
    <label class="label">${esc(T("profile.adults","Number of Adults"))}<input class="${cls}" type="number" min="1" data-bind="profile.adults" value="${esc(inp.travelers.adults)}" ${roAttrs}/></label>
    <label class="label">${esc(T("profile.children","Number of Children"))}<input class="${cls}" type="number" min="0" data-bind="profile.children" value="${esc(inp.travelers.children)}" ${roAttrs}/></label>
  </div>
  ${Number(inp.travelers.children)>0?`<label class="label">${esc(T("profile.childAges","Children's Ages (comma separated)"))}<input class="${cls}" data-bind="profile.childAges" value="${esc(inp.childAges)}" placeholder="${esc(T("profile.childAgesPh","e.g. 4, 8, 12"))}" ${roAttrs}/></label>`:""}
  <label class="label">${esc(T("profile.origin","Departing From (City)"))}<input class="${cls}" data-bind="profile.origin" value="${esc(inp.origin)}" placeholder="${esc(T("profile.originPh","e.g. Paris, New York"))}" ${roAttrs}/></label>
  <label class="label">${esc(T("profile.specialNeeds","Special Needs"))}<input class="${cls}" data-bind="profile.specialNeeds" value="${esc(inp.specialNeeds)}" placeholder="${esc(T("profile.specialNeedsPh","e.g. wheelchair access, vegetarian"))}" ${roAttrs}/></label>
  <div class="btn-row step-cta">
    <button type="button" id="profileContinueBtn" class="btn primary" onclick="setPhase(1)" ${!String(inp.origin||"").trim()?"disabled":""}>${esc(T("profile.continue","Continue →"))}</button>
    ${ro?"":`<button type="button" class="btn secondary" onclick="previewFinishedTrip()">${icon("sparkles")} ${esc(T("profile.preview","Preview a finished trip"))}</button>`}
  </div>
  ${ro?"":`<div class="step-hint">${esc(T("profile.hint","Just want to look around first? Preview a finished trip opens the complete 5-day Barcelona & Costa Brava sample trip in one click - no setup needed.")).replace("Preview a finished trip","<strong>Preview a finished trip</strong>")}</div>`}
</div>`;}
