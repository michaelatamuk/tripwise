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
function render(){
  S.maxPhase=Math.max(S.maxPhase||0,S.phase);
  renderStepper();
  _centerActiveStep();
  renderContextBar();
  updateModeBadge();
  const app=document.getElementById("app");
  const banner=S.editingFromSummary&&S.itinerary?editingBanner():"";
  app.innerHTML=msgs()+banner+renderCurrent();
  bindInputs();
  const onSummary=PHASES[S.phase].id==="summary";
  if(onSummary&&typeof saveActiveTripSnapshot==="function") saveActiveTripSnapshot();
  const sideCol=document.getElementById("sideCol");
  if(sideCol) sideCol.style.display=onSummary?"none":"flex";
  const container=document.querySelector(".container");
  if(container) container.classList.toggle("summary-full",onSummary);
  const contentEl=document.querySelector(".content");
  if(contentEl) contentEl.classList.toggle("summary-mode",onSummary);
  applyEventsOpenState();
  if(!onSummary) renderEvents();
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
