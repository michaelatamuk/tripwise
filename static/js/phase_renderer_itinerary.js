/* ── phase renderer itinerary ──────────────────────────────────────────────── */

/* Returns a colored circle badge matching the Leaflet map marker */
function _mapMarkerBadge(dayIdx, seq){
  const color=_DAY_COLORS[dayIdx%_DAY_COLORS.length];
  const label=seq<=9?String(seq):'…';
  return `<span class="map-badge" aria-hidden="true" title="Map marker Day ${dayIdx+1} #${seq}" style="background:${color}">${label}</span>`;
}

/* Shared day-by-day list used by the Itinerary step and the Overview / Manage trip workspace */
function renderItineraryDaysList({clickable=false}={}){
  const itinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  return (itinerary?.days||[]).map((day,di)=>{
    let seq=0;
    const color=_DAY_COLORS[di%_DAY_COLORS.length];
    return `<div class="itin-day" data-day="${di+1}">
      <div class="itin-day-head">
        <span class="itin-day-dot" style="background:${color}"></span>
        <span class="itin-day-title">Day ${esc(day.day)}: ${esc(day.title)}</span>
        <button type="button" class="lock-btn itin-day-lock${isDayLocked(di) ? " locked" : ""}" data-day-lock="${di}" aria-pressed="${isDayLocked(di)}" aria-label="${isDayLocked(di) ? "Unlock" : "Lock"} day ${esc(day.day)}" title="${isDayLocked(di) ? "Day protected" : "Lock day"}" onclick="toggleDayLock(${di}, event)">${isDayLocked(di) ? _LOCK_SVG : _UNLOCK_SVG}</button>
      </div>
      <div class="itin-items">${(day.items||[]).map((item,ii)=>{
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
      }).join("")}</div>
    </div>`;
  }).join("");
}

function _itinLegendHtml(){
  const itinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  const anyCoords=(itinerary?.days||[]).some(d=>(d.items||[]).some(i=>i.lat&&i.lng));
  if(!anyCoords) return "";
  return `<div class="itin-legend">
    <span class="itin-legend-label">Map colors:</span>
    ${(itinerary?.days||[]).map((d,di)=>`
      <span class="itin-legend-item"><span class="itin-legend-dot" style="background:${_DAY_COLORS[di%_DAY_COLORS.length]}"></span>Day ${esc(d.day)}</span>`).join('')}
    <span class="itin-legend-note">Numbers match the map pins</span>
  </div>`;
}

function renderItinerary(){
  const itinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  const itinView=window.TripStore?TripStore.getResults().itineraryView:S.itineraryView;
  const isTimeline=itinView==="timeline";
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("calendar")} ${esc(typeof i18nT==="function"?i18nT("phase.itinerary","Itinerary"):"Itinerary")}</div>
    <div class="title-row">
      <h2 class="title" style="margin:0">${esc(itinerary?.title||"Your Itinerary")}</h2>
      <div class="view-toggle" role="group" aria-label="Itinerary view">
        <button type="button" class="trip-btn${!isTimeline?' active':''}" aria-pressed="${!isTimeline}" onclick="setItineraryView('list')">${icon("list")} List</button>
        <button type="button" class="trip-btn${isTimeline?' active':''}" aria-pressed="${isTimeline}" onclick="setItineraryView('timeline')">${icon("timeline")} Timeline</button>
      </div>
    </div>
    <p class="desc" style="margin-bottom:0">${esc(itinerary?.summary||"")}</p>
  </div>
  ${!isTimeline?_itinLegendHtml():''}
  <div class="card itinerary-card">
    ${isTimeline ? renderItineraryTimeline(false) : renderItineraryDaysList({clickable:false})}
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(7)">← Back</button>
    <button type="button" class="btn primary" onclick="setPhase(9)">View Trip Overview & Map →</button>
  </div>
</div>`;}
