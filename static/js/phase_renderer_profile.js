/* phase renderer profile */
function renderProfile(){
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const ro=S.serverMode==="sample";
  const inp=window.TripStore?TripStore.getInput():{travelers:{adults:S.profile.adults,children:S.profile.children},origin:S.profile.origin,childAges:S.profile.childAges,specialNeeds:S.profile.specialNeeds};
  const roAttrs=ro?'readonly aria-readonly="true"':'';
  const cls=`input${ro?" input-ro":""}`;
  return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(T("profile.title","Who's traveling & from where?"))}</h2>
    <p class="desc">${esc(T("profile.desc","Tell us about your group and departure city so we can tailor the trip."))}</p>
  </div>
  <div class="welcome-note" data-testid="welcome-note">
    <div class="welcome-note-copy">
      <strong>${esc(T("profile.welcomeTitle","Plan step by step with clear estimates — nothing is booked for you."))}</strong>
      <p>${esc(T("profile.welcomeDesc","Tell us who is traveling and where from, then set dates, budget and preferences. You will pick every option yourself, with honest estimates and no automatic charges."))}</p>
    </div>
    <button type="button" class="btn small secondary" data-testid="welcome-sample-btn" onclick="previewFinishedTrip()">${esc(T("profile.sampleBtn","See a sample trip"))}</button>
  </div>
  <div class="muted profile-defaults-hint" data-testid="profile-defaults-hint">${esc(T("profile.defaultsHint","Starting defaults: 2 travelers from Paris, $2,000 — change any field to match your plans."))}</div>
  <div class="grid-2">
    <label class="label">${esc(T("profile.adults","Number of Adults"))}<input class="${cls}" type="number" min="1" data-bind="profile.adults" value="${esc(inp.travelers.adults)}" ${roAttrs}/></label>
    <label class="label">${esc(T("profile.children","Number of Children"))}<input class="${cls}" type="number" min="0" data-bind="profile.children" value="${esc(inp.travelers.children)}" ${roAttrs}/></label>
  </div>
  ${Number(inp.travelers.children)>0?`<label class="label">${esc(T("profile.childAges","Children's Ages (comma separated)"))}<input class="${cls}" data-bind="profile.childAges" value="${esc(inp.childAges)}" placeholder="${esc(T("profile.childAgesPh","e.g. 4, 8, 12"))}" ${roAttrs}/></label>`:""}
  <label class="label">${esc(T("profile.origin","Departing From (City)"))}<input class="${cls}" data-bind="profile.origin" value="${esc(inp.origin)}" placeholder="${esc(T("profile.originPh","e.g. Paris, New York"))}" ${roAttrs}/></label>
  <label class="label">${esc(T("profile.specialNeeds","Accessibility & mobility needs"))}<input class="${cls}" data-bind="profile.specialNeeds" value="${esc(inp.specialNeeds)}" placeholder="${esc(T("profile.specialNeedsPh","e.g. wheelchair access, step-free routes"))}" ${roAttrs}/></label>
</div>`;}
