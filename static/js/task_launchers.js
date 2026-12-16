/* ── task launchers ───────────────────────────────────────────────── */
function _setResultData(key, val){
  if(window.TripStore && typeof TripStore.setResults==="function") TripStore.setResults({[key]: val});
  else S[key]=val;
}
function _syncCanonicalFromLegacy(){
  if(!window.TripStore) return;
  if(typeof TripStore.syncResultsFromLegacy==="function") TripStore.syncResultsFromLegacy();
  if(typeof TripStore.syncSelectionsFromLegacy==="function") TripStore.syncSelectionsFromLegacy();
}
function _prepDestFetches(){
  S.weather=null; S.weatherStatus="loading"; S.weatherError="";
  S.tripTimezone=null; S.currencyRate=null; S.currencyStatus="loading"; S.currencyError="";
  S.destHeroImage=null;
  fetchDestWeather(); fetchCurrencyRate(); fetchDestHeroImage();
}
function skipFlights(){
  S.flights=[]; S.selectedFlight=null; S.flightsSkipped=true;
  _syncCanonicalFromLegacy();
  _prepDestFetches();
  if(S.hotels.length>0&&!S.hotelsSkipped) setPhase(5); else findHotels();
}
function skipHotels(){
  S.hotels=[]; S.selectedHotel=null; S.hotelsSkipped=true;
  _syncCanonicalFromLegacy();
  if(S.carRentals.length>0&&!S.carSkipped) setPhase(6); else findCarRentals();
}
function skipCarRental(){
  S.carRentals=[]; S.selectedCar=null; S.carSkipped=true;
  _syncCanonicalFromLegacy();
  if(S.attractions.length>0&&!S.attractionsSkipped) setPhase(7); else findAttractions();
}
function skipAttractions(){
  S.attractions=[]; S.selectedAttractions=[]; S.attractionsSkipped=true;
  S.attractionImages={};
  _syncCanonicalFromLegacy();
  generateItinerary();
}
function findDestinations(){
  const prevPhase=S.phase;
  S._assistantStepLog=[];
  S.phase=3; S.maxPhase=Math.max(S.maxPhase||0,3);
  S.selectedDest=null; S.destImages={}; S.lastFailedTask="findDestinations";
  S.destinations=[];
  // Fresh destination results invalidate anything built on the previous choice
  S.flights=[]; S.selectedFlight=null; S.flightsSkipped=false;
  S.hotels=[]; S.selectedHotel=null; S.hotelsSkipped=false;
  S.carRentals=[]; S.selectedCar=null; S.carSkipped=false;
  S.attractions=[]; S.selectedAttractions=[]; S.attractionsSkipped=false;
  S.itinerary=null; S._confettiFired=false;
  S.weather=null; S.weatherStatus="idle"; S.weatherError=""; S.tripTimezone=null; S.originTimezone=null;
  S.currencyRate=null; S.currencyStatus="idle"; S.currencyError="";
  S.destHeroImage=null; S.destCoords=null;
  _syncCanonicalFromLegacy();
  runTask("destinations",d=>{_setResultData("destinations",d);S.destImages={};S.lastFailedTask=null;fetchDestinationImages();},()=>S.phase=prevPhase);
}
function findFlights(){
  const prevPhase=S.phase;
  S.phase=4; S.maxPhase=Math.max(S.maxPhase||0,4);
  S.selectedFlight=null; S.flightsSkipped=false; S.lastFailedTask="findFlights";
  S.flights=[];
  _syncCanonicalFromLegacy();
  _prepDestFetches();
  runTask("flights",d=>{_setResultData("flights",d);S.lastFailedTask=null;},()=>S.phase=prevPhase);
}
function findHotels(){
  const prevPhase=S.phase;
  S.phase=5; S.maxPhase=Math.max(S.maxPhase||0,5);
  S.selectedHotel=null; S.hotelsSkipped=false; S.lastFailedTask="findHotels";
  S.hotels=[]; S.hotelImages={};
  _syncCanonicalFromLegacy();
  runTask("hotels",d=>{_setResultData("hotels",d);S.lastFailedTask=null;fetchHotelImages();},()=>S.phase=prevPhase);
}
function findCarRentals(){
  const prevPhase=S.phase;
  S.phase=6; S.maxPhase=Math.max(S.maxPhase||0,6);
  S.selectedCar=null; S.carSkipped=false; S.lastFailedTask="findCarRentals";
  S.carRentals=[]; S.carImages={};
  _syncCanonicalFromLegacy();
  runTask("carrental",d=>{_setResultData("carRentals",d);S.lastFailedTask=null;fetchCarImages();},()=>S.phase=prevPhase);
}
function findAttractions(){
  const prevPhase=S.phase;
  S.phase=7; S.maxPhase=Math.max(S.maxPhase||0,7);
  S.selectedAttractions=[]; S.attractionImages={}; S.attractionsSkipped=false; S.lastFailedTask="findAttractions";
  S.attractions=[];
  _syncCanonicalFromLegacy();
  runTask("attractions",d=>{_setResultData("attractions",d);S.lastFailedTask=null;fetchAttractionImages();},()=>S.phase=prevPhase);
}
function generateItinerary(){
  const prevPhase=S.phase;
  S.phase=8; S.maxPhase=Math.max(S.maxPhase||0,8); S.lastFailedTask="generateItinerary";
  _syncCanonicalFromLegacy();
  runTask("itinerary",d=>{_setResultData("itinerary",d);S.lastFailedTask=null;S._confettiFired=false;},()=>S.phase=prevPhase);
}
