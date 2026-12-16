/* ── expandable cards ─────────────────────────────────────────────── */
/* View trip stays compact: booking cards show their key facts and price first;
   flight, hotel, car and attraction details open on demand (Show details). */
const _expanded=new Set();
function toggleExpand(key){
  if(_expanded.has(key)) _expanded.delete(key); else _expanded.add(key);
  render();
  if(PHASES[S.phase].id==="summary") setTimeout(initTripMap,50);
}
