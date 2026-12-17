/* ── main render ──────────────────────────────────────────────────── */
function renderAssistantEntry(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const arrow=`<svg class="entry-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>`;
  const lock=`<svg class="entry-lock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10.5" width="14" height="9.5" rx="2.5"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/></svg>`;
  return `<section class="entry-panel" data-testid="assistant-entry" aria-labelledby="entryTitle">
    <div class="entry-intro">
      <h1 class="entry-title" id="entryTitle">${esc(_t("entry.headingLead","Where to"))} <em>${esc(_t("entry.headingAccent","next?"))}</em></h1>
      <p class="entry-lead">${esc(_t("entry.lead","Describe your trip \u2014 I'll draft the full plan."))}</p>
    </div>
    <div class="entry-assistant-host" id="entryAssistantHost"></div>
    <div class="entry-alts">
      <button type="button" class="entry-alt" id="entryManualBtn" onclick="choosePlanEntry('manual')">${esc(_t("entry.manualTitle","Or build it step by step"))} →</button>
      <button type="button" class="entry-alt" id="entrySampleBtn" onclick="previewFinishedTrip()">${esc(_t("entry.sampleTitle","See a sample trip"))} →</button>
    </div>
  </section>`;
}
function choosePlanEntry(mode){
  S.planEntry = mode === "assistant" ? "assistant" : "manual";
  S._paOpen = S.planEntry === "assistant";
  render();
  if (typeof window !== "undefined" && window.scrollTo) window.scrollTo({top:0,behavior:"smooth"});
}
if(typeof window!=="undefined"){ window.choosePlanEntry=choosePlanEntry; }
function renderCurrent(){
  if(S.loading) return loader();
  if(S.phase===0 && S.planEntry==="assistant") return renderAssistantEntry();
  switch(PHASES[S.phase].id){
    case "profile":       return renderProfile();
    case "budget":        return renderBudget();
    case "preferences":   return renderPreferences();
    case "destinations":  return renderDestinations();
    case "flights":       return renderFlights();
    case "accommodation": return renderHotels();
    case "carrental":     return renderCars();
    case "attractions":   return renderAttractions();
    case "itinerary":     return renderItinerary();
    case "summary":       return renderSummary();
    default: return "<div>Unknown phase</div>";
  }
}
function localizeStaticChrome(){
  if(typeof translateDom!=="function") return;
  ["eventsPane","sampleNote","contextBar"].forEach(id=>{const el=document.getElementById(id); if(el) translateDom(el);});
  [".app-header","header",".app-footer"].forEach(sel=>{const el=document.querySelector(sel); if(el) translateDom(el);});
}
function _syncEntryOverflow(){
  try{
    const app=document.getElementById("app");
    const onEntry=!!(app && app.classList.contains("entry-stage"));
    let need=false;
    if(onEntry){
      const panel=document.querySelector(".entry-panel");
      const header=document.querySelector(".header");
      const h=(header?header.offsetHeight:0)+(panel?panel.offsetHeight:0)+72;
      need=h>window.innerHeight;
    }
    document.body.classList.toggle("entry-needs-scroll", need);
    document.documentElement.classList.toggle("entry-needs-scroll", need);
  }catch(_){}
}
window._syncEntryOverflow=_syncEntryOverflow;
function render(){
  S.maxPhase=Math.max(S.maxPhase||0,S.phase);
  renderStepper();
  _centerActiveStep();
  renderContextBar();
  updateModeBadge();
  const app=document.getElementById("app");
  const entryScreen=S.phase===0 && S.planEntry!=="manual";
  const inBrief=S.phase<=2 && !entryScreen;
  const inPlan=S.phase>=3&&S.phase<=8;
  const onSummary=PHASES[S.phase].id==="summary";
  const onManage=!!(S.phase===9&&S._summaryView==="manage");
  const isTripView=onSummary&&!onManage;
  const showNav=!entryScreen&&(inBrief||inPlan);
  const showSide=!entryScreen&&S.phase<=8;
  document.body.classList.toggle("work-mode", onManage);
  document.body.classList.toggle("wizard-mode", S.phase<=8);
  document.body.classList.toggle("workspace-three-pane", showNav&&showSide);
  document.body.classList.toggle("workspace-trip-siblings", onSummary);
  app.classList.toggle("brief-stage", inBrief);
  app.classList.toggle("wizard-stage", S.phase<=8 && !entryScreen);
  app.classList.toggle("entry-stage", entryScreen);
  app.classList.toggle("plan-stage", inPlan);
  const banner=S.editingFromSummary&&S.itinerary?editingBanner():"";
  let bodyHtml=renderCurrent();
  let wizardProgress="";
  if(S.phase<=8 && !entryScreen){
    const stepsTotal=9;
    const pct=Math.round(((S.phase+1)/stepsTotal)*100);
    const stageName=(PHASES[S.phase]&&PHASES[S.phase].label)||"";
    const draftLabel=(typeof i18nT==="function")?i18nT("rail.title","Trip draft"):"Trip draft";
    wizardProgress=`<div class="mobile-wizard-progress" role="progressbar" aria-valuemin="1" aria-valuemax="${stepsTotal}" aria-valuenow="${S.phase+1}" aria-label="Planning progress">
      <div class="mwp-head">
        <span class="mwp-count">Step ${S.phase+1} of ${stepsTotal} <span class="mwp-sep" aria-hidden="true">·</span> <span class="mwp-name">${esc(stageName)}</span></span>
        <button type="button" class="mwp-draft-btn" id="mobileDraftBtn" onclick="openMobileDraftSheet(this)" aria-haspopup="dialog" aria-label="${esc(draftLabel)}">${esc(draftLabel)} ${icon("chevron","mwp-draft-chev")}</button>
      </div>
      <div class="mwp-track"><i style="width:${pct}%"></i></div>
    </div>`;
  }
  app.innerHTML=msgs()+banner+wizardProgress+bodyHtml;
  // Give wizard content its own framed panel so the title area and the form
  // content are visually separated instead of floating on the dark canvas.
  if (S.phase <= 8 && !entryScreen) {
    const stepHead = app.querySelector(".step-head");
    if (stepHead && stepHead.parentElement) {
      const panel = document.createElement("div");
      panel.className = "wizard-step-body";
      let node = stepHead.nextSibling;
      while (node) { const next = node.nextSibling; panel.appendChild(node); node = next; }
      stepHead.parentElement.appendChild(panel);
    }
  }
  bindInputs();
  if(entryScreen){
    // Leaving the wizard (New trip / logo / Back to start) must remove the
    // body-attached mobile action dock, otherwise Next lingers on the entry screen.
    document.querySelectorAll('body > .wizard-actions.mobile-wizard-actions').forEach(n=>n.remove());
    if(typeof window.closeMobileDraftSheet==="function" && document.getElementById("mobileDraftSheet")) window.closeMobileDraftSheet();
  }
  if(!entryScreen && typeof injectWizardActions==="function") injectWizardActions(app);
  if(typeof injectPlanningAssistant==="function") injectPlanningAssistant(app);
  _syncEntryOverflow();
  if(!entryScreen && typeof injectTripRailMobile==="function") injectTripRailMobile(app);
  if(onSummary&&typeof saveActiveTripSnapshot==="function") saveActiveTripSnapshot();
  const navRail=document.getElementById("navRail");
  const navInner=document.getElementById("navRailInner");
  let navHtml="";
  if(showNav&&typeof renderUnifiedNav==="function"){
    navHtml=renderUnifiedNav();
  }
  if(navRail){ navRail.hidden=!navHtml; if(navInner){ navInner.innerHTML=navHtml; if(navHtml&&typeof translateDom==="function") translateDom(navInner); } }
  const sideCol=document.getElementById("sideCol");
  if(sideCol) sideCol.style.display=showSide?"flex":"none";
  const container=document.querySelector(".container");
  if(container){ container.classList.toggle("summary-full",onSummary&&!onManage); container.classList.toggle("wizard-full",S.phase<=8); container.classList.toggle("work-full",onManage); }
  const contentEl=document.querySelector(".content");
  if(contentEl){
    contentEl.classList.toggle("summary-mode",isTripView);
    contentEl.classList.toggle("overview-shell",isTripView);
    contentEl.classList.toggle("planning-shell",S.phase<=8);
    contentEl.classList.toggle("work-shell",onManage);
    contentEl.classList.toggle("has-nav",showNav);
    contentEl.classList.toggle("has-context",showSide);
    contentEl.classList.toggle("no-context",!showSide);
    contentEl.classList.toggle("has-side",showSide);
    contentEl.classList.toggle("entry-shell",entryScreen);
  }
  applyEventsOpenState();
  if(showSide) renderEvents();
  if(!entryScreen && typeof renderTripRail==="function") renderTripRail();
  if(typeof translateDom==="function") translateDom(app);
  localizeStaticChrome();
  document.documentElement.classList.remove("app-booting");
  if(typeof schedulePlanningAdvisories==="function") schedulePlanningAdvisories();
  if(typeof refreshAgentShell==="function") refreshAgentShell();
  if(typeof window._syncNewTripButtons==="function") window._syncNewTripButtons();
  if(typeof _centerPlanSubtab==="function") _centerPlanSubtab();
  if(typeof _syncWorkRailAccordion==="function") _syncWorkRailAccordion();

  if(onSummary){
    setTimeout(initTripMap,50); startLocalTime(); startCountdown();
    if (typeof _syncSaveTripButton === "function") _syncSaveTripButton();
    if (typeof _refreshTripHealth === "function") setTimeout(() => _refreshTripHealth(false), 30);
  }
}
if(typeof window!=="undefined"){
  window.addEventListener("resize",function(){ if(typeof applyEventsOpenState==="function") applyEventsOpenState(); });
}
async function _applySmartDefaultMode(){
  // Respect an explicit saved choice; only auto-pick a working tool for first run.
  let saved=null;
  try{ saved=JSON.parse(localStorage.getItem('tw_settings_v1')||'null'); }catch(_){}
  if(saved && saved.serverMode) return;
  try{
    const cfg=await fetch('/api/config').then(r=>r.json());
    S._modeAvailability=cfg.modes||{};
    const cur=cfg.modes && cfg.modes[S.serverMode];
    if(cur && cur.available===false){
      const pref=cfg.default_server_mode;
      const pick=(pref && cfg.modes[pref] && cfg.modes[pref].available) ? pref
        : ((cfg.modes.openjiuwen && cfg.modes.openjiuwen.available) ? 'openjiuwen'
          : ((cfg.modes.sample && cfg.modes.sample.available) ? 'sample' : S.serverMode));
      if(pick && pick!==S.serverMode){
        S.serverMode=pick;
        if(typeof updateModeBadge==="function") updateModeBadge();
      }
    }
  }catch(_){}
}
(async()=>{
  let fromLink=false;
  try{ fromLink=await _loadFromHash(); }catch(_){}
  if(!fromLink){
    try{
      if(typeof restoreActiveTripOffline==="function") restoreActiveTripOffline();
    }catch(_){}
    try{ await _applySmartDefaultMode(); }catch(_){}
  }
  render();
  if(typeof loadMemoryDefaults==="function") loadMemoryDefaults(true);
})();


window.addEventListener("resize", () => setTimeout(() => { if (typeof window._syncEntryOverflow === "function") window._syncEntryOverflow(); }, 60));
window.addEventListener("orientationchange", () => setTimeout(() => { if (typeof window._syncEntryOverflow === "function") window._syncEntryOverflow(); }, 120));
