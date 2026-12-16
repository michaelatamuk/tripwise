/* ── phase renderer preferences ──────────────────────────────────────────────── */
function renderPreferences(){
  const T=(k,d)=>typeof i18nT==='function'?i18nT(k,d):d;
  const ro=S.serverMode==="sample";
  const prefs=window.TripStore?TripStore.getInput().preferences:{interests:S.prefs.interests,style:S.prefs.style,priority:S.prefs.priority};
  const pillAttrs=(onclick,active)=>`type="button" class="pill ${active?"selected":""}" aria-pressed="${active?"true":"false"}" ${ro?'aria-disabled="true"':`onclick="${onclick}"`}`;
  return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(T("prefs.title","What do you love on a trip?"))}</h2>
  </div>
  <div class="muted profile-defaults-hint" data-testid="profile-defaults-hint">${esc(T("profile.defaultsHint","Prefilled example — change any field."))}</div>
  <div><div class="label" style="margin-bottom:8px">${esc(T("prefs.interests","Interests (pick multiple)"))}</div>
    <div class="pill-row">${INTERESTS.map(i=>`<button ${pillAttrs(`toggleInterest('${esc(i)}')`,prefs.interests.includes(i))}>${esc(i)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">${esc(T("prefs.style","Travel Style"))}</div>
    <div class="pill-row">${STYLES.map(s=>`<button ${pillAttrs(`setPrefStyle('${esc(s)}')`,prefs.style===s)}>${esc(s)}</button>`).join("")}</div>
  </div>
  <div><div class="label" style="margin-bottom:8px">${esc(T("prefs.priority","Top Priority"))}</div>
    <div class="pill-row">${PRIORITIES.map(p=>`<button ${pillAttrs(`setPrefPriority('${esc(p)}')`,prefs.priority===p)}>${esc(p)}</button>`).join("")}</div>
  </div>
</div>`;}
