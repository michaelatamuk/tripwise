/* Default trip dates: 30 days from today (kept in the future).
   Date model: dateFrom = check-in, dateTo = check-out.
   nights = dateTo - dateFrom, days = nights + 1. */
function _defaultTripDates(daysAhead=30, nights=3){
  const fmt=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
  const from=new Date(); from.setHours(12,0,0,0); from.setDate(from.getDate()+daysAhead);
  const to=new Date(from); to.setDate(to.getDate()+nights);
  return {dateFrom:fmt(from), dateTo:fmt(to)};
}
const _DEF_DATES=_defaultTripDates();

const S = {
  phase: 0, loading: false, error: "", info: "",
  // Planning path before step 0: "assistant" by default, or "manual" if the user switches.
  planEntry: "assistant",
  apiEndpoint: "/api/travel",
  serverMode: "jiuwenswarm",
  jiuwenswarm_mode: "agent",  // agent | agent.fast | team | code.normal
  agentStatus: "", agentEventLog: [],
  lastFailedTask: null,
  profile:  { adults:"2", children:"0", childAges:"", specialNeeds:"", origin:"Paris" },
  budget:   { total:"2000", currency:"USD ($)", dateFrom:_DEF_DATES.dateFrom, dateTo:_DEF_DATES.dateTo, flexibility:"±1 week" },
  prefs:    { interests:["Culture","Food"], style:"Mid-range comfort", priority:"Best experience" },
  destinations:[], selectedDest:null,
  flights:[],      selectedFlight:null, flightsSkipped:false,
  hotels:[],       selectedHotel:null,  hotelsSkipped:false,
  carRentals:[],   selectedCar:null,    carSkipped:false,
  attractions:[],  selectedAttractions:[], attractionsSkipped:false,
  itinerary:null,
  // ── navigation / edit state ──
  maxPhase:0, editingFromSummary:false,
  // ── Agent Activity panel state ──
  agentLogOpen:false, techLogOpen:false, _eventsCollapsed:false,
  // Opt-in debug logger (Settings → Privacy & data): adds an Assistant log tab in the right rail.
  assistantDebugLog:false, agentDebugLog:[],
  // ── features ──
  weather:null, weatherStatus:"idle", weatherError:"", destCoords:null, tripTimezone:null, originTimezone:null, _confettiFired:false,
  currencyRate:null, currencyStatus:"idle", currencyError:"",
  packingChecked:{}, packingTab:'list', itineraryView:'list', voicePlaying:false,
  phrasesOpen:true, ctxOpen:false, mapDayFilter:'all',
  attractionImages:{}, hotelImages:{}, carImages:{}, flightImages:{}, destImages:{}, destHeroImage:null,
  _confirmDeleteTrip:null, _savedSearch:'', _savedFilter:'all', _savedDupOpen:{}, _serverTrips:[],
  // user-configurable result counts (saved/loaded by settings_modal.js)
  numDestinations:2, numFlights:2, numHotels:2, numCarRentals:2, numAttractions:2,
};
