/* ── phase renderer itinerary ──────────────────────────────────────────────── */

/* Returns a colored circle badge matching the Leaflet map marker */
function _mapMarkerBadge(dayIdx, seq){
  const color=_DAY_COLORS[dayIdx%_DAY_COLORS.length];
  const label=seq<=9?String(seq):'…';
  return `<span class="map-badge" aria-hidden="true" title="Map marker Day ${dayIdx+1} #${seq}" style="background:${color}">${label}</span>`;
}

/* Shared day-by-day list used by the Itinerary step and the Overview / Manage trip workspace */
function renderItineraryDaysList({clickable=false,collapsible=false}={}){
  const itinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  const days=(itinerary&&itinerary.days)||[];
  const now=new Date();
  const todayISO=`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,"0")}-${String(now.getDate()).padStart(2,"0")}`;
  let openIdx=days.findIndex(d=>String(d.date||"")===todayISO);
  if(openIdx<0) openIdx=0;
  return days.map((day,di)=>{
    let seq=0;
    const color=_DAY_COLORS[di%_DAY_COLORS.length];
    const items=(day.items||[]);
    const totalCost=items.reduce((s,it)=>s+(Number(it.cost)||0),0);
    const itemsHtml=items.map((item,ii)=>{
      const hasCoords=!!(item.lat&&item.lng);
      if(hasCoords) seq++;
      const mySeq=hasCoords?seq:null;
      const canLink=clickable&&hasCoords;
      const attrs=canLink?`onclick="focusMapStop(${di+1},${mySeq})" title="Show on map"`:"";
      return `<div class="itinerary-item ${canLink?"map-link":""}${item.locked?" locked-item":""}" data-day="${di+1}" data-seq="${mySeq||""}" ${attrs}>
        <div class="itin-time">${esc(item.time)}</div>
        <div class="itin-main">
          <div class="itin-head">
            ${hasCoords?(canLink?`<button type="button" class="map-badge-btn" aria-label="Show ${esc(item.activity)} on map" title="Show on map" onclick="event.stopPropagation();focusMapStop(${di+1},${mySeq})">${_mapMarkerBadge(di,seq)}</button>`:_mapMarkerBadge(di,seq)):`<span class="itin-bullet" style="background:${color}66"></span>`}
            <span class="itin-activity">${esc(item.activity)}</span>
            ${item.cost>0?`<span class="itin-cost">${fmtMoney(item.cost)}</span>`:""}
            <span class="itin-actions">
              <button type="button" class="lock-btn itin-lock-btn${item.locked?" locked":""}" data-item-lock="${esc(item.id || (di+"-"+ii))}" aria-pressed="${!!item.locked}" aria-label="${item.locked?"Unlock":"Lock"} ${esc(item.activity)}" title="${item.locked?"Item locked":"Lock item"}" onclick="toggleItemLock(${di},${ii},event)">${item.locked?_LOCK_SVG:_UNLOCK_SVG}</button>
              <button type="button" class="lock-btn itin-edit-btn" aria-label="Edit ${esc(item.activity)}" title="Edit activity" onclick="openEditItem(${di},${ii},event)">${_EDIT_SVG}</button>
            </span>
          </div>
          <div class="itin-loc">${icon("compass")} ${esc(item.location)}</div>
          ${item.notes?`<div class="itin-notes">${esc(item.notes)}</div>`:""}
        </div>
      </div>`;
    }).join("");
    if(collapsible){
      const meta=`${plural(items.length,"stop")}${totalCost>0?` \u00b7 ${fmtMoney(totalCost)}`:""}`;
      return `<details class="itin-day itin-day-details" data-day="${di+1}"${di===openIdx?" open":""}>
        <summary class="itin-day-head itin-day-summary">
          <span class="itin-day-dot" style="background:${color}"></span>
          <span class="itin-day-title">Day ${esc(day.day)}: ${esc(day.title)}</span>
          <span class="itin-day-meta">${esc(meta)}</span>
          <span class="itin-day-chevron" aria-hidden="true">${icon("chevron")}</span>
        </summary>
        <div class="itin-items">${itemsHtml}</div>
      </details>`;
    }
    return `<div class="itin-day" data-day="${di+1}">
      <div class="itin-day-head">
        <span class="itin-day-dot" style="background:${color}"></span>
        <span class="itin-day-title">Day ${esc(day.day)}: ${esc(day.title)}</span>
        <button type="button" class="lock-btn itin-day-lock${isDayLocked(di) ? " locked" : ""}" data-day-lock="${di}" aria-pressed="${isDayLocked(di)}" aria-label="${isDayLocked(di) ? "Unlock" : "Lock"} day ${esc(day.day)}" title="${isDayLocked(di) ? "Day protected" : "Lock day"}" onclick="toggleDayLock(${di}, event)">${isDayLocked(di) ? _LOCK_SVG : _UNLOCK_SVG}</button>
      </div>
      <div class="itin-items">${itemsHtml}</div>
    </div>`;
  }).join("");
}

function renderItinerary(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  const itinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  const itinView=window.TripStore?TripStore.getResults().itineraryView:S.itineraryView;
  const isTimeline=itinView==="timeline";
  return `<div class="column">
  <div class="step-head">
    <h2 class="title" style="margin:0">${esc(_t("step.itinerary.title","Does this feel like your trip?"))}</h2>
  </div>
  <div class="card itinerary-card">
    <div class="itinerary-card-head">
      <div class="view-toggle itinerary-view-toggle" role="group" aria-label="${esc(_u("Itinerary view"))}">
        <button type="button" class="trip-btn${!isTimeline?' active':''}" aria-pressed="${!isTimeline}" onclick="setItineraryView('list')">${icon("list")} ${esc(_u("List"))}</button>
        <button type="button" class="trip-btn${isTimeline?' active':''}" aria-pressed="${isTimeline}" onclick="setItineraryView('timeline')">${icon("timeline")} ${esc(_u("Timeline"))}</button>
      </div>
    </div>
    ${isTimeline ? renderItineraryTimeline(false) : renderItineraryDaysList({clickable:false})}
  </div>
</div>`;}
