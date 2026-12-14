/* ── phase renderer profile ──────────────────────────────────────────────── */
function renderProfile(){
  const ro=S.serverMode==="sample";
  const inp=window.TripStore?TripStore.getInput():{travelers:{adults:S.profile.adults,children:S.profile.children},origin:S.profile.origin,childAges:S.profile.childAges,specialNeeds:S.profile.specialNeeds};
  const roAttrs=ro?'readonly aria-readonly="true"':'';
  const cls=`input${ro?" input-ro":""}`;
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("users")} Step 1 · Travelers</div>
    <h2 class="title">Who's traveling?</h2>
    <p class="desc">Tell us about your travel group so we can tailor the trip.</p>
  </div>
  <div class="grid-2">
    <label class="label">Number of Adults<input class="${cls}" type="number" min="1" data-bind="profile.adults" value="${esc(inp.travelers.adults)}" ${roAttrs}/></label>
    <label class="label">Number of Children<input class="${cls}" type="number" min="0" data-bind="profile.children" value="${esc(inp.travelers.children)}" ${roAttrs}/></label>
  </div>
  ${Number(inp.travelers.children)>0?`<label class="label">Children's Ages (comma separated)<input class="${cls}" data-bind="profile.childAges" value="${esc(inp.childAges)}" placeholder="e.g. 4, 8, 12" ${roAttrs}/></label>`:""}
  <label class="label">Departing From (City)<input class="${cls}" data-bind="profile.origin" value="${esc(inp.origin)}" placeholder="e.g. Paris, New York" ${roAttrs}/></label>
  <label class="label">Special Needs<input class="${cls}" data-bind="profile.specialNeeds" value="${esc(inp.specialNeeds)}" placeholder="e.g. wheelchair access, vegetarian" ${roAttrs}/></label>
  <div class="btn-row step-cta">
    <button type="button" id="profileContinueBtn" class="btn primary" onclick="setPhase(1)" ${!String(inp.origin||"").trim()?"disabled":""}>Continue →</button>
    ${ro?"":`<button type="button" class="btn secondary" onclick="previewFinishedTrip()">${icon("sparkles")} Preview a finished trip</button>`}
  </div>
  ${ro?"":`<div class="step-hint">Just want to look around first? <strong>Preview a finished trip</strong> opens the complete 5-day Barcelona &amp; Costa Brava sample trip in one click - no setup needed.</div>`}
</div>`;}
