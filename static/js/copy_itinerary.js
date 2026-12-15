/* ── Copy itinerary ───────────────────────────────────────────────── */
function copyItinerary(){
  const it=S.itinerary; if(!it) return;
  const dest=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  let t=`${it.title||'My Itinerary'}\n`;
  if(dest) t+=`${dest.name}, ${dest.country}\n`;
  t+=`${fmtDate(S.budget.dateFrom)} – ${fmtDate(S.budget.dateTo)} (${plural(tripNights(S.budget.dateFrom,S.budget.dateTo),"night")} · ${plural(tripDays(S.budget.dateFrom,S.budget.dateTo),"day")})\n\n${it.summary||''}\n\n`;
  (it.days||[]).forEach(day=>{
    t+=`── Day ${day.day}: ${day.title} ──\n`;
    (day.items||[]).forEach(item=>{
      t+=`  ${item.time}  ${item.activity}`;
      if(item.location) t+=` · ${item.location}`;
      if(item.cost>0) t+=` · ${fmtMoney(item.cost)}`;
      t+='\n';
      if(item.notes) t+=`     ${item.notes}\n`;
    });
    t+='\n';
  });
  navigator.clipboard.writeText(t).then(()=>{
    const btn=document.getElementById('copyItinBtn');
    if(btn){
      const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
      btn.innerHTML=`${icon("check")} ${esc(_t("trip.itineraryCopied","Itinerary copied!"))}`;
      btn.classList.add('success');
      setTimeout(()=>{btn.innerHTML=`${icon("copy")} ${esc(_t("trip.copyItinerary","Copy itinerary"))}`;btn.classList.remove('success');},2200);
    }
    showToast('Itinerary copied to clipboard');
  }).catch(()=>showToast('Clipboard access denied.','error'));
}
