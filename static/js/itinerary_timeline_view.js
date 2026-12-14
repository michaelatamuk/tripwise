/* ── Itinerary timeline view ─────────────────────────────────────── */
function renderItineraryTimeline(clickable=false){
  return `<div class="timeline">
    ${((window.TripStore?TripStore.getItinerary():S.itinerary)?.days||[]).map((day,di)=>{
      const col=_DAY_COLORS[di%_DAY_COLORS.length];
      let seq=0;
      return `<div class="tl-day" data-day="${di+1}">
        <div class="tl-day-label" style="color:${col}"><span class="itin-day-dot" style="background:${col}"></span>Day ${esc(String(day.day))}: ${esc(day.title)}</div>
        ${(day.items||[]).map((item,ii,arr)=>{
          const hasCoords=!!(item.lat&&item.lng);
          if(hasCoords) seq++;
          const mySeq=hasCoords?seq:null;
          const canLink=clickable&&hasCoords;
          const badgeHtml=hasCoords
            ?`<span class="map-badge" aria-hidden="true" style="background:${col}">${seq<=9?seq:'…'}</span>`
            :`<span class="tl-plain-dot" style="background:${col}"></span>`;
          const vlineHtml=ii<arr.length-1
            ?`<div class="tl-vline-inline"></div>`
            :'';
          const attrs=canLink?`role="button" tabindex="0" onclick="focusMapStop(${di+1},${mySeq})" onkeydown="cardKey(event)" title="Show on map"`:"";
          return `<div class="tl-item-row ${canLink?"map-link":""}" data-day="${di+1}" data-seq="${mySeq||""}" ${attrs}>
            <div class="tl-rail">
              ${badgeHtml}${vlineHtml}
            </div>
            <div class="tl-item-body">
              <div class="tl-item-head">
                <span class="tl-time" style="color:${col}">${esc(item.time)}</span>
                ${item.cost>0?`<span class="itin-cost">${fmtMoney(item.cost)}</span>`:''}
              </div>
              <div class="tl-activity">${esc(item.activity)}</div>
              ${item.location?`<div class="tl-loc">${icon("compass")} ${esc(item.location)}</div>`:''}
              ${item.notes?`<div class="tl-note">${icon("lightning")} ${esc(item.notes)}</div>`:''}
            </div>
          </div>`;
        }).join('')}
      </div>`;
    }).join('')}
  </div>`;}
