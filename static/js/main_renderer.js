/* ── main render ──────────────────────────────────────────────────── */
function renderCurrent(){
  if(S.loading) return loader();
  switch(PHASES[S.phase].id){
    case "profile":       return (typeof renderWizardMemoryHint === "function" ? renderWizardMemoryHint("profile") : "") + renderProfile();
    case "budget":        return (typeof renderWizardMemoryHint === "function" ? renderWizardMemoryHint("budget") : "") + renderBudget();
    case "preferences":   return (typeof renderWizardMemoryHint === "function" ? renderWizardMemoryHint("preferences") : "") + renderPreferences();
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
  ["eventsPane","sampleNote"].forEach(id=>{const el=document.getElementById(id); if(el) translateDom(el);});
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
  const onManage=!!(S.phase===9&&S._summaryView==="manage");
  document.body.classList.toggle("work-mode", onManage);
  app.classList.toggle("brief-stage", inBrief);
  app.classList.toggle("wizard-stage", S.phase<=8);
  app.classList.toggle("plan-stage", inPlan);
  const banner=S.editingFromSummary&&S.itinerary?editingBanner():"";
  let bodyHtml;
  if(inBrief&&typeof renderBriefSubtabs==="function"){
    bodyHtml=`<div class="plan-stage-layout brief-stage-layout">${renderBriefSubtabs()}<div class="plan-stage-content">${renderCurrent()}</div></div>`;
  }else if(inPlan&&typeof renderPlanSubtabs==="function"){
    bodyHtml=`<div class="plan-stage-layout">${renderPlanSubtabs()}<div class="plan-stage-content">${renderCurrent()}</div></div>`;
  }else{
    bodyHtml=renderCurrent();
  }
  app.innerHTML=msgs()+banner+bodyHtml;
  bindInputs();
  const onSummary=PHASES[S.phase].id==="summary";
  if(onSummary&&typeof saveActiveTripSnapshot==="function") saveActiveTripSnapshot();
  const sideCol=document.getElementById("sideCol");
  if(sideCol) sideCol.style.display=onSummary?"none":"flex";
  const container=document.querySelector(".container");
  if(container){ container.classList.toggle("summary-full",onSummary); container.classList.toggle("wizard-full",S.phase<=8); }
  const contentEl=document.querySelector(".content");
  if(contentEl) contentEl.classList.toggle("summary-mode",onSummary);
  applyEventsOpenState();
  if(!onSummary) renderEvents();
  if(typeof translateDom==="function") translateDom(app);
  localizeStaticChrome();
  if(typeof _centerPlanSubtab==="function") _centerPlanSubtab();
  if(onSummary){ setTimeout(initTripMap,50); startLocalTime(); startCountdown(); }
}
(async()=>{
  let fromLink=false;
  try{ fromLink=await _loadFromHash(); }catch(_){}
  if(!fromLink){
    try{
      if(typeof restoreActiveTripOffline==="function") restoreActiveTripOffline();
    }catch(_){}
  }
  render();
  if(typeof loadMemoryDefaults==="function") loadMemoryDefaults(true);
})();
