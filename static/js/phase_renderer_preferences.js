/* ── phase renderer preferences ──────────────────────────────────────────────── */
function renderPreferences(){
  const ro=S.serverMode==="sample";
  const pillAttrs=(onclick,active)=>`type="button" class="pill ${active?"selected":""}" aria-pressed="${active?"true":"false"}" ${ro?'aria-disabled="true"':`onclick="${onclick}"`}`;
  const ctaLabel=ro?"Show sample trip":"Discover Destinations";
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("target")} Step 3 · Preferences</div>
    <h2 class="title">What excites you?</h2>
    <p class="desc">Choose your interests and travel style.</p>
  </div>
  ${sampleInputBanner()}
  <div><div class="label" style="margin-bottom:8px">Interests (pick multiple)</div>
    <div class="pill-row">${INTERESTS.map(i=>`<button ${pillAttrs(`toggleInterest('${esc(i)}')`,S.prefs.interests.includes(i))}>${esc(i)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">Travel Style</div>
    <div class="pill-row">${STYLES.map(s=>`<button ${pillAttrs(`S.prefs.style='${esc(s)}';render()`,S.prefs.style===s)}>${esc(s)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">Top Priority</div>
    <div class="pill-row">${PRIORITIES.map(p=>`<button ${pillAttrs(`S.prefs.priority='${esc(p)}';render()`,S.prefs.priority===p)}>${esc(p)}</button>`).join("")}</div>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(1)">← Back</button>
    <button type="button" class="btn primary" onclick="findDestinations()" ${(S.prefs.interests.length===0||!S.prefs.style)?"disabled":""}>${ro?icon("sparkles"):icon("search")} ${ctaLabel}</button>
  </div>
</div>`;}
