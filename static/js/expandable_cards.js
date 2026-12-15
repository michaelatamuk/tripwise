/* ── expandable cards ─────────────────────────────────────────────── */
/* View trip is a reading screen: show flight, hotel, car and attraction details open by default (still collapsible). */
const _expanded=new Set(["flight","hotel","car","activities"]);
function toggleExpand(key){
  if(_expanded.has(key)) _expanded.delete(key); else _expanded.add(key);
  render();
  if(PHASES[S.phase].id==="summary") setTimeout(initTripMap,50);
}
