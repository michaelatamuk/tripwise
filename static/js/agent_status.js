/* ── agent status ─────────────────────────────────────────────────── */
function getEventClass(evt){
  if(evt.includes("🤖")||evt.includes("Agent call:")||evt.includes("Asking "))return "agent-call";
  if(evt.includes("📨")||evt.includes("Agent result:")||evt.includes("returned results"))return "agent-result";
  if(evt.includes("🔍")||evt.includes("🌐")||evt.includes("🔧")||evt.includes("Using tool")||evt.includes("Searching")||evt.includes("Reading a web"))return "tool-call";
  if(evt.includes("📥")||evt.includes("Result:")||evt.includes("results received")||evt.includes("content received"))return "tool-result";
  if(evt.includes("💬")||evt.includes("Agent response")||evt.includes("✅")||evt.includes("Final answer")||evt.includes("ready"))return "agent-response";
  if(evt.includes("🔗")||evt.includes("📦")||evt.includes("Connecting")||evt.includes("Connected"))return "system";
  return "";
}
function _now24(){ return new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}); }
function _eventT(key,fallback){
  try{ if(typeof i18nT==="function"){ const v=i18nT(key,fallback); if(v&&v!==key) return v; } }catch(_){}
  return fallback;
}
/* Turn raw engine/tool log lines into short human updates (used in rail + activity). */
function humanizeEventText(text){
  const raw=String(text==null?"":text).trim();
  if(!raw) return "";
  let m=raw.match(/^Asking specialist agent "([^"]+)" for help/i);
  if(m){
    const sample=/sample/i.test(m[1]);
    return sample?_eventT("events.preparing","Preparing the sample trip…"):_eventT("events.specialistWorking","Assistant is working on your trip…");
  }
  if(/^Loading the pre-built sample trip/i.test(raw)) return _eventT("events.sampleLoading","Loading the sample trip…");
  if(/^Preparing example itinerary/i.test(raw)) return _eventT("events.itineraryPreparing","Building your itinerary…");
  if(/^Preparing example /i.test(raw)) return _eventT("events.preparing","Preparing the sample trip…");
  if(/^Sample trip ready/i.test(raw)) return _eventT("events.sampleReady","Sample trip ready");
  if(/^Connecting to the planner/i.test(raw)) return _eventT("events.connecting","Connecting to the planner…");
  if(/^Connected$/i.test(raw)) return _eventT("events.connected","Connected");
  if(/^Acknowledged$/i.test(raw)) return _eventT("events.ack","Acknowledged");
  if(/^Session started$/i.test(raw)) return _eventT("events.sessionStarted","Session started");
  if(/^Thinking about your trip/i.test(raw)) return _eventT("events.thinking","Thinking about your trip…");
  if(/^Finished thinking$/i.test(raw)) return _eventT("events.thought","Finished thinking");
  if(/^Refining the plan/i.test(raw)) return _eventT("events.refining","Refining the plan…");
  if(/^Plan refined$/i.test(raw)) return _eventT("events.refined","Plan refined");
  if(/^Final answer ready$/i.test(raw)) return _eventT("events.finalReady","Final answer ready");
  if(/^Response complete$/i.test(raw)) return _eventT("events.responseComplete","Response complete");
  if(/^(Specialist is using a tool|Specialist received tool results|Specialist activity|Running \w+|Updating |Model call|Token usage|Context usage)/i.test(raw)) {
    return _eventT("events.working","Assistant is working…");
  }
  return raw.length>180?raw.slice(0,180)+"…":raw;
}
if(typeof window!=="undefined") window.humanizeEventText=humanizeEventText;

let _deltaFlushTimer=null;
function _flushDelta(){
  _deltaFlushTimer=null;
  renderEvents();
}
function _isStreamEvent(t){
  return t==="chat.delta" || t==="chat.reasoning" || (typeof t==="string" && t.startsWith("subagent:"));
}
const _EMOJI_TO_ICON={"✨":"sparkles","🌍":"globe","✈️":"plane","🏨":"bed","🚗":"car","🎭":"ticket","📅":"calendar","✅":"check"};

/* An event is expandable only when it carries a real payload beyond the summary */
function _hasDetail(e){
  const raw=String(e.raw||"").trim();
  return !!raw && raw!==String(e.text||"").trim();
}
function _autoCollapseEvents(){
  const keepOpen=S.loading?4:2;
  let open=0;
  for(let i=S.agentEventLog.length-1;i>=0;i--){
    const e=S.agentEventLog[i];
    if(!_hasDetail(e)||e.userToggled) continue;
    if(open<keepOpen){ e.collapsed=false; open++; }
    else e.collapsed=true;
  }
}

function recordAssistantActivity(text, iconName){
  const clean=String(text||"").trim();
  if(!clean || typeof S==="undefined" || !S) return;
  if(!Array.isArray(S._assistantStepLog)) S._assistantStepLog=[];
  const last=S._assistantStepLog[S._assistantStepLog.length-1];
  if(last && last.text===clean){ last.time=_now24(); }
  else {
    S._assistantStepLog.push({icon:iconName||"check",text:clean,time:_now24(),phase:Number(S.phase)||0});
    if(S._assistantStepLog.length>30) S._assistantStepLog.shift();
  }
  if(typeof renderTripRail==="function" && Number(S.phase)<=8){ try{ renderTripRail(); }catch(_){} }
}
function recordTaskActivity(task, data){
  if(typeof S==="undefined" || !S) return;
  const arr=(k)=>Array.isArray(S[k])?S[k]:[];
  const pluralLite=(n,s,p)=>`${n} ${n===1?s:(p||s+"s")}`;
  const moneyLite=(v)=>typeof fmtMoney==="function"?fmtMoney(Number(v)||0):("$"+Math.round(Number(v)||0));
  let msg="", icon="check";
  if(task==="destinations"){
    const list=arr("destinations");
    if(list.length){
      const top=list.slice().sort((a,b)=>Number(b.matchScore||0)-Number(a.matchScore||0))[0];
      msg="Suggested "+pluralLite(list.length,"destination")+(top&&top.name?" — top match: "+top.name:"");
      icon="globe";
    }
  } else if(task==="flights"){
    const list=arr("flights");
    if(list.length){
      const cheapest=list.slice().sort((a,b)=>Number(a.price||0)-Number(b.price||0))[0];
      msg="Compared "+pluralLite(list.length,"flight option")+(cheapest?" — from "+moneyLite(cheapest.price)+(cheapest.airline?" ("+cheapest.airline+")":""):"");
      icon="plane";
    }
  } else if(task==="hotels"){
    const list=arr("hotels");
    if(list.length){
      const best=list.slice().sort((a,b)=>Number(b.matchScore||0)-Number(a.matchScore||0))[0];
      msg="Compared "+pluralLite(list.length,"hotel")+(best&&best.name?" — top match: "+best.name:"");
      icon="bed";
    }
  } else if(task==="carrental"){
    const list=arr("carRentals");
    if(list.length){
      const cheapest=list.slice().sort((a,b)=>Number(a.pricePerDay||0)-Number(b.pricePerDay||0))[0];
      msg="Compared "+pluralLite(list.length,"car option")+(cheapest?" — from "+moneyLite(cheapest.pricePerDay)+"/day":"");
      icon="car";
    }
  } else if(task==="attractions"){
    const list=arr("attractions");
    if(list.length){
      const d=S.selectedDest!=null&&S.destinations?S.destinations[S.selectedDest]:null;
      msg="Found "+pluralLite(list.length,"attraction")+(d&&d.name?" in "+d.name:"");
      icon="ticket";
    }
  } else if(task==="itinerary"){
    const days=(S.itinerary&&Array.isArray(S.itinerary.days))?S.itinerary.days:[];
    if(days.length){ msg="Built a "+pluralLite(days.length,"day")+" itinerary"; icon="calendar"; }
  }
  if(msg) recordAssistantActivity(msg, icon);
}
if(typeof window!=="undefined"){
  window.recordAssistantActivity=recordAssistantActivity;
  window.recordTaskActivity=recordTaskActivity;
}

let _debugLogRailTimer=null;
function _logDebugEvent(iconName,text,evtType,raw){
  if(typeof S==="undefined"||!S) return;
  if(!Array.isArray(S.agentDebugLog)) S.agentDebugLog=[];
  const type=evtType||"";
  const cleanText=String(text==null?"":text);
  const cleanRaw=String(raw==null?"":raw);
  if(typeof _isStreamEvent==="function" && _isStreamEvent(type)){
    const last=S.agentDebugLog[S.agentDebugLog.length-1];
    if(last && last.type===type && last.streaming){
      last.text=(last.text+cleanText).slice(0,4000);
      last.raw=(last.raw+cleanRaw).slice(0,4000);
    } else {
      S.agentDebugLog.push({time:_now24(),type,icon:iconName||"",text:cleanText.slice(0,4000),raw:(cleanRaw||cleanText).slice(0,4000),streaming:true});
    }
  } else {
    if(S.agentDebugLog.length) S.agentDebugLog[S.agentDebugLog.length-1].streaming=false;
    S.agentDebugLog.push({time:_now24(),type,icon:iconName||"",text:cleanText,raw:cleanRaw,streaming:false});
  }
  if(S.agentDebugLog.length>800) S.agentDebugLog.splice(0,S.agentDebugLog.length-800);
  if(S.assistantDebugLog && S._railMode==="log"){
    if(_debugLogRailTimer) clearTimeout(_debugLogRailTimer);
    _debugLogRailTimer=setTimeout(()=>{
      _debugLogRailTimer=null;
      if(typeof window.refreshTripRailLog==="function"){ try{ window.refreshTripRailLog(); }catch(_){} }
    },120);
  }
}
function clearAssistantDebugLog(){
  if(typeof S==="undefined"||!S) return;
  S.agentDebugLog=[];
  if(typeof window.refreshTripRailLog==="function"){ try{ window.refreshTripRailLog(); }catch(_){} }
}
if(typeof window!=="undefined") window.clearAssistantDebugLog=clearAssistantDebugLog;

function updateStatus(iconName,text,evtType,raw){
  S.agentStatus={icon:iconName,text};
  _logDebugEvent(iconName,text,evtType,raw);

  // Skip silently — no visible entry for compression notices
  if(evtType==="context.compressed"){ renderEvents(); return; }

  // If a non-streaming event arrives while a stream flush is pending — flush immediately
  if(!_isStreamEvent(evtType) && _deltaFlushTimer){
    clearTimeout(_deltaFlushTimer); _deltaFlushTimer=null;
    renderEvents();
  }

  // Accumulate streaming fragments (answer deltas, reasoning, subagent thinking)
  if(_isStreamEvent(evtType)){
    const last=S.agentEventLog.length>0?S.agentEventLog[S.agentEventLog.length-1]:null;
    const isDelta=evtType==="chat.delta";
    if(last&&last.type===evtType){
      last.text+=text;
      last.raw=(last.raw||"")+text;
      if(!isDelta && last.text.length>4000) last.text=last.text.slice(0,4000)+"…";
    } else {
      let entryText=text;
      if(!isDelta && entryText.length>4000) entryText=entryText.slice(0,4000)+"…";
      S.agentEventLog.push({icon:iconName,text:entryText,raw:raw||entryText,time:_now24(),type:evtType,streaming:false,collapsed:false,userToggled:false,id:Date.now()+Math.random()});
      if(S.agentEventLog.length>50) S.agentEventLog.shift();
    }
    if(_deltaFlushTimer) clearTimeout(_deltaFlushTimer);
    _deltaFlushTimer=setTimeout(_flushDelta,1000);
    applyEventsOpenState();
    return;
  }

  // Deduplicate consecutive identical status lines (defensive against backend repeats)
  const prev=S.agentEventLog.length>0?S.agentEventLog[S.agentEventLog.length-1]:null;
  if(prev && prev.text===text && prev.type===(evtType||"")){
    applyEventsOpenState();
    return;
  }

  S.agentEventLog.push({
    icon:iconName, text,
    raw: raw||"",
    time:_now24(),
    type:evtType||"",
    streaming:false,
    collapsed:false,
    userToggled:false,
    id:Date.now()+Math.random()
  });
  if(S.agentEventLog.length>50) S.agentEventLog.shift();
  _autoCollapseEvents();
  renderEvents();
}
function toggleEvent(id){
  const evt=S.agentEventLog.find(e=>e.id===id);
  if(evt && _hasDetail(evt)){
    evt.collapsed=!evt.collapsed;
    evt.userToggled=true;
    renderEvents();
  }
}
document.addEventListener('keydown',e=>{
  if(e.target.tagName==='INPUT'||e.target.tagName==='TEXTAREA'||e.target.tagName==='SELECT')return;
  if((e.key==='e'||e.key==='E')&&!e.ctrlKey&&!e.metaKey){
    expandAll();
    e.preventDefault();
  }
});
function expandAll(){
  S.agentEventLog.forEach(e=>{ if(_hasDetail(e)){ e.collapsed=false; e.userToggled=true; } });
  renderEvents();
}
function collapseAll(){
  S.agentEventLog.forEach(e=>{ if(_hasDetail(e)){ e.collapsed=true; e.userToggled=true; } });
  renderEvents();
}
function _eventIconHtml(ic){
  if(ICONS[ic]) return icon(ic);
  const mapped=_EMOJI_TO_ICON[ic];
  if(mapped) return icon(mapped);
  return `<span class="event-emoji">${esc(ic||"•")}</span>`;
}
function renderEvents(){
  const el=document.getElementById("eventsScroll");
  const indicator=document.getElementById("statusIndicator");
  const counter=document.getElementById("eventCount");

  if(indicator) indicator.classList.toggle("active",!!S.loading);
  if(counter){
    counter.textContent=S.agentEventLog.length;
    counter.title=`${S.agentEventLog.length} events`;
  }
  applyEventsOpenState();
  if(!el) return;
  if(S.agentEventLog.length===0){
    el.innerHTML=`<div class="events-empty"><div class="events-empty-icon">${icon("bot")}</div><div>${esc(_eventT("events.emptyLog","Activity will appear here as the assistant works."))}</div></div>`;
    return;
  }
  el.innerHTML=S.agentEventLog.map((e,i)=>{
    const friendly=typeof humanizeEventText==="function"?humanizeEventText(e.text):e.text;
    const cls=getEventClass(e.icon+e.text);
    const isLatest=i===S.agentEventLog.length-1;
    const latestCls=isLatest?"latest":"";
    const hasDetail=_hasDetail(e) && !!S.techLogOpen; // raw technical payloads only in expanded technical mode
    const collapsed=hasDetail && (S.techLogOpen?false:!!e.collapsed);
    const preview=hasDetail?String(e.raw||"").replace(/\s+/g," ").trim().slice(0,150):"";
    const toggleAttrs=hasDetail
      ? `role="button" tabindex="0" aria-expanded="${collapsed?"false":"true"}" onclick="toggleEvent(${e.id})" onkeydown="cardKey(event)" title="${collapsed?"Expand":"Collapse"}"`
      : "";
    return `<div class="event-item ${cls} ${latestCls} ${hasDetail?"expandable":""} ${collapsed?"collapsed":""}" ${toggleAttrs}>
      <div class="event-icon">${_eventIconHtml(e.icon)}</div>
      <div class="event-content">
        <div class="event-text">${esc(friendly)}</div>
        ${hasDetail && collapsed?`<div class="event-preview">${esc(preview)}</div>`:""}
        ${hasDetail && !collapsed?`<pre class="event-detail">${esc(e.raw)}</pre>`:""}
        <div class="event-meta">
          <span class="event-time">${esc(e.time)}</span>
          ${S.techLogOpen&&e.type?`<span class="event-type-tag">${esc(e.type)}</span>`:""}
        </div>
      </div>
      ${hasDetail?`<div class="event-expand-icon" aria-hidden="true">${icon("chevron")}</div>`:""}
    </div>`;
  }).join("");
  el.scrollTop=el.scrollHeight;
}
function clearEvents(){
  S.agentEventLog=[];
  S.agentStatus="";
  renderEvents();
}

function parseSSEEvent(evtData){
  const evt=evtData.event||"";
  const p=evtData.payload||{};
  // ``raw`` is only set when there is extra detail worth revealing (Expand / Collapse).
  switch(evt){
    case "connection.start":  return {icon:"share",text:_eventT("events.connecting","Connecting to the planner…")};
    case "connection.ack":    return {icon:"check",text:_eventT("events.connected","Connected")};
    case "context.compressed": return {icon:"info",text:_eventT("events.contextOptimized","Context optimized ({n} tokens)").replace("{n}",String(p.after_compressed||0))};
    case "res":               return {icon:"check",text:p.accepted?_eventT("events.sessionStarted","Session started"):_eventT("events.ack","Acknowledged")};

    case "chat.processing_status":
      return {icon:"sparkles",text:p.is_processing?_eventT("events.thinking","Thinking about your trip…"):_eventT("events.thought","Finished thinking")};
    case "chat.evolution_status":
      return {icon:"sparkles",text:p.status==="start"?_eventT("events.refining","Refining the plan…"):_eventT("events.refined","Plan refined")};

    case "chat.delta":{
      const content=p.content||"";
      return {icon:"chat",text:content};
    }
    case "chat.final":{
      const finalContent=p.content||p.text||"";
      return {
        icon:"check",
        text:finalContent?_eventT("events.finalReady","Final answer ready"):_eventT("events.responseComplete","Response complete"),
        raw:finalContent?finalContent:""
      };
    }
    case "chat.reasoning":{
      const c=p.content||p.text||"";
      return {icon:"sparkles",text:c};
    }
    case "agent.status":{
      return {icon:p.icon||"sparkles",text:p.text||""};
    }
    case "chat.ask_user_question":{
      const qs=p.questions||[];
      const q=(qs[0]&&qs[0].question)||p.question||"";
      return {icon:"chat",text:_eventT("events.question","Assistant question: {q}").replace("{q}",String(q).slice(0,500)),raw:JSON.stringify(p,null,2).slice(0,2000)};
    }
    case "chat.subtask_update":{
      const who=p.display_name||p.subagent_type||p.subagent_id||"subagent";
      const suffix=p.status?` (${p.status})`:"";
      return {icon:"list",text:_eventT("events.subtask","Subtask: {who}{status}").replace("{who}",String(who)).replace("{status}",suffix),raw:JSON.stringify(p,null,2).slice(0,1200)};
    }
    case "chat.subagent_activity":{
      const kind=p.kind||"activity";
      const summary=String(p.summary||"").trim();
      if(kind==="thinking"){
        return {icon:"sparkles",text:summary,streamKey:`subagent:${p.subagent_id||p.task_id||"agent"}`};
      }
      if(kind==="tool_call") return {icon:"settings",text:_eventT("events.specialTool","Assistant is using a tool…"),raw:summary};
      if(kind==="tool_result") return {icon:"check",text:_eventT("events.specialToolResults","Assistant received tool results"),raw:summary};
      return {icon:"bot",text:_eventT("events.specialActivity","Assistant activity: {summary}").replace("{summary}",summary),raw:summary};
    }

    case "chat.tool_call":{
      const tc=p.tool_call||{};
      const name=tc.name||"tool";
      let args="";
      try{
        const parsed=JSON.parse(tc.arguments||"{}");
        args=JSON.stringify(parsed,null,2);
      }catch(_){
        args=tc.arguments||"";
      }
      const friendly=name==="free_search"?_eventT("events.searching","Searching the web…")
        :name==="fetch_webpage"?_eventT("events.readingPage","Reading a web page…")
        :_eventT("events.working","Assistant is working…");
      return {icon:"search",text:friendly,raw:`${name}\n${args}`.trim()};
    }

    case "chat.tool_result":{
      const toolName=p.tool_name||"unknown";
      const result=p.result||p.content||p.output||"";
      const resultText=typeof result==="object"?JSON.stringify(result,null,2):String(result);
      const friendly=toolName==="free_search"?_eventT("events.searchResults","Web search results received")
        :toolName==="fetch_webpage"?_eventT("events.pageReceived","Page content received")
        :_eventT("events.toolFinished","Step finished");
      return {icon:"check",text:friendly,raw:`${toolName}\n${resultText}`.trim()};
    }

    case "chat.agent_call":{
      const ac=p.agent_call||{};
      const name=ac.name||"agent";
      let args="";
      try{
        const parsed=JSON.parse(ac.arguments||"{}");
        args=JSON.stringify(parsed,null,2);
      }catch(_){
        args=ac.arguments||"";
      }
      return {icon:"bot",text:/sample/i.test(name)?_eventT("events.preparing","Preparing the sample trip…"):_eventT("events.specialistWorking","Assistant is working on your trip…"),raw:`${name}\n${args}`.trim()};
    }

    case "chat.agent_result":{
      const result=p.result||p.content||p.output||"";
      const resultText=typeof result==="object"?JSON.stringify(result,null,2):String(result);
      return {icon:"check",text:_eventT("events.specialDone","Assistant finished this step"),raw:resultText};
    }

    case "chat.tool_update":{
      return {icon:"settings",text:_eventT("events.working","Assistant is working…"),raw:p.status?`${p.tool_name||p.name||"tool"}: ${p.status}`:""};
    }

    case "chat.llm_call_start":
      return {icon:"sparkles",text:_eventT("events.working","Assistant is working…")};
    case "chat.llm_call_end":
      return {icon:"check",text:_eventT("events.specialDone","Assistant finished this step")};
    case "chat.usage_metadata":{
      const u=(p.metadata&&p.metadata.usage_metadata)||{};
      return {icon:"info",text:_eventT("events.working","Assistant is working…"),raw:JSON.stringify(u,null,2)};
    }
    case "context.usage":
      return {icon:"info",text:_eventT("events.contextUpdated","Context updated")};

    default:{
      const rawContent=p.content||p.text||p.message||JSON.stringify(p);
      const content=String(rawContent);
      const capped=content.length>300?content.slice(0,300)+"…":content;
      return {icon:"info",text:`${evt||"event"}: ${capped}`,raw:content};
    }
  }
}
