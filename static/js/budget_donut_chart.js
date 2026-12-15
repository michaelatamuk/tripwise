/* ── 2. Budget breakdown card (donut + unified budget model) ───────── */
function renderDonutChart(){
  const b=computeBudget();
  const segs=[
    {label:"Flights", val:b.flights, color:"var(--accent)"},
    {label:"Hotels", val:b.hotels, color:"var(--accent2)"},
    {label:"Car rental", val:b.car, color:"var(--gold)"},
    {label:"Attractions", val:b.attractions, color:"#6C8EF5"},
    {label:"On-site estimate", val:b.onSite, color:"#A78BFA"},
    {label:"City tax", val:b.cityTax||0, color:"#F4A261"},
  ].filter(s=>s.val>0);
  const gt=b.total, bgt=b.budget;
  const ok=gt<=bgt;
  const clr=ok?"var(--ok)":"var(--danger)";
  const pct=bgt>0?Math.round((gt/bgt)*100):0;

  let donutHtml="";
  if(!segs.length){
    donutHtml=`<div class="budget-empty">${icon("wallet")} <span>Your cost breakdown will appear here once you pick flights, hotels, a car or attractions.</span></div>`;
  }else{
    const R=54,sz=144,cx=72,cy=72,sw=20,circ=2*Math.PI*R;
    const scale=Math.max(bgt||1,gt||1);
    let arcs="",off=0;
    segs.forEach((seg,i)=>{
      const len=(seg.val/scale)*circ;
      arcs+=`<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="${seg.color}"
        stroke-width="${sw}" stroke-dasharray="${len.toFixed(2)} ${(circ-len).toFixed(2)}"
        stroke-dashoffset="${(circ*0.25-off).toFixed(2)}"
        style="transition:stroke-dasharray .7s ease ${(i*.1).toFixed(2)}s"/>`;
      off+=len;
    });
    const remLen=Math.max(0,((bgt-gt)/scale)*circ);
    if(remLen>1) arcs+=`<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="rgba(255,255,255,.06)"
      stroke-width="${sw}" stroke-dasharray="${remLen.toFixed(2)} ${(circ-remLen).toFixed(2)}"
      stroke-dashoffset="${(circ*0.25-off).toFixed(2)}"/>`;
    const pctLabel=pct>999?"999+%":pct+"%";
    donutHtml=`<div class="donut-wrap">
      <svg width="${sz}" height="${sz}" viewBox="0 0 ${sz} ${sz}" style="flex-shrink:0" role="img" aria-label="${pct}% of budget used">
        <circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="var(--border)" stroke-width="${sw}"/>
        ${arcs}
        <text x="${cx}" y="${cy-4}" text-anchor="middle" fill="${clr}" font-size="19" font-weight="800" font-family="var(--heading)">${pctLabel}</text>
        <text x="${cx}" y="${cy+14}" text-anchor="middle" fill="var(--fg-dim)" font-size="12">of budget</text>
      </svg>
      <div class="donut-legend">
        ${segs.map(s=>`<div class="donut-legend-row">
          <div class="donut-dot" style="background:${s.color}"></div>
          <span class="donut-label">${esc(s.label)}</span>
          <span class="donut-val">${fmtMoney(s.val)}</span>
        </div>`).join("")}
      </div>
    </div>`;
  }

  const onSiteNote=(b.onSite>0&&!S._richBudget)?`<div class="budget-sub">On-site: meals ${fmtMoney(b.onSiteFood)} · local transport ${fmtMoney(b.onSiteTransport)} · extra activities ${fmtMoney(b.onSiteActivities)}</div>`:"";
  return `<section class="card budget-card" id="sm-budget" aria-labelledby="budgetTitle">
    <div class="card-head">
      <h3 class="section-title" id="budgetTitle">${icon("wallet")} ${esc(t("summary.budgetBreakdown","Budget breakdown"))}</h3>
      ${bgt>0?`<span class="pill-soft" style="color:${clr}">${pct}% of budget</span>`:""}
    </div>
    ${donutHtml}
    <div class="budget-rows">
      <div class="budget-row"><span>Booked (flights, hotel, car, tickets)</span><span class="budget-val">${fmtMoney(b.booked)}</span></div>
      <div class="budget-row"><span>On-site estimate (from itinerary)</span><span class="budget-val">${fmtMoney(b.onSite)}</span></div>
      ${onSiteNote}
      ${b.cityTax>0?`<div class="budget-row"><span>City tax (paid locally)</span><span class="budget-val">${fmtMoney(b.cityTax)}</span></div>`:""}
      <div class="budget-row budget-row-total"><span>All-in estimate</span><strong style="color:${clr}">${fmtMoney(gt)}</strong></div>
      <div class="budget-row"><span>Your budget</span><span>${fmtMoney(bgt)}</span></div>
      <div class="budget-remaining" style="color:${clr}">${ok?`${icon("check")} ${fmtMoney(bgt-gt)} remaining`:`${icon("warning")} ${fmtMoney(gt-bgt)} over budget`}</div>
    </div>
    <div class="card-note">${esc(typeof uiText==="function"?uiText("The all-in estimate combines your selected bookings with on-site costs (meals, local transport and extra activities) estimated from your itinerary."):"The all-in estimate combines your selected bookings with on-site costs (meals, local transport and extra activities) estimated from your itinerary.")}</div>
  </section>`;
}
