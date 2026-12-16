/* ── main render ──────────────────────────────────────────────────── */
function renderCurrent(){
  if(S.loading) return loader();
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
function render(){
  S.maxPhase=Math.max(S.maxPhase||0,S.phase);
  renderStepper();
  _centerActiveStep();
  renderContextBar();
  updateModeBadge();
  const app=document.getElementById("app");
  const inBrief=S.phase<=2;
  const inPlan=S.phase>=3&&S.phase<=8;
  const onSummary=PHASES[S.phase].id==="summary";
  const onManage=!!(S.phase===9&&S._summaryView==="manage");
  const isTripView=onSummary&&!onManage;
  const showNav=inBrief||inPlan;
  const showSide=S.phase<=8;
  document.body.classList.toggle("work-mode", onManage);
  document.body.classList.toggle("wizard-mode", S.phase<=8);
  document.body.classList.toggle("workspace-three-pane", showNav&&showSide);
  document.body.classList.toggle("workspace-trip-siblings", onSummary);
  app.classList.toggle("brief-stage", inBrief);
  app.classList.toggle("wizard-stage", S.phase<=8);
  app.classList.toggle("plan-stage", inPlan);
  const banner=S.editingFromSummary&&S.itinerary?editingBanner():"";
  let bodyHtml=renderCurrent();
  app.innerHTML=msgs()+banner+bodyHtml;
  // Give wizard content its own framed panel so the title area and the form
  // content are visually separated instead of floating on the dark canvas.
  if (S.phase <= 8) {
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
  if(typeof injectWizardActions==="function") injectWizardActions(app);
  if(typeof injectPlanningAssistant==="function") injectPlanningAssistant(app);
  if(typeof injectTripRailMobile==="function") injectTripRailMobile(app);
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
  }
  applyEventsOpenState();
  if(showSide) renderEvents();
  if(typeof renderTripRail==="function") renderTripRail();
  if(typeof translateDom==="function") translateDom(app);
  localizeStaticChrome();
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
