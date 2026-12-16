/* ── navigation ───────────────────────────────────────────────────── */
function setPhase(p){
  if (typeof window.arenaCancelIfRunning === 'function') window.arenaCancelIfRunning();
  if(p===9){ S.editingFromSummary=false; S._summaryView='overview'; S._summaryToolsOpen=false; if((S.mapDayFilter==='all'||!S.mapDayFilter) && typeof window!=='undefined' && window.matchMedia && window.matchMedia('(max-width: 820px)').matches) S.mapDayFilter='1'; }
  else if(S.phase===9 && S.itinerary) S.editingFromSummary=true;
  S.phase=p;
  S.maxPhase=Math.max(S.maxPhase||0,p);
  S.error=""; S.info="";
  render();
  window.scrollTo({top:0,behavior:"smooth"});
  if(PHASES[p]?.id==="summary"){ setTimeout(fireConfetti,400); startLocalTime(); startCountdown(); }
}
function openTripWizard(){
  S.planEntry="manual"; S._paOpen=false;
  if(typeof setPhase==="function") setPhase(0);
  else { S.phase=0; if(typeof render==="function") render(); }
}
if(typeof window!=="undefined") window.openTripWizard=openTripWizard;
function selectServer(mode){
  S.serverMode=mode;
  document.querySelectorAll(".server-pill").forEach(b=>b.classList.toggle("active",b.dataset.server===mode));
  const el=document.getElementById("serverStatus");
  if(el) el.textContent=SERVER_LABELS[mode]||mode;
}
function toggleInterest(i){
  const cur=(window.TripStore?TripStore.getInput().preferences.interests:S.prefs.interests)||[];
  const l=cur.includes(i)?cur.filter(x=>x!==i):[...cur,i];
  if(window.TripStore) TripStore.updateInput('preferences.interests', l);
  else S.prefs.interests=l;
  render();
}
function setBudgetFlexibility(f){
  if(window.TripStore) TripStore.updateInput('budget.flexibility', f); else S.budget.flexibility=f;
  render();
}
function setPrefStyle(s){
  if(window.TripStore) TripStore.updateInput('preferences.style', s); else S.prefs.style=s;
  render();
}
function setPrefPriority(p){
  if(window.TripStore) TripStore.updateInput('preferences.priority', p); else S.prefs.priority=p;
  render();
}
function setItineraryView(v){
  if(window.TripStore && typeof TripStore.setResults==="function") TripStore.setResults({itineraryView:v});
  else S.itineraryView=v;
  render();
}

/* ── Trip-scoped session reset (shared by new/sample/restore paths) ── */
function resetPerTripSessionState(){
  if(typeof S==="undefined"||!S) return;
  ["_replanUI","_mcUI","_planningAssistant","_editItemRef","_optimizerUI","_decisionUI","_liveUI","_reviewUI","_arenaUI","_spendUI","_tripExtrasUI","_calUI","_handoffUI","_bookingUI","_quotesUI"].forEach(k=>{ if(k in S) S[k]=null; });
  S.planEntry="assistant"; S._paOpen=false;
  S._assistantStepLog=[]; S._railMode="draft"; S._railMobileOpen=false; S._railFocusMode=null;
  S.agentEventLog=[]; S.agentDebugLog=[]; S.agentStatus=""; S._confettiFired=false;
  S.error=""; S.info="";
}
function resetTripIdentity(){
  if(typeof S==="undefined"||!S) return;
  S._serverTripId=null; S._serverRevisionSeq=null;
  S._savedEntryId=null; S._loadedFromSavedLibrary=false;
  S._tripTitle=null; S._richDemo=false; S._richBudget=null;
  S._locks={}; S._dayLocks={};
}

/* ── Instant Preview (Sample Trip) canonical state ─────────────────── */
function resetTripResults(){
  S.destinations=[]; S.selectedDest=null; S.destImages={}; S.destHeroImage=null;
  S.flights=[]; S.selectedFlight=null; S.flightsSkipped=false;
  S.hotels=[]; S.selectedHotel=null; S.hotelsSkipped=false; S.hotelImages={};
  S.carRentals=[]; S.selectedCar=null; S.carSkipped=false; S.carImages={};
  S.attractions=[]; S.selectedAttractions=[]; S.attractionsSkipped=false; S.attractionImages={};
  S.flightImages={};
  S.itinerary=null;
  S.weather=null; S.weatherStatus="idle"; S.weatherError=""; S.tripTimezone=null; S.destCoords=null;
  S.currencyRate=null; S.currencyStatus="idle"; S.currencyError="";
  S.agentEventLog=[]; S.agentStatus=""; S._confettiFired=false;
  S.maxPhase=0; S.editingFromSummary=false; S.mapDayFilter="all"; S.phrasesOpen=true;
  resetTripIdentity();
  resetPerTripSessionState();
  if(window.TripStore){
    if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
    if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
  }
}
function applyCanonicalSampleState({resetResults=false}={}){
  const d=_defaultTripDates(30,1); // 1 night · 2 days — matches the pre-built 2-day plan
  S.profile={adults:"2", children:"0", childAges:"", specialNeeds:"", origin:"Paris"};
  S.budget={total:"2000", currency:"USD ($)", dateFrom:d.dateFrom, dateTo:d.dateTo, flexibility:"±1 week"};
  S.prefs={interests:["Culture","Food"], style:"Mid-range comfort", priority:"Best experience"};
  if(window.TripStore && typeof TripStore.syncInputFromLegacy==="function") TripStore.syncInputFromLegacy();
  if(resetResults) resetTripResults();
}
async function previewFinishedTrip(){
  // One visible demo for users: the rich 5-day Barcelona & Costa Brava trip.
  if (typeof loadRichDemoTrip === "function") { await loadRichDemoTrip(); return; }
  startInstantPreview();
}
function startInstantPreview(){
  S.serverMode="sample";
  if(typeof _saveSettings==="function") _saveSettings();
  applyCanonicalSampleState({resetResults:true});
  S.phase=3; S.maxPhase=3;
  if(typeof updateModeBadge==="function") updateModeBadge();
  findDestinations();
}
function exitInstantPreview(){
  S.serverMode="jiuwenswarm";
  if(typeof _saveSettings==="function") _saveSettings();
  if(typeof updateModeBadge==="function") updateModeBadge();
  render();
}
function continueWithInstantPreview(){
  S.serverMode="sample";
  if(typeof resetTripResults==="function") resetTripResults();
  if(typeof applyCanonicalSampleState==="function") applyCanonicalSampleState({resetResults:false});
  if(typeof _saveSettings==="function") _saveSettings();
  if(typeof updateModeBadge==="function") updateModeBadge();
  S.phase=0; S.maxPhase=0; S.editingFromSummary=false; S._summaryView="overview";
  render();
  if(typeof showToast==="function"){
    showToast(typeof i18nT==="function"
      ? i18nT("error.switchedToPreview","Switched to Instant Preview — a ready-made example with no AI model needed.")
      : "Switched to Instant Preview — a ready-made example with no AI model needed.");
  }
}
function openPlanningModeSettings(){
  if(typeof showSettingsModal==="function"){
    showSettingsModal();
    if(typeof settingsSelectPane==="function") settingsSelectPane("planning");
  }
}
function selectDestination(i){
  if(S.selectedDest!==i){
    if(window.TripStore && typeof TripStore.setSelection==="function") TripStore.setSelection("destination", i);
    else S.selectedDest=i;
    S.flights=[]; S.selectedFlight=null; S.flightsSkipped=false;
    S.hotels=[]; S.selectedHotel=null; S.hotelsSkipped=false;
    S.carRentals=[]; S.selectedCar=null; S.carSkipped=false;
    S.attractions=[]; S.selectedAttractions=[]; S.attractionsSkipped=false;
    S.itinerary=null;
    S.weather=null; S.weatherStatus="idle"; S.weatherError=""; S.tripTimezone=null; S.originTimezone=null;
    S.currencyRate=null; S.currencyStatus="idle"; S.currencyError="";
    S.destHeroImage=null; S.destCoords=null; S._confettiFired=false;
    if(window.TripStore){
      if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
      if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
    }
  } else if(window.TripStore && typeof TripStore.setSelection==="function") {
    TripStore.setSelection("destination", i);
  }
  render();
}
function selectFlight(i){
  if(window.TripStore && typeof TripStore.setSelection==="function") TripStore.setSelection("flight", i); else S.selectedFlight=i;
  render();
}
function selectHotel(i){
  if(window.TripStore && typeof TripStore.setSelection==="function") TripStore.setSelection("hotel", i); else S.selectedHotel=i;
  render();
}
function selectCar(i){
  if(window.TripStore && typeof TripStore.setSelection==="function") TripStore.setSelection("car", i); else S.selectedCar=i;
  render();
}
function toggleAttraction(i){
  const cur=(window.TripStore?TripStore.getSelections().attractions:S.selectedAttractions)||[];
  const next=cur.includes(i)?cur.filter(x=>x!==i):[...cur,i];
  if(window.TripStore && typeof TripStore.setSelection==="function") TripStore.setSelection("attractions", next);
  else S.selectedAttractions=next;
  render();
}
function toggleCtx(){ S.ctxOpen=!S.ctxOpen; renderContextBar(); }
function toggleAgentLog(){
  if(_eventsMobile()){
    S.agentLogOpen=!S.agentLogOpen;
    applyEventsOpenState();
    if(S.agentLogOpen) renderEvents();
  }else{
    S._eventsCollapsed=S._eventsCollapsed===true?false:true;
    applyEventsOpenState();
    if(S._eventsCollapsed!==true) renderEvents();
  }
}
function toggleTechLog(){ S.techLogOpen=!S.techLogOpen; renderEvents(); }
