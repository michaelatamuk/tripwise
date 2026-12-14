/* ── phase renderer preferences ──────────────────────────────────────────────── */
function renderPreferences(){
  const ro=S.serverMode==="sample";
  const prefs=window.TripStore?TripStore.getInput().preferences:{interests:S.prefs.interests,style:S.prefs.style,priority:S.prefs.priority};
  const pillAttrs=(onclick,active)=>`type="button" class="pill ${active?"selected":""}" aria-pressed="${active?"true":"false"}" ${ro?'aria-disabled="true"':`onclick="${onclick}"`}`;
  const ctaLabel=ro?"Show sample trip":"Discover Destinations";
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("target")} Step 3 · Preferences</div>
    <h2 class="title">What excites you?</h2>
    <p class="desc">Choose your interests and travel style.</p>
  </div>
  <div><div class="label" style="margin-bottom:8px">Interests (pick multiple)</div>
    <div class="pill-row">${INTERESTS.map(i=>`<button ${pillAttrs(`toggleInterest('${esc(i)}')`,prefs.interests.includes(i))}>${esc(i)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">Travel Style</div>
    <div class="pill-row">${STYLES.map(s=>`<button ${pillAttrs(`setPrefStyle('${esc(s)}')`,prefs.style===s)}>${esc(s)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">Top Priority</div>
    <div class="pill-row">${PRIORITIES.map(p=>`<button ${pillAttrs(`setPrefPriority('${esc(p)}')`,prefs.priority===p)}>${esc(p)}</button>`).join("")}</div>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(1)">← Back</button>
    <button type="button" class="btn primary" onclick="findDestinations()" ${(prefs.interests.length===0||!prefs.style)?"disabled":""}>${ro?icon("sparkles"):icon("search")} ${ctaLabel}</button>
  </div>
</div>`;}
