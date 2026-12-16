/* ── Share trip URL (compact snapshot + optional deflate compression) ── */
const _SHARE_KEYS=[
  "phase","serverMode","jiuwenswarm_mode","profile","budget","prefs",
  "destinations","selectedDest",
  "flights","selectedFlight","flightsSkipped",
  "hotels","selectedHotel","hotelsSkipped",
  "carRentals","selectedCar","carSkipped",
  "attractions","selectedAttractions","attractionsSkipped",
  "itinerary","maxPhase","itineraryView","_richBudget","_richDemo","_locks","_dayLocks"
];
/* Compact key map: keeps shared/saved payloads small while preserving all data */
const _SHARE_MAP={
  phase:"ph",serverMode:"sm",jiuwenswarm_mode:"jm",profile:"pf",budget:"bd",prefs:"pr",
  destinations:"ds",selectedDest:"sd",flights:"fl",selectedFlight:"sf",flightsSkipped:"fs",
  hotels:"ht",selectedHotel:"sh",hotelsSkipped:"hs",carRentals:"cr",selectedCar:"sc",carSkipped:"cs",
  attractions:"at",selectedAttractions:"sa",attractionsSkipped:"as",itinerary:"it",maxPhase:"mp",itineraryView:"iv",
  adults:"ad",children:"ch",childAges:"ca",specialNeeds:"sn",origin:"or",
  total:"to",currency:"cu",dateFrom:"df",dateTo:"dt",flexibility:"fx",
  interests:"in",style:"st",priority:"pi",
  name:"nm",country:"cy",description:"de",matchScore:"ms",budgetScore:"bs",weatherScore:"ws",
  estFlightCost:"ef",estHotelPerNight:"eh",highlights:"hl",
  airline:"al",route:"rt",departTime:"dpt",arriveTime:"art",duration:"du",stops:"sp",price:"pc",
  class:"cl",pros:"po",returnRoute:"rr",returnDepartTime:"rdt",returnArriveTime:"rat",returnDuration:"rdu",
  type:"ty",neighborhood:"nb",pricePerNight:"pn",rating:"rg",amenities:"am",
  company:"co",carType:"ct",model:"md",pricePerDay:"pd",transmission:"tr",features:"fe",pickupLocation:"pl",
  estimatedCost:"ec",tips:"tp",url:"ur",
  title:"ti",summary:"su",days:"dy",day:"da",items:"im",time:"tm",activity:"ac",location:"lo",cost:"cs2",notes:"nt",lat:"la",lng:"ln"
};
const _SHARE_UNMAP={};
Object.entries(_SHARE_MAP).forEach(([k,v])=>{_SHARE_UNMAP[v]=k;});
const _SHARE_SKIP=new Set(["imageSearchQuery","budgetBreakdown","totalEstimatedCost"]);
function _remapKeys(v,map,skipEmptyStrings=true){
  if(Array.isArray(v)) return v.map(x=>_remapKeys(x,map,skipEmptyStrings));
  if(v&&typeof v==="object"){
    const out={};
    Object.keys(v).forEach(k=>{
      if(_SHARE_SKIP.has(k)) return;
      const val=v[k];
      if(skipEmptyStrings&&val==="") return;
      out[map[k]||k]=_remapKeys(val,map,skipEmptyStrings);
    });
    return out;
  }
  return v;
}
function _compactSnapshot(){
  const snap={};
  _SHARE_KEYS.forEach(k=>{
    if(k==="phase"){ snap.phase=S.phase; return; }
    if(S[k]!==undefined){
      // Deep copy arrays/objects so trimming never mutates live state
      snap[k]=(S[k]&&typeof S[k]==="object")?JSON.parse(JSON.stringify(S[k])):S[k];
    }
  });
  // Trim bulky descriptive fields that aren't needed to view a finished trip.
  // Selected items keep everything the summary renders; unselected items keep
  // just enough structure for list indices and selections to stay valid.
  (snap.destinations||[]).forEach(d=>{ delete d.description; delete d.highlights; delete d.estFlightCost; delete d.estHotelPerNight; });
  (snap.attractions||[]).forEach((a,i)=>{
    if((snap.selectedAttractions||[]).includes(i)){
      // Keep selected attraction details and coordinates so saved trips reopen
      // with their descriptions and map pins intact.
      delete a.imageSearchQuery;
    }else{
      const keep=["name","type","estimatedCost","duration","rating"];
      Object.keys(a).forEach(k=>{ if(!keep.includes(k)) delete a[k]; });
    }
  });
  (snap.hotels||[]).forEach((h,i)=>{ if(i!==S.selectedHotel) delete h.description; });
  (snap.flights||[]).forEach((f,i)=>{ if(i!==S.selectedFlight) delete f.pros; });
  return _remapKeys(snap,_SHARE_MAP);
}
function _restoreSnapshot(snap){
  // Supports both compact-key and legacy full-key snapshots
  const hasCompact=snap&&typeof snap==="object"&&Object.keys(snap).some(k=>Object.prototype.hasOwnProperty.call(_SHARE_UNMAP,k));
  return hasCompact?_remapKeys(snap,_SHARE_UNMAP,false):snap;
}
function _afterTripRestore(){
  S._summaryView='overview'; S._summaryToolsOpen=false;
  S.phase=Number(S.phase)||0;
  S.maxPhase=Math.max(Number(S.maxPhase)||0, S.phase);
  S.loading=false; S.lastFailedTask=null; S._confirmDeleteTrip=null;
  S.agentLogOpen=false; S.techLogOpen=false; S.ctxOpen=false;
  if(typeof resetPerTripSessionState==='function') resetPerTripSessionState();
  else { S.agentEventLog=[]; S.agentStatus=""; S.error=""; S.info=""; }
  S.editingFromSummary=false;
  // Always sync the store caches, even for a draft with no destination yet.
  if(window.TripStore){
    if(typeof TripStore.syncInputFromLegacy==="function") TripStore.syncInputFromLegacy();
    if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
    if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
  }
  S.destImages=S.destImages||{}; S.destHeroImage=null;
  if((S.mapDayFilter==='all'||!S.mapDayFilter) && typeof window!=='undefined' && window.matchMedia && window.matchMedia('(max-width: 820px)').matches) S.mapDayFilter='1';
  S.hotelImages=S.hotelImages||{}; S.carImages=S.carImages||{}; S.flightImages=S.flightImages||{}; S.attractionImages=S.attractionImages||{};
  S.weather=null; S.weatherStatus="idle"; S.weatherError=""; S.tripTimezone=null; S.originTimezone=null;
  S.currencyRate=null; S.currencyStatus="idle"; S.currencyError="";
  if(S.selectedDest==null||!S.destinations||!S.destinations[S.selectedDest]) return;
  S.weatherStatus="loading"; S.currencyStatus="loading";
  fetchDestHeroImage(); fetchDestinationImages();
  if(S.budget&&S.budget.dateFrom&&S.budget.dateTo){ fetchDestWeather(); fetchCurrencyRate(); }
  if(S.hotels&&S.hotels.length) fetchHotelImages();
  if(S.carRentals&&S.carRentals.length) fetchCarImages();
  if(S.attractions&&S.attractions.length) fetchAttractionImages();
  if(S.flights&&S.flights.length) fetchFlightImages();
}

async function _b64encode(bytes){
  let bin="";
  for(let i=0;i<bytes.length;i++) bin+=String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
}
function _b64decode(str){
  let s=str.replace(/-/g,"+").replace(/_/g,"/");
  while(s.length%4) s+="=";
  const bin=atob(s);
  const bytes=new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++) bytes[i]=bin.charCodeAt(i);
  return bytes;
}
async function _deflateBytes(text){
  const cs=new CompressionStream("deflate-raw");
  const writer=cs.writable.getWriter();
  writer.write(new TextEncoder().encode(text));
  writer.close();
  return new Uint8Array(await new Response(cs.readable).arrayBuffer());
}
async function _inflateBytes(bytes){
  const ds=new DecompressionStream("deflate-raw");
  const writer=ds.writable.getWriter();
  writer.write(bytes);
  writer.close();
  return await new Response(ds.readable).text();
}

async function shareTrip(){
  try{
    const json=JSON.stringify(_compactSnapshot());
    let hash="";
    if(typeof CompressionStream!=="undefined"){
      try{
        hash="tripz="+await _b64encode(await _deflateBytes(json));
      }catch(_){
        hash="trip="+await _b64encode(new TextEncoder().encode(json));
      }
    }else{
      hash="trip="+await _b64encode(new TextEncoder().encode(json));
    }
    const url=`${location.origin}${location.pathname}#${hash}`;
    await navigator.clipboard.writeText(url);
    const btn=document.getElementById('shareTripBtn');
    if(btn){
      const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
      btn.innerHTML=`${icon("check")} ${esc(_t("trip.linkCopied","Link copied!"))}`;
      btn.classList.add('success');
      setTimeout(()=>{btn.innerHTML=`${icon("share")} ${esc(_t("trip.shareLink","Share trip link"))}`;btn.classList.remove('success');},2500);
    }
    showToast(`Share link copied · ${url.length.toLocaleString()} characters`);
  }catch(e){
    try{
      const fallback=`${location.origin}${location.pathname}#trip=${await _b64encode(new TextEncoder().encode(JSON.stringify(_compactSnapshot())))}`;
      window.prompt('Copy this share link:', fallback);
    }catch(_){ showToast('Could not generate share link.','error'); }
  }
}

async function _loadFromHash(){
  try{
    const h=location.hash||"";
    if(!h.startsWith('#trip=')&&!h.startsWith('#tripz=')) return false;
    let json="";
    if(h.startsWith('#tripz=')){
      const bytes=_b64decode(h.slice(7));
      json=await _inflateBytes(bytes);
    }else{
      const bytes=_b64decode(h.slice(6));
      json=new TextDecoder().decode(bytes);
    }
    const state=_restoreSnapshot(JSON.parse(json));
    Object.assign(S,state);
    S._savedEntryId=null; S._loadedFromSavedLibrary=false; S._serverTripId=null; S._serverRevisionSeq=null;
    history.replaceState(null,'',location.pathname);
    _afterTripRestore();
    if(PHASES[S.phase]?.id==="summary"){ setTimeout(()=>{ fireConfetti(); startLocalTime(); startCountdown(); initTripMap(); },80); }
    return true;
  }catch(e){
    console.warn('Could not restore trip from URL:',e);
    history.replaceState(null,'',location.pathname);
    showToast('That share link could not be restored.','error');
    return false;
  }
}
