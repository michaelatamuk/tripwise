/* ── API call ─────────────────────────────────────────────────────── */
function _errText(key,fallback){
  return (typeof i18nT==="function")?i18nT(key,fallback):fallback;
}
function _errForStatus(status){
  if(status===502||status===503||status===504){
    return _errText("err.serverRestarting","The server is restarting or waking up. Please wait 15–30 seconds and press Try Again. On the free demo the first wake-up can take up to a minute.");
  }
  if(status===401) return _errText("err.login","Login required. Reload the page and sign in again.");
  if(status===429) return _errText("err.tooMany","Too many requests right now. Please wait a minute and try again.");
  return _errText("err.server","The server could not complete the request (code {status}). Please try again in a minute.").replace("{status}",String(status||""));
}
async function _describeHttpError(res){
  let text="";
  try{ text=await res.text(); }catch(_){}
  let msg="";
  if(text){
    try{
      const parsed=JSON.parse(text);
      const e=parsed&&(parsed.error||parsed);
      if(typeof e==="string") msg=e;
      else if(e&&typeof e==="object") msg=e.message||e.detail||e.msg||"";
    }catch(_){}
  }
  const clean=String(msg||"").trim();
  // Never show raw HTML proxy pages (Render 502/503/504) to travellers.
  const isHtml=/^<!doctype|^<html|<html[\s>]|<\/html>|bad gateway|service unavailable|gateway timeout/i.test(text);
  if(clean && !isHtml && ![502,503,504].includes(res.status)) return clean;
  if(isHtml && ![502,503,504].includes(res.status) && res.status<500) return _errForStatus(res.status);
  if(res.status===502||res.status===503||res.status===504||isHtml) return _errForStatus(502);
  return _errForStatus(res.status);
}
function _streamErrorText(e){
  const msg=String((e&&e.message)||"");
  const code=e&&e.code;
  if(code==="gateway_unavailable"||/connect call failed|connection refused|failed to connect|getaddrinfo|name or service not known|no route to host|invalid uri/i.test(msg)){
    return _errText("err.gatewayUnavailable","Deep Planning isn't available right now. Continue with Instant Preview, or choose another planning mode in Settings.");
  }
  if(code==="missing_key"||/no model api key/i.test(msg)){
    return _errText("err.missingKey","Quick Planning needs a model API key. Add one in Settings → Planning & AI, or continue with Instant Preview.");
  }
  if(code==="sdk_missing"||/sdk is not installed|openjiuwen native sdk/i.test(msg)){
    return _errText("err.sdkMissing","Quick Planning isn't available on this server. Use Instant Preview, or run TripWise locally with full dependencies.");
  }
  if(code==="planning_timeout"||/timeout after/i.test(msg)){
    return _errText("err.timeout","Planning took too long and was stopped. Please try again; if it repeats on the free demo, use Instant Preview.");
  }
  if(code==="bad_key"||/invalid api key|incorrect api key|authentication_error|unauthorized|status code 401|\b401\b|\b403\b/i.test(msg)){
    return _errText("err.badKey","The model rejected the API key. Check the key in Settings → Quick Planning and click Save connections.");
  }
  if(code==="rate_limited"||/rate limit|too many requests|\b429\b/i.test(msg)){
    return _errText("err.tooMany","Too many requests right now. Please wait a minute and try again.");
  }
  if(code==="network_error"){
    return _errText("err.providerNetwork","Could not reach the model provider. Check your internet connection and try again.");
  }
  if(code==="provider_error"){
    console.warn("TripWise model provider error:",msg);
    return _errText("err.provider","The model provider returned an error. Check the model name, base URL and API key in Settings → Quick Planning.");
  }
  return msg||_errText("err.stream","The planning service returned an error. Please try again or use Instant Preview.");
}
async function callBackend(task){
  const d=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  const selAttr=S.selectedAttractions.map(i=>S.attractions[i]).filter(Boolean);
  const _ctrl = (typeof AbortController!=="undefined") ? new AbortController() : null;
  if(_ctrl && typeof window!=="undefined") window._travelAbortController = _ctrl;
  const _stopped = () => { const e=new Error("__stopped__"); e.code="stopped"; return e; };
  S.agentEventLog=[];
  S.agentStatus={icon:"link",text:(typeof uiText==="function"?uiText("Connecting..."):"Connecting...")};
  render();

  let res;
  try{
    res=await fetch(S.apiEndpoint+"/stream",{
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({
        task,
        serverMode: S.serverMode,
        jiuwenswarm_mode: S.jiuwenswarm_mode,
        context: buildContextText(),
        currency: _ccyCode(),
        dest_name: d?`${d.name}, ${d.country}`:"",
        num_days: days(S.budget.dateFrom,S.budget.dateTo),
        selected_attractions: task==="itinerary"?selAttr:[],
        num_destinations: S.numDestinations||2,
        num_flights: S.numFlights||2,
        num_hotels: S.numHotels||2,
        num_car_rentals: S.numCarRentals||2,
        num_attractions: S.numAttractions||2,
        language: (typeof getLocale==="function"?getLocale():(S.locale||"en")),
      }),
      signal: _ctrl ? _ctrl.signal : undefined,
    });
  }catch(err){
    if(typeof window!=="undefined") window._travelAbortController=null;
    if((typeof window!=="undefined" && window._planStopRequested) || (err && err.name==="AbortError")){
      if(typeof window!=="undefined" && window._planStopRequested) throw _stopped();
    }
    console.warn("TripWise request failed before response",err);
    throw new Error(_errText("err.network","No connection to the server. Check your internet and press Try Again. On the free demo the server may be waking up or restarting — wait 15–30 seconds."));
  }
  if(!res.ok) throw new Error(await _describeHttpError(res));
  if(!res.body) throw new Error(_errText("err.interrupted","The server stopped responding before the plan was ready. Press Try Again; if it repeats on the free demo, use Instant Preview."));

  const reader=res.body.getReader();
  const dec=new TextDecoder();
  let buf="",finalData=null;

  try{
    while(true){
      const {done,value}=await reader.read();
      if(done) break;
      buf+=dec.decode(value,{stream:true});
      const lines=buf.split("\n");
      buf=lines.pop();
      for(const line of lines){
        if(!line.startsWith("data: ")) continue;
        const raw=line.slice(6).trim();
        if(!raw) continue;
        try{
          const e=JSON.parse(raw);
          if(e._type==="done"){ finalData=e.data; }
          else if(e._type==="error"){ throw new Error(_streamErrorText(e)); }
          else{ const ev=parseSSEEvent(e); updateStatus(ev.icon,ev.text,ev.streamKey||e.event,e.raw); }
        }catch(err){
          if(err.message&&!err.message.includes("JSON")) throw err;
        }
      }
    }
  }catch(err){
    if(typeof window!=="undefined") window._travelAbortController=null;
    if((typeof window!=="undefined" && window._planStopRequested) || (err && err.name==="AbortError")){
      if(typeof window!=="undefined" && window._planStopRequested) throw _stopped();
      throw err;
    }
    if(err&&err.message&&!/failed to fetch|networkerror|load failed|terminated|aborted/i.test(err.message)) throw err;
    console.warn("TripWise stream interrupted",err);
    throw new Error(_errText("err.interrupted","The server stopped responding before the plan was ready. It may have restarted or run out of memory. Press Try Again; if it repeats on the free demo, use Instant Preview."));
  }
  if(typeof window!=="undefined") window._travelAbortController=null;
  if(typeof window!=="undefined" && window._planStopRequested) throw _stopped();
  if(finalData==null) throw new Error(_errText("err.interrupted","The server stopped responding before the plan was ready. It may have restarted or run out of memory. Press Try Again; if it repeats on the free demo, use Instant Preview."));
  const parsed=parseJSON(finalData);
  if(parsed==null) throw new Error("Could not parse response. finalData=" + JSON.stringify(finalData));
  return parsed;
}

async function runTask(task,onSuccess,onError){
  S.loading=true; S.error=""; S.info="";
  // Open the live activity panel while planning on desktop; collapsed chip on mobile
  S.agentLogOpen = (typeof window!=="undefined" && window.innerWidth>820);
  render();
  startTimer();
  try{
    const data=await callBackend(task);
    onSuccess(data);
    if(typeof window.recordTaskActivity==="function") window.recordTaskActivity(task, data);
    stopTimer();
  }
  catch(err){
    stopTimer();
    S.error=err.message||String(err);
    if(onError) onError(err);
  }
  finally{
    S.loading=false;
    S.agentLogOpen=false;
    if(typeof _autoCollapseEvents==="function") _autoCollapseEvents();
    render();
    window.scrollTo({top:0,behavior:"smooth"});
  }
}
