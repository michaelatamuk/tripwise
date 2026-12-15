const PHASES = [
  { id:"profile",       label:"Travelers",    icon:"users" },
  { id:"budget",        label:"Budget",       icon:"wallet" },
  { id:"preferences",   label:"Preferences",  icon:"target" },
  { id:"destinations",  label:"Destinations", icon:"globe" },
  { id:"flights",       label:"Flights",      icon:"plane" },
  { id:"accommodation", label:"Hotels",       icon:"bed" },
  { id:"carrental",     label:"Car Rental",   icon:"car" },
  { id:"attractions",   label:"Attractions",  icon:"ticket" },
  { id:"itinerary",     label:"Itinerary",    icon:"calendar" },
  { id:"summary",       label:"Your Trip",     icon:"map" },
];

const INTERESTS  = ["Beach","Culture","Adventure","Food","Nature","Nightlife","History","Shopping","Wellness","Family Fun","Photography","Architecture"];
const STYLES     = ["Luxury","Backpacker","Mid-range comfort","Boutique","All-inclusive"];
const PRIORITIES = ["Save money","Best experience","Least travel time","Off the beaten path","Family-friendly"];

// User-facing planning mode names (order: Deep -> Quick -> Instant Preview)
const SERVER_LABELS = {
  jiuwenswarm: "Deep Planning",
  openjiuwen:  "Quick Planning",
  sample:      "Instant Preview",
};
const SERVER_ENGINES = {
  jiuwenswarm: "JiuwenSwarm",
  openjiuwen:  "openJiuwen Native",
  sample:      "Sample Trip",
};
function modeDisplay(mode,{withEngine=true}={}){
  const name=SERVER_LABELS[mode]||mode;
  let engine=SERVER_ENGINES[mode]||mode;
  if(mode==="sample"&&typeof uiText==="function") engine=uiText(engine);
  return withEngine?`${name} · ${engine}`:name;
}
function modeBadgeText(mode){
  if(mode==="sample") return typeof uiText==="function"?uiText("Instant Preview · Sample Trip (no model)"):"Instant Preview · Sample Trip (no model)";
  if(mode==="openjiuwen") return "Quick Planning · openJiuwen Native";
  if(mode==="jiuwenswarm") return "Deep Planning · JiuwenSwarm";
  return modeDisplay(mode);
}

const _DAY_COLORS=["#E76F51","#2A9D8F","#E9C46A","#7C6FF0","#4EA8DE","#F4A261"];
