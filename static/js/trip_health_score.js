/* ── Trip Health Score (uses the unified computeBudget model) ───────── */
function _computeHealthScore(){
  const b=computeBudget();
  const spent=b.total, bgt=b.budget;

  // Budget fitness (0–30)
  let budgetPts=0;
  if(bgt>0){
    const ratio=spent/bgt;
    if(ratio<=0.7) budgetPts=30;
    else if(ratio<=0.9) budgetPts=25;
    else if(ratio<=1.0) budgetPts=20;
    else if(ratio<=1.1) budgetPts=10;
    else budgetPts=0;
  }

  // Activity variety (0–25): reward picking attractions of different types
  const hsel=window.TripStore?TripStore.getSelections():{attractions:S.selectedAttractions};
  const hres=window.TripStore?TripStore.getResults():{attractions:S.attractions};
  const numActs=hsel.attractions.length;
  const actTypes=new Set(hsel.attractions.map(i=>hres.attractions[i]?.type).filter(Boolean));
  const actPts=Math.min(25, numActs*5 + actTypes.size*3);

  // Duration balance (0–20): 4–12 days is ideal
  let durPts=0;
  const nd=b.days;
  if(nd>=4&&nd<=12) durPts=20;
  else if(nd>=3&&nd<=14) durPts=15;
  else if(nd>=2&&nd<=20) durPts=8;
  else if(nd>0) durPts=4;

  // Weather comfort (0–25)
  let wxPts=12;
  const w=S.weather;
  if(w&&w.days&&w.days.length>0){
    const avg=w.days.reduce((s,d)=>s+(d.maxTemp+d.minTemp)/2,0)/w.days.length;
    const rainDays=w.days.filter(d=>d.precip>30).length;
    const rainRatio=rainDays/w.days.length;
    const tempScore=avg>=18&&avg<=28?25:avg>=12&&avg<=32?18:avg>=5&&avg<=36?10:5;
    const rainScore=rainRatio<0.2?0:rainRatio<0.4?-5:rainRatio<0.6?-10:-15;
    wxPts=Math.max(0,tempScore+rainScore);
  }

  const total=Math.min(100,budgetPts+actPts+durPts+wxPts);
  return {total,budgetPts,actPts,durPts,wxPts,budget:bgt,spent,numActs,actTypes:actTypes.size,days:nd};
}

function _healthScoreColor(total){
  if(total>=80) return "var(--accent2)";
  if(total>=60) return "var(--gold)";
  if(total>=40) return "#F4A261";
  return "var(--danger)";
}
function _ptsColor(pts,max){
  const r=max>0?pts/max:0;
  if(r>=0.8) return "var(--accent2)";
  if(r>=0.5) return "var(--gold)";
  return "var(--accent)";
}

function renderTripHealthScore(){
  const h=_computeHealthScore();
  const {total,budgetPts,actPts,durPts,wxPts,budget:bgt,spent,numActs,actTypes,days:nd}=h;
  const color=_healthScoreColor(total);
  const label=total>=80?"Excellent":total>=60?"Good":total>=40?"Fair":"Needs attention";
  const spentPct=bgt>0?Math.round(spent/bgt*100):0;
  const row=(ico,name,pts,max,hint)=>{
    const col=_ptsColor(pts,max);
    return `<div class="health-row">
      <div class="health-row-top">
        <span class="health-row-name">${icon(ico)} ${name}</span>
        <span class="health-bar-track"><span class="health-bar-fill" style="width:${Math.round(pts/max*100)}%;background:${col}"></span></span>
        <span class="health-row-pts" style="color:${col}">${pts}/${max}</span>
      </div>
      <div class="health-row-hint">${hint}</div>
    </div>`;
  };
  return `<section class="card health-card" aria-labelledby="healthTitle">
    <h3 class="section-title" id="healthTitle">${icon("heart")} ${esc(t("summary.tripHealth","Trip health"))}</h3>
    <div class="health-top">
      <div class="health-ring" style="background:conic-gradient(${color} ${total*3.6}deg,var(--border) 0deg)">
        <div class="health-ring-inner"><span class="health-num" style="color:${color}">${total}</span><span class="health-outof">/100</span></div>
      </div>
      <div>
        <div class="health-label" style="color:${color}">${label}</div>
        <div class="muted health-sub">Based on budget fit, activities, trip length and weather.</div>
      </div>
    </div>
    <div class="health-rows">
      ${row("wallet","Budget",budgetPts,30, bgt>0?`All-in estimate is ${spentPct}% of your budget — under 90% leaves a comfortable buffer`:"No budget entered")}
      ${row("ticket","Activities",actPts,25, numActs>0?`${plural(numActs,"attraction")} across ${plural(actTypes,"type")}`:"No attractions selected")}
      ${row("calendar","Duration",durPts,20, nd>0?`${plural(nd,"day")} · ${plural(Math.max(0,nd-1),"night")} — 4–12 days is the sweet spot`:"No dates set")}
      ${row("sun","Weather",wxPts,25, S.weather?"Average temperature and rain for your travel dates (ideal: 18–28°C, low rain)":"Weather not loaded yet")}
    </div>
  </section>`;
}
