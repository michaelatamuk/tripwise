/* Default trip dates: 30 days from today for a 2-day trip (kept in the future) */
function _defaultTripDates(daysAhead=30, tripLength=2){
  const fmt=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
  const from=new Date(); from.setHours(12,0,0,0); from.setDate(from.getDate()+daysAhead);
  const to=new Date(from); to.setDate(to.getDate()+tripLength);
  return {dateFrom:fmt(from), dateTo:fmt(to)};
}
const _DEF_DATES=_defaultTripDates();

const S = {
  phase: 0, loading: false, error: "", info: "",
  apiEndpoint: "/api/travel",
  serverMode: "jiuwenswarm",
  jiuwenswarm_mode: "agent",  // agent | agent.fast | team | code.normal
  agentStatus: "", agentEventLog: [],
  lastFailedTask: null,
  profile:  { adults:"1", children:"1", childAges:"5", specialNeeds:"none", origin:"Paris" },
  budget:   { total:"2000", currency:"USD ($)", dateFrom:_DEF_DATES.dateFrom, dateTo:_DEF_DATES.dateTo, flexibility:"±1 week" },
  prefs:    { interests:["Culture","Food"], style:"Mid-range comfort", priority:"Best experience" },
  destinations:[], selectedDest:null,
  flights:[],      selectedFlight:null, flightsSkipped:false,
  hotels:[],       selectedHotel:null,  hotelsSkipped:false,
  carRentals:[],   selectedCar:null,    carSkipped:false,
  attractions:[],  selectedAttractions:[], attractionsSkipped:false,
  itinerary:null,
  // ── new features ──
  weather:null, destCoords:null, tripTimezone:null, originTimezone:null, _confettiFired:false,
  currencyRate:null, packingChecked:{}, packingTab:'list', itineraryView:'list', voicePlaying:false,
  attractionImages:{}, hotelImages:{}, carImages:{}, flightImages:{}, destImages:{}, destHeroImage:null,
  // user-configurable result counts (saved/loaded by settings_modal.js)
  numDestinations:2, numFlights:2, numHotels:2, numCarRentals:2, numAttractions:2,
};
