/* ── trip map (Leaflet) — dark tiles, day filters, linked itinerary ── */
let _mapInstance=null;
let _mapMarkers=[];
let _mapCurrentToken=0;

function _makeMarkerIcon(color,label){
  return L.divIcon({
    className:"",
    html:`<div class="map-pin" style="background:${color}">${label}</div>`,
    iconSize:[28,28],iconAnchor:[14,14],popupAnchor:[0,-16]
  });
}
function _hotelMarkerIcon(){
  return L.divIcon({
    className:"",
    html:`<div class="map-pin map-pin-hotel">${icon("bed")}</div>`,
    iconSize:[30,30],iconAnchor:[15,15],popupAnchor:[0,-17]
  });
}

function _isOriginItem(item){
  const origin=(window.TripStore?TripStore.getInput().origin:S.profile.origin)||'';
  const originCity=origin.split(',')[0].trim().toLowerCase();
  const itemLoc=(item.location||'').toLowerCase();
  return !!(originCity&&itemLoc.includes(originCity));
}
function _collectMapPoints(){
  const points=[];
  const mapItinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  if(mapItinerary&&mapItinerary.days){
    mapItinerary.days.forEach((day,di)=>{
      let seq=0;
      (day.items||[]).forEach(item=>{
        if(!(item.lat&&item.lng)) return;
        if(_isOriginItem(item)) return;
        seq++;
        points.push({
          lat:Number(item.lat), lng:Number(item.lng),
          label:item.activity, location:item.location||'', time:item.time||'',
          cost:item.cost||0, notes:item.notes||'', day:di+1, seq, type:"activity"
        });
      });
    });
  }
  // Deterministic tiny offsets so stacked pins at the exact same spot stay visible
  const groups=[];
  points.forEach(p=>{
    let g=groups.find(g=>g.some(q=>Math.abs(q.lat-p.lat)<0.0007&&Math.abs(q.lng-p.lng)<0.0007));
    if(!g){ g=[]; groups.push(g); }
    g.push(p);
  });
  groups.forEach(g=>{
    if(g.length<2){ g.forEach(p=>{p._lat=p.lat;p._lng=p.lng;}); return; }
    const r=0.0011;
    g.forEach((p,i)=>{
      const a=(-Math.PI/2)+(i*2*Math.PI/g.length);
      p._lat=p.lat+Math.sin(a)*r;
      p._lng=p.lng+Math.cos(a)*r*(1/Math.max(0.35,Math.cos(p.lat*Math.PI/180)));
    });
  });
  return points;
}

function renderMapCard(){
  const pts=_collectMapPoints();
  const mapItinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  if(!mapItinerary||!pts.length){
    return `<section class="card map-card" id="sm-map" aria-labelledby="mapTitle">
      <div class="card-head"><h3 class="section-title" id="mapTitle">${icon("map")} Trip map</h3></div>
      <div class="map-empty">${icon("map")} Map preview isn't available for this itinerary — your day-by-day plan is below.</div>
    </section>`;
  }
  const days=[...new Set(pts.map(p=>p.day))];
  const filter=String(S.mapDayFilter||'all');
  const chip=(d,label,dot)=>`<button type="button" class="map-day-chip${filter===String(d)?' active':''}" data-day="${d}" aria-pressed="${filter===String(d)?"true":"false"}" onclick="setMapDayFilter('${d}')">${dot?`<span class="map-chip-dot" style="background:${dot}"></span>`:""}${label}</button>`;
  const chips=days.length>1
    ? chip('all','All')+days.map(d=>chip(d,`Day ${d}`,_DAY_COLORS[(d-1)%_DAY_COLORS.length])).join("")
    : "";
  return `<section class="card map-card" id="sm-map" aria-labelledby="mapTitle">
    <div class="card-head map-head">
      <h3 class="section-title" id="mapTitle">${icon("map")} Trip map</h3>
      ${chips?`<div class="map-chips" role="group" aria-label="Filter map by day">${chips}</div>`:""}
    </div>
    <div class="map-wrap">
      <div id="tripMap"></div>
      <div id="mapTileMsg" class="map-tile-msg" role="status" hidden>${icon("warning")} Map tiles couldn't load — check your connection. Your itinerary is still available below.</div>
    </div>
    <div class="map-foot">
      <span id="mapCaption" class="muted">${filter==='all'?`Showing all days — ${plural(pts.length,"mapped stop")}`:`Showing Day ${filter} stops`}</span>
      <span class="map-hint">Tap a row to fly to its pin · tap a pin to jump to the row</span>
    </div>
  </section>`;
}

async function initTripMap(){
  const mapEl=document.getElementById("tripMap");
  if(!mapEl) return;
  if(_mapInstance){ _mapInstance.remove(); _mapInstance=null; }
  _mapMarkers=[];
  const token=++_mapCurrentToken;
  const points=_collectMapPoints();
  if(points.length===0){
    mapEl.innerHTML=`<div class="map-empty">${icon("map")} No mapped stops in this itinerary.</div>`;
    return;
  }
  if(typeof L==="undefined"){
    mapEl.innerHTML=`<div class="map-empty">${icon("map")} Map is unavailable offline — your day-by-day plan is still here.</div>`;
    return;
  }
  const map=L.map(mapEl,{zoomControl:true,scrollWheelZoom:false});
  _mapInstance=map;
  let tileErrors=0;
  const tiles=L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    maxZoom:19
  }).addTo(map);
  tiles.on("tileerror",()=>{
    tileErrors++;
    if(tileErrors>=5 && token===_mapCurrentToken){
      const msg=document.getElementById("mapTileMsg");
      if(msg) msg.hidden=false;
    }
  });

  // Activity markers — numbered per day with rich popups
  points.forEach(p=>{
    const color=_DAY_COLORS[(p.day-1)%_DAY_COLORS.length];
    const seqLabel=p.seq<=9?String(p.seq):'…';
    const costStr=p.cost>0?`<br><span class="popup-cost">${fmtMoney(p.cost)}</span>`:'';
    const timeStr=p.time?`<br><span class="popup-time">${icon("clock")} ${esc(p.time)}</span>`:'';
    const noteStr=p.notes?`<br><em class="popup-note">${esc(p.notes)}</em>`:'';
    const marker=L.marker([p._lat,p._lng],{icon:_makeMarkerIcon(color,seqLabel)})
      .addTo(map)
      .bindPopup(`<div class="map-popup"><span class="popup-day" style="color:${color}">Day ${p.day} · Stop ${p.seq}</span>${timeStr}<br><strong>${esc(p.label)}</strong><br><span class="popup-loc">${icon("compass")} ${esc(p.location||'')}</span>${costStr}${noteStr}<br><button type="button" class="popup-link" onclick="scrollToItineraryStop(${p.day},${p.seq})">Show in itinerary →</button></div>`);
    marker.on("click",()=>scrollToItineraryStop(p.day,p.seq));
    _mapMarkers.push({marker,day:p.day,seq:p.seq,lat:p._lat,lng:p._lng});
  });

  // Hotel marker via Nominatim (async, adds after map loads)
  const msel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,hotel:S.selectedHotel};
  const mres=window.TripStore?TripStore.getResults():{destinations:S.destinations,hotels:S.hotels};
  const ht=msel.hotel!=null?mres.hotels[msel.hotel]:null;
  const dest=mres.destinations[msel.destination];
  if(ht&&dest){
    (async()=>{
      const queries=[`${ht.name}, ${dest.name}`, `${ht.neighborhood||""}, ${dest.name}, ${dest.country}`].filter(q=>q.trim());
      let hit=null;
      for(const q of queries){
        try{
          const res=await fetch(`/api/geocode?q=${encodeURIComponent(q)}`);
          const data=await res.json();
          hit=data&&data.results&&data.results[0];
        }catch(_){ hit=null; }
        if(hit||token!==_mapCurrentToken||_mapInstance!==map) break;
      }
      if(!hit||token!==_mapCurrentToken||_mapInstance!==map) return;
      L.marker([Number(hit.lat),Number(hit.lon)],{icon:_hotelMarkerIcon()})
        .addTo(map)
        .bindPopup(`<div class="map-popup"><span class="popup-day">Stay</span><br><strong>${icon("bed")} ${esc(ht.name)}</strong><br><span class="popup-loc">${esc(ht.neighborhood||"")}</span></div>`);
    })();
  }

  applyMapDayFilter();
  _applyDayDimToRows();
}

function _applyDayDimToRows(){
  const filter=String(S.mapDayFilter||'all');
  document.querySelectorAll('.itin-day,.tl-day').forEach(el=>{
    const on=filter==='all'||Number(el.dataset.day)===Number(filter);
    el.classList.toggle('day-dim',!on);
  });
}

function applyMapDayFilter(){
  if(!_mapInstance) return;
  const filter=String(S.mapDayFilter||'all');
  let visible=[];
  _mapMarkers.forEach(m=>{
    const show=filter==='all'||Number(filter)===Number(m.day);
    if(show){
      if(!_mapInstance.hasLayer(m.marker)) m.marker.addTo(_mapInstance);
      visible.push(m);
    } else if(_mapInstance.hasLayer(m.marker)){
      _mapInstance.removeLayer(m.marker);
    }
  });
  document.querySelectorAll('.map-day-chip').forEach(c=>{
    const d=c.dataset.day;
    const on=d==='all'?filter==='all':Number(d)===Number(filter);
    c.classList.toggle('active',on);
    c.setAttribute('aria-pressed',on?'true':'false');
  });
  const cap=document.getElementById('mapCaption');
  if(cap) cap.textContent=filter==='all'?`Showing all days — ${plural(visible.length,"mapped stop")}`:`Showing Day ${filter} stops`;
  if(!visible.length) return;
  if(visible.length===1){
    _mapInstance.setView([visible[0].lat,visible[0].lng],14);
  }else{
    const bounds=L.latLngBounds(visible.map(m=>[m.lat,m.lng]));
    _mapInstance.fitBounds(bounds,{padding:[36,36],maxZoom:15});
  }
}

function setMapDayFilter(day){
  const d=String(day);
  if(d==='all') S.mapDayFilter='all';
  else S.mapDayFilter=(String(S.mapDayFilter)===d)?'all':d;
  applyMapDayFilter();
  _applyDayDimToRows();
}

function _highlightItinRow(day,seq){
  document.querySelectorAll('.itinerary-item.map-focus,.tl-item-row.map-focus').forEach(r=>r.classList.remove('map-focus'));
  const rows=document.querySelectorAll(`.itinerary-item[data-day="${day}"][data-seq="${seq}"], .tl-item-row[data-day="${day}"][data-seq="${seq}"]`);
  rows.forEach(r=>{
    r.classList.add('map-focus');
    setTimeout(()=>r.classList.remove('map-focus'),2200);
  });
}
function focusMapStop(day,seq){
  const dayNum=Number(day), seqNum=Number(seq);
  if(S.mapDayFilter!=='all'&&Number(S.mapDayFilter)!==dayNum){
    S.mapDayFilter='all';
    applyMapDayFilter();
  }
  const entry=_mapMarkers.find(m=>m.day===dayNum&&m.seq===seqNum);
  const mapEl=document.getElementById('tripMap');
  if(mapEl) mapEl.scrollIntoView({behavior:'smooth',block:'center'});
  if(entry&&_mapInstance){
    setTimeout(()=>{
      if(!_mapInstance) return;
      _mapInstance.invalidateSize();
      _mapInstance.flyTo([entry.lat,entry.lng],Math.max(_mapInstance.getZoom(),14),{duration:.5});
      entry.marker.openPopup();
    },280);
  }
  _highlightItinRow(dayNum,seqNum);
}
function scrollToItineraryStop(day,seq){
  const rows=document.querySelectorAll(`.itinerary-item[data-day="${day}"][data-seq="${seq}"], .tl-item-row[data-day="${day}"][data-seq="${seq}"]`);
  if(rows.length){
    rows[0].scrollIntoView({behavior:'smooth',block:'center'});
    _highlightItinRow(Number(day),Number(seq));
  }
}

// Force Leaflet to re-render when print dialog opens
window.addEventListener("beforeprint",()=>{
  if(_mapInstance){
    setTimeout(()=>{
      _mapInstance.invalidateSize();
      const pts=_collectMapPoints();
      if(pts.length)_mapInstance.fitBounds(L.latLngBounds(pts.map(p=>[p.lat,p.lng])),{padding:[30,30]});
    },200);
  }
});
