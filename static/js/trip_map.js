/* ── trip map (Leaflet) — dark tiles, day filters, linked itinerary ── */
let _mapInstance=null;
let _mapMarkers=[];
let _mapClusterLayer=null;
let _mapFocusKey="";
let _mapRenderBusy=false;
let _mapCurrentToken=0;
let _mapSchematicMode=false;
let _mapSchematicReason="";

function _mapSchematicSvg(points){
  const filter=String(S.mapDayFilter||'all');
  const all=points.filter(p=>filter==='all'||Number(filter)===Number(p.day));
  const shown=all.length?all:points;
  const w=640,h=280,pad=36;
  const lats=shown.map(p=>p._lat),lngs=shown.map(p=>p._lng);
  const minLat=Math.min(...lats),maxLat=Math.max(...lats),minLng=Math.min(...lngs),maxLng=Math.max(...lngs);
  const spanLat=Math.max(maxLat-minLat,0.01),spanLng=Math.max(maxLng-minLng,0.01);
  const colors=(typeof _DAY_COLORS!=='undefined'&&_DAY_COLORS.length)?_DAY_COLORS:['#E76F51','#2A9D8F','#E9C46A','#9B8AFB','#F4A261'];
  const project=p=>({
    x:pad+((spanLng===0.01?(maxLng+minLng)/2:p._lng)-minLng)/spanLng*(w-2*pad),
    y:h-pad-((spanLat===0.01?(maxLat+minLat)/2:p._lat)-minLat)/spanLat*(h-2*pad)
  });
  const byDay={};
  shown.forEach(p=>{ (byDay[p.day]=byDay[p.day]||[]).push(p); });
  const parts=[];
  Object.keys(byDay).sort((a,b)=>Number(a)-Number(b)).forEach(day=>{
    const list=byDay[day].slice().sort((a,b)=>a.seq-b.seq);
    const c=colors[(Number(day)-1)%colors.length];
    if(list.length>1){
      const pts=list.map(p=>{const q=project(p);return `${q.x.toFixed(1)},${q.y.toFixed(1)}`;}).join(' ');
      parts.push(`<polyline points="${pts}" fill="none" stroke="${c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>`);
    }
    list.forEach(p=>{
      const q=project(p);
      const title=`Day ${p.day} · Stop ${p.seq} · ${p.time||''} ${p.label||''}`.trim();
      parts.push(`<g><title>${esc(title)}</title><circle cx="${q.x.toFixed(1)}" cy="${q.y.toFixed(1)}" r="11" fill="${c}" stroke="#10141d" stroke-width="2"/><text x="${q.x.toFixed(1)}" y="${(q.y+4).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="700" fill="#10141d">${p.seq<=9?p.seq:'·'}</text></g>`);
    });
  });
  return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Offline schematic route map from saved coordinates" data-testid="map-schematic-svg" style="width:100%;height:auto;display:block;background:#0f1420;border-radius:12px">${parts.join("")}</svg>`;
}

function _showMapSchematic(message){
  const mapEl=document.getElementById("tripMap");
  if(!mapEl) return;
  if(_mapInstance){ _mapInstance.remove(); _mapInstance=null; }
  _mapMarkers=[];
  _mapSchematicMode=true;
  if(message) _mapSchematicReason=message;
  const points=_collectMapPoints();
  const filter=String(S.mapDayFilter||'all');
  const visible=points.filter(p=>filter==='all'||Number(filter)===Number(p.day));
  const first=visible[0]||points[0]||{};
  mapEl.innerHTML=`<div class="map-offline" data-testid="map-offline-fallback">
    <div class="map-offline-note">${icon("warning")} <span>${esc(_mapSchematicReason||"Live map tiles are unavailable.")} Showing a schematic route from your saved coordinates — not live map tiles.</span></div>
    ${_mapSchematicSvg(points)}
    <div class="map-offline-actions">
      <button type="button" class="btn small" onclick="initTripMap()">Try live map again</button>
      <a class="map-offline-link" href="https://www.openstreetmap.org/?mlat=${esc(first.lat||0)}&mlon=${esc(first.lng||0)}#map=13/${esc(first.lat||0)}/${esc(first.lng||0)}" target="_blank" rel="noopener noreferrer">Open in OpenStreetMap when online</a>
    </div>
  </div>`;
  const msg=document.getElementById("mapTileMsg"); if(msg) msg.hidden=true;
  const cap=document.getElementById("mapCaption");
  if(cap) cap.textContent=filter==='all'?`Schematic route — all days — ${plural(visible.length,"mapped stop")}`:`Schematic route — Day ${filter} stops`;
  document.querySelectorAll('.map-day-chip').forEach(c=>{
    const d=c.dataset.day;
    const on=d==='all'?filter==='all':Number(d)===Number(filter);
    c.classList.toggle('active',on);
    c.setAttribute('aria-pressed',on?'true':'false');
  });
  _applyDayDimToRows();
}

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

function _mapUi(s){return typeof uiText==="function"?uiText(s):s;}
function _mapCaption(filter,count){
  const u=_mapUi;
  if(filter==='all'){
    return `${u("Showing all days")} — ${count} ${u(count===1?"mapped stop":"mapped stops")}`;
  }
  return `${u("Showing")} ${u("Day")} ${filter}`;
}
function renderMapCard(){
  const pts=_collectMapPoints();
  const mapItinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  if(!mapItinerary||!pts.length){
    return `<section class="card map-card" id="sm-map" aria-labelledby="mapTitle">
      <div class="card-head"><h3 class="section-title" id="mapTitle">${icon("map")} ${esc(t("summary.tripMap","Trip map"))}</h3></div>
      <div class="map-empty">${icon("map")} ${esc(_mapUi("Map preview isn't available for this itinerary — your day-by-day plan is below."))}</div>
    </section>`;
  }
  const days=[...new Set(pts.map(p=>p.day))];
  const filter=String(S.mapDayFilter||'all');
  const chip=(d,label,dot)=>`<button type="button" class="map-day-chip${filter===String(d)?' active':''}" data-day="${d}" aria-pressed="${filter===String(d)?"true":"false"}" onclick="setMapDayFilter('${d}')">${dot?`<span class="map-chip-dot" style="background:${dot}"></span>`:""}${esc(label)}</button>`;
  const chips=days.length>1
    ? chip('all',_mapUi('All'))+days.map(d=>chip(d,`${_mapUi('Day')} ${d}`,_DAY_COLORS[(d-1)%_DAY_COLORS.length])).join("")
    : "";
  return `<section class="card map-card" id="sm-map" aria-labelledby="mapTitle">
    <div class="card-head map-head">
      <h3 class="section-title" id="mapTitle">${icon("map")} ${esc(t("summary.tripMap","Trip map"))}</h3>
      ${chips?`<div class="map-chips" role="group" aria-label="${esc(_mapUi("Filter map by day"))}">${chips}</div>`:""}
    </div>
    <div class="map-wrap">
      <div id="tripMap"></div>
      <div id="mapTileMsg" class="map-tile-msg" role="status" hidden>${icon("warning")} ${esc(_mapUi("Map tiles couldn't load — check your connection. Your itinerary is still available below."))}</div>
    </div>
    <div class="map-foot">
      <span id="mapCaption" class="muted">${esc(_mapCaption(filter,pts.length))}</span>
      <span class="map-hint">${esc(_mapUi("Tap a row to fly to its pin · tap a pin to jump to the row"))}</span>
    </div>
  </section>`;
}

async function initTripMap(){
  const mapEl=document.getElementById("tripMap");
  if(!mapEl) return;
  if(_mapInstance){ _mapInstance.remove(); _mapInstance=null; }
  _mapMarkers=[]; _mapClusterLayer=null; _mapFocusKey=""; _mapRenderBusy=false;
  _mapSchematicMode=false;
  const token=++_mapCurrentToken;
  const points=_collectMapPoints();
  if(points.length===0){
    mapEl.innerHTML=`<div class="map-empty">${icon("map")} No mapped stops in this itinerary.</div>`;
    return;
  }
  if(navigator.onLine===false){
    _showMapSchematic("You're offline.");
    return;
  }
  if(typeof L==="undefined"){
    _showMapSchematic("The live map library isn't available right now.");
    return;
  }
  const map=L.map(mapEl,{zoomControl:true,scrollWheelZoom:false});
  _mapInstance=map;
  _mapClusterLayer=L.layerGroup().addTo(map);
  map.on("zoomend",()=>{ if(!_mapRenderBusy) _renderMapMarkers(); });
  let tileErrors=0;
  const tiles=L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    maxZoom:19
  }).addTo(map);
  tiles.on("tileerror",()=>{
    tileErrors++;
    if(tileErrors>=5 && token===_mapCurrentToken){
      _showMapSchematic("Map tiles couldn't load — check your connection.");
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
      .bindPopup(`<div class="map-popup"><span class="popup-day" style="color:${color}">Day ${p.day} · Stop ${p.seq}</span>${timeStr}<br><strong>${esc(p.label)}</strong><br><span class="popup-loc">${icon("compass")} ${esc(p.location||'')}</span>${costStr}${noteStr}<br><button type="button" class="popup-link" onclick="scrollToItineraryStop(${p.day},${p.seq})">Show in itinerary →</button></div>`);
    const markerEl=marker.getElement();
    if(markerEl){
      const label=_mapUi("Day")+" "+p.day+" · "+_mapUi("Stop")+" "+p.seq+(p.label?" · "+p.label:"");
      markerEl.setAttribute("aria-label",label);
      markerEl.setAttribute("title",label);
    }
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
      const hotelMarker=L.marker([Number(hit.lat),Number(hit.lon)],{icon:_hotelMarkerIcon()})
        .addTo(map)
        .bindPopup(`<div class="map-popup"><span class="popup-day">Stay</span><br><strong>${icon("bed")} ${esc(ht.name)}</strong><br><span class="popup-loc">${esc(ht.neighborhood||"")}</span></div>`);
      const hotelEl=hotelMarker.getElement();
      if(hotelEl){
        const label=_mapUi("Stay")+": "+ht.name;
        hotelEl.setAttribute("aria-label",label);
        hotelEl.setAttribute("title",label);
      }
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
  if(_mapSchematicMode){
    _showMapSchematic(_mapSchematicReason);
    return;
  }
  if(!_mapInstance) return;
  const filter=String(S.mapDayFilter||'all');
  const visible=_mapMarkers.filter(m=>filter==='all'||Number(filter)===Number(m.day));
  document.querySelectorAll('.map-day-chip').forEach(c=>{
    const d=c.dataset.day;
    const on=d==='all'?filter==='all':Number(d)===Number(filter);
    c.classList.toggle('active',on);
    c.setAttribute('aria-pressed',on?'true':'false');
  });
  const cap=document.getElementById('mapCaption');
  if(cap) cap.textContent=_mapCaption(filter,visible.length);
  if(!visible.length) return;
  if(visible.length===1){
    _mapInstance.setView([visible[0].lat,visible[0].lng],14);
  }else{
    const bounds=L.latLngBounds(visible.map(m=>[m.lat,m.lng]));
    _mapInstance.fitBounds(bounds,{padding:[36,36],maxZoom:15});
  }
  _renderMapMarkers();
}

function _renderMapMarkers(){
  if(!_mapInstance||typeof L==="undefined") return;
  const map=_mapInstance;
  _mapRenderBusy=true;
  try{
    if(_mapClusterLayer) _mapClusterLayer.clearLayers();
    _mapMarkers.forEach(m=>{ if(map.hasLayer(m.marker)) map.removeLayer(m.marker); });
    const filter=String(S.mapDayFilter||'all');
    const visible=_mapMarkers.filter(m=>filter==='all'||Number(filter)===Number(m.day));
    if(!visible.length) return;
    const radius=filter==='all'?48:28;
    const clusters=[];
    const focusKey=String(_mapFocusKey||"");
    visible.forEach(m=>{
      const key=`${m.day}:${m.seq}`;
      if(key===focusKey) return;
      const pt=map.latLngToContainerPoint([m.lat,m.lng]);
      let best=null, bestD=1e9;
      for(const c of clusters){
        const d=Math.hypot(c.x-pt.x, c.y-pt.y);
        if(d<radius && d<bestD){ best=c; bestD=d; }
      }
      if(best){ best.items.push(m); best.x=(best.x*best.items.length+pt.x)/(best.items.length+1); best.y=(best.y*best.items.length+pt.y)/(best.items.length+1); }
      else clusters.push({x:pt.x,y:pt.y,items:[m]});
    });
    const addIndividual=(m)=>{
      m.marker.addTo(map);
      const el=m.marker.getElement();
      if(el){
        const label=_mapUi("Day")+" "+m.day+" · "+_mapUi("Stop")+" "+m.seq;
        el.setAttribute("aria-label",label); el.setAttribute("title",label);
      }
    };
    clusters.forEach(c=>{
      if(c.items.length===1){ addIndividual(c.items[0]); return; }
      const lat=c.items.reduce((s,i)=>s+i.lat,0)/c.items.length;
      const lng=c.items.reduce((s,i)=>s+i.lng,0)/c.items.length;
      const days=[...new Set(c.items.map(i=>i.day))];
      const ring=days.length===1?_DAY_COLORS[(days[0]-1)%_DAY_COLORS.length]:"#E9C46A";
      const icon=L.divIcon({className:"",html:`<div class="map-cluster" style="border-color:${ring}"><span>${c.items.length}</span></div>`,iconSize:[38,38],iconAnchor:[19,19]});
      const marker=L.marker([lat,lng],{icon}).addTo(_mapClusterLayer);
      const el=marker.getElement();
      if(el){
        const label=`${c.items.length} ${_mapUi("stops")} — ${_mapUi("tap to zoom in")}`;
        el.setAttribute("aria-label",label); el.setAttribute("title",label);
      }
      marker.on("click",()=>{
        const b=L.latLngBounds(c.items.map(i=>[i.lat,i.lng]));
        const nextZoom=Math.min(17, map.getZoom()+2);
        if(b.getNorthEast().equals(b.getSouthWest())) map.flyTo([lat,lng],nextZoom);
        else map.fitBounds(b,{padding:[42,42],maxZoom:nextZoom});
      });
    });
    if(focusKey){
      const fm=visible.find(m=>`${m.day}:${m.seq}`===focusKey);
      if(fm) addIndividual(fm);
    }
  } finally {
    _mapRenderBusy=false;
  }
}

function setMapDayFilter(day){
  const d=String(day);
  _mapFocusKey="";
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
  _mapFocusKey=dayNum+":"+seqNum;
  const mapEl=document.getElementById('tripMap');
  if(mapEl) mapEl.scrollIntoView({behavior:'smooth',block:'center'});
  if(entry&&_mapInstance){
    setTimeout(()=>{
      if(!_mapInstance) return;
      _mapInstance.invalidateSize();
      const zoom=Math.max(_mapInstance.getZoom(),15);
      _mapInstance.flyTo([entry.lat,entry.lng],zoom,{duration:.5});
      setTimeout(()=>{
        if(!_mapInstance) return;
        if(!_mapInstance.hasLayer(entry.marker)) _renderMapMarkers();
        try{ entry.marker.openPopup(); }catch(_){}
      },650);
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

window.addEventListener('offline',()=>{
  if(document.getElementById('tripMap')) initTripMap();
});
window.addEventListener('online',()=>{
  if(_mapSchematicMode && document.getElementById('tripMap')) initTripMap();
});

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
