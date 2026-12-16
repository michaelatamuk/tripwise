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
function modeDisplay(mode){
  return SERVER_LABELS[mode]||mode;
}
function modeBadgeText(mode){
  return modeDisplay(mode);
}

const _DAY_COLORS=["#E76F51","#2A9D8F","#E9C46A","#7C6FF0","#4EA8DE","#F4A261"];
