/* ── Trip Library backend bridge (Phase A) ─────────────────────────────
   Keeps the legacy localStorage flow working instantly, and mirrors saved
   trips + revisions to the local SQLite Trip Library API when available. */
(function () {
  const API = "/api";
  let _canonicalCache = null;
  const _canonicalSubs = new Set();
  function _clone(x) { return x == null ? x : JSON.parse(JSON.stringify(x)); }
  function _emitCanonical(state) {
    _canonicalSubs.forEach(fn => { try { fn(_clone(state)); } catch (_) {} });
  }

  async function api(path, opts) {
    const res = await fetch(API + path, {
      headers: { "Content-Type": "application/json", ...(opts && opts.headers) },
      ...opts,
    });
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) {
      const err = (data && data.error) || { code: "http_" + res.status, message: "Request failed" };
      const e = new Error(err.message || "Request failed");
      e.code = err.code; e.details = err.details || {};
      throw e;
    }
    return data;
  }

  function _num(v, fallback) {
    const n = parseFloat(String(v == null ? "" : v).replace(/[^0-9.\-]/g, ""));
    return Number.isFinite(n) ? n : fallback;
  }

  function _priceOf(x) {
    if (!x || typeof x !== "object") return 0;
    return _num(x.price || x.total || x.estimatedCost || x.pricePerNight || x.cost, 0);
  }

  function canonicalStateFromLegacy(serverId) {
    if (typeof S === "undefined") return null;
    const snap = typeof _compactSnapshot === "function" ? _compactSnapshot() : JSON.parse(JSON.stringify(S));
    const inp = _inputState || null;
    const sels = _selectionState || null;
    const res = _resultsState || null;
    const profileSrc = inp ? { adults: inp.travelers.adults, children: inp.travelers.children, childAges: inp.childAges, origin: inp.origin, specialNeeds: inp.specialNeeds } : (S.profile || {});
    const budgetSrc = inp ? Object.assign({}, S.budget || {}, inp.budget) : (S.budget || {});
    const tripCcy = (String((budgetSrc && budgetSrc.currency) || "USD").match(/^([A-Z]{3})/) || [null, "USD"])[1];
    const prefsSrc = inp ? Object.assign({}, S.prefs || {}, inp.preferences) : (S.prefs || {});
    const selecSrc = sels ? { selectedDest: sels.destination, selectedFlight: sels.flight, selectedHotel: sels.hotel, selectedCar: sels.car, selectedAttractions: sels.attractions } : S;
    const resultsSrc = res ? { destinations: res.destinations, flights: res.flights, hotels: res.hotels, carRentals: res.carRentals, attractions: res.attractions, itinerary: res.itinerary } : S;
    const dest = selecSrc.selectedDest != null && resultsSrc.destinations && resultsSrc.destinations[selecSrc.selectedDest];
    const title = typeof tripDisplayTitle === "function" ? tripDisplayTitle(dest) : (dest && dest.name ? `${dest.name}${dest.country ? ", " + dest.country : ""}` : "My Trip");
    const dateFrom = budgetSrc.dateFrom || new Date().toISOString().slice(0, 10);
    const dateTo = budgetSrc.dateTo || dateFrom;
    const adults = Math.max(1, _num(profileSrc.adults, 1) || 1);
    const children = Math.max(0, _num(profileSrc.children, 0) || 0);
    const travelerCount = Math.max(1, adults + children);
    const total = Math.max(1, _num(budgetSrc.total, 2000) || 2000);
    const nights = Math.max(0, typeof tripNights === "function" ? tripNights(dateFrom, dateTo) : Math.round((Date.parse(dateTo) - Date.parse(dateFrom)) / 86400000) || 0);
    const tripLen = Math.max(1, typeof tripDays === "function" ? tripDays(dateFrom, dateTo) : nights + 1);
    let legacyBudget = null;
    try { if (typeof computeBudget === "function") legacyBudget = computeBudget(); } catch (_) { legacyBudget = null; }
    const flight = selecSrc.selectedFlight != null && resultsSrc.flights ? resultsSrc.flights[selecSrc.selectedFlight] : null;
    const hotel = selecSrc.selectedHotel != null && resultsSrc.hotels ? resultsSrc.hotels[selecSrc.selectedHotel] : null;
    const car = selecSrc.selectedCar != null && resultsSrc.carRentals ? resultsSrc.carRentals[selecSrc.selectedCar] : null;
    const atts = Array.isArray(selecSrc.selectedAttractions)
      ? selecSrc.selectedAttractions.map(i => (resultsSrc.attractions || [])[i]).filter(Boolean) : [];
    const attSel = atts.map((a, i) => {
      const unit = _num(a.estimatedCost != null ? a.estimatedCost : a.price, 0);
      return {
        id: "att-" + i, name: a.name || "Attraction",
        price: Math.round(unit * travelerCount * 100) / 100, unitPrice: unit, currency: tripCcy,
        lat: a.lat, lng: a.lng, tags: a.type ? [String(a.type).toLowerCase()] : [],
        date: dateFrom, time: "",
      };
    });
    const hotelRate = hotel ? _num(hotel.pricePerNight || hotel.price, 0) : 0;
    const carRate = car ? _num(car.pricePerDay || car.price, 0) : 0;
    const selections = {
      flight: flight ? {
        airline: flight.airline || flight.name || "Flight",
        flightNo: flight.flightNumber || flight.number || "",
        from: profileSrc.origin || "", to: dest ? (dest.name || "") : "",
        date: flight.date || dateFrom,
        depart: flight.outboundDepart || flight.depart || flight.departTime || "",
        arrive: flight.outboundArrive || flight.arrive || flight.arriveTime || "",
        returnFlightNo: flight.returnFlightNumber || flight.flightNumber || "",
        returnDate: flight.returnDate || dateTo,
        returnDepart: flight.returnDepart || flight.returnDepartTime || "",
        returnArrive: flight.returnArrive || flight.returnArriveTime || "",
        price: _priceOf(flight) || _num(flight.price, 0) * travelerCount, currency: tripCcy,
        confirmation: flight.confirmedCode || flight.confirmation || "",
      } : {},
      hotel: hotel ? {
        name: hotel.name || "Hotel", pricePerNight: hotelRate,
        nights, total: Math.round(hotelRate * nights * 100) / 100, currency: tripCcy,
        lat: hotel.lat, lng: hotel.lng, neighborhood: hotel.neighborhood || "",
        roomType: hotel.type || hotel.roomType || "Room", rating: hotel.rating,
        amenities: Array.isArray(hotel.amenities) ? hotel.amenities : [],
        checkIn: dateFrom, checkOut: dateTo,
        confirmation: hotel.confirmedCode || hotel.confirmation || "",
      } : {},
      car: car ? {
        company: car.company || car.provider || "Car rental", model: car.model || car.name || "",
        type: car.carType || car.type || "Compact", transmission: car.transmission || "Automatic",
        pricePerDay: carRate, days: tripLen, total: Math.round(carRate * tripLen * 100) / 100, currency: tripCcy,
        pickup: car.pickupLocation || car.pickup || "", pickupDate: dateFrom, returnDate: dateTo,
        lat: car.lat, lng: car.lng,
        confirmation: car.confirmedCode || car.confirmation || "",
      } : {},
      attractions: attSel,
    };
    const _mins = (t) => { try { const [h, m] = String(t).split(":").map(Number); return h * 60 + m; } catch (_) { return null; } };
    const days = [];
    if (resultsSrc.itinerary && Array.isArray(resultsSrc.itinerary.days)) {
      resultsSrc.itinerary.days.forEach((d, di) => {
        const items = (d.items || []).map((it, ii) => {
          const t = it.time || "09:00";
          const e = it.endTime || null;
          const m1 = _mins(t), m2 = e ? _mins(e) : null;
          const durationMin = (m1 != null && m2 != null && m2 > m1) ? (m2 - m1) : 60;
          return {
            id: it.id || `d${di + 1}-i${ii + 1}`,
            time: t, endTime: e, durationMin,
            activity: it.activity || it.title || "Activity",
            location: it.location || "",
            lat: it.lat != null ? Number(it.lat) : null, lng: it.lng != null ? Number(it.lng) : null,
            cost: _num(it.cost, 0),
            kind: it.kind || (it.type === "food" ? "food" : (it.type === "transport" ? "transport" : (it.type === "stay" ? "stay" : (it.type === "activity" ? "activity" : "sight")))),
            tags: Array.isArray(it.tags) ? it.tags : (it.type ? [String(it.type).toLowerCase()] : []),
            notes: it.notes || "",
            walkingKm: _num(it.walkingKm, 0),
            locked: !!it.locked,
            booked: !!it.booked,
            doneAt: null,
            source: "manual",
          };
        });
        days.push({ date: d.date || dateFrom, title: d.title || `Day ${di + 1}`, items });
      });
    }
    const legacyLocks = S._locks || {};
    const dayLocks = Object.keys(S._dayLocks || {}).filter(k => S._dayLocks[k]).map(k => Number(k));
    const st = {
      version: 2,
      id: serverId || "",
      title,
      status: S.phase === 9 ? "upcoming" : "draft",
      planningMode: ['jiuwenswarm', 'openjiuwen', 'sample'].includes(S.serverMode) ? S.serverMode : "",
      origin: profileSrc.origin || "",
      destination: dest ? (dest.name || "") : "",
      dateFrom, dateTo,
      travelers: { adults, children },
      currency: tripCcy,
      budget: {
        total, currency: tripCcy,
        city_tax: Math.max(0, _num(budgetSrc.cityTax, 0)),
        onsite: Math.max(0, legacyBudget ? _num(legacyBudget.onSite, 0) : 0),
        notes: "",
      },
      selections,
      itinerary: { days },
      locks: {
        flights: !!(legacyLocks.flight || (flight && flight.locked)),
        hotel: !!(legacyLocks.hotel || (hotel && hotel.locked)),
        car: !!(legacyLocks.car || (car && car.locked)),
        items: [], days: dayLocks,
      },
      bookings: [], documents: [], claims: [], expenses: [], memoriesApplied: [],
      preferences: prefsSrc ? JSON.parse(JSON.stringify(prefsSrc)) : {},
      weatherSnapshot: {},
      legacySnapshot: snap,
      createdAt: (_canonicalCache && _canonicalCache.createdAt) || new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
      updatedAt: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    };
    return st;
  }

  async function saveLegacyTripToBackend(entry, index) {
    try {
      const state = canonicalStateFromLegacy(entry.serverId || null);
      let res;
      if (entry.serverId) {
        state.id = entry.serverId;
        try {
          res = await api(`/trips/${entry.serverId}`, {
            method: "PUT",
            body: JSON.stringify({ state, baseRevisionSeq: entry.revisionSeq, label: "Saved trip", source: "manual" }),
          });
        } catch (err) {
          if (err.code !== "stale_revision" && err.code !== "not_found") throw err;
          res = await api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
        }
      } else {
        res = await api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
      }
      const trip = res.trip;
      const saves = getSavedTrips();
      if (saves[index] && saves[index].savedAt === entry.savedAt) {
        saves[index].serverId = trip.id;
        saves[index].revisionSeq = trip.revisionSeq || 1;
        localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
      }
      if (typeof showToast === "function") {
        const btn = document.getElementById("saveTripBtn");
        if (btn) btn.title = "Saved to local Trip Library";
      }
      return trip;
    } catch (err) {
      // Backend offline: keep localStorage save silently; user still has local copy.
      return null;
    }
  }

  async function listServerTrips() {
    try {
      const res = await api("/trips");
      return (res && res.trips) || [];
    } catch (_) {
      return null;
    }
  }

  async function deleteServerTrip(id) {
    try { await api(`/trips/${id}`, { method: "DELETE" }); return true; }
    catch (_) { return false; }
  }

  async function fetchServerTrip(id) {
    const res = await api(`/trips/${id}`);
    return res.trip;
  }

  async function restoreLegacyFromServer(trip) {
    const snap = trip && trip.legacySnapshot;
    if (!snap || typeof snap !== "object" || !Object.keys(snap).length) return false;
    const restored = typeof _restoreSnapshot === "function" ? _restoreSnapshot(snap) : snap;
    Object.assign(S, restored);
    if (typeof _afterTripRestore === "function") _afterTripRestore();
    S.packingChecked = S.packingChecked || {};
    S._serverTripId = trip.id;
    S._serverRevisionSeq = trip.revisionSeq || 1;
    S._tripTitle = String((trip && trip.title) || "").trim() || null;
    _canonicalCache = _clone(trip);
    _syncInputFromLegacy();
    _syncSelectionsFromLegacy();
    _syncResultsFromLegacy();
    return true;
  }

  function validateCanonicalState(state) {
    const errors = [];
    const st = state || {};
    if (!String(st.title || "").trim()) errors.push("Trip title is required");
    if (!String(st.destination || "").trim()) errors.push("Destination is required");
    if (!st.dateFrom || !st.dateTo) errors.push("Trip dates are required");
    else if (String(st.dateTo) < String(st.dateFrom)) errors.push("Return date must be after the start date");
    if (!(Number((st.budget || {}).total) > 0)) errors.push("Budget must be greater than zero");
    const tr = st.travelers || {};
    if (Number(tr.adults || 0) < 1) errors.push("At least one adult traveler is required");
    const sel = st.selections || {};
    const hotel = sel.hotel || {};
    const destBlob = `${st.destination || ""} ${st.title || ""}`.toLowerCase();
    const isBarcelona = destBlob.includes("barcelona") || destBlob.includes("costa brava");
    const hotelName = String(hotel.name || "").toLowerCase();
    if (!isBarcelona && (hotelName.includes("casa fuster") || hotelName.includes("hotel arts barcelona"))) {
      errors.push("Hotel belongs to Barcelona, not this trip's destination");
    }
    if (!isBarcelona && hotel.lat != null && hotel.lng != null) {
      const lat = Number(hotel.lat), lng = Number(hotel.lng);
      if (lat >= 41.2 && lat <= 41.5 && lng >= 2.0 && lng <= 2.3) {
        errors.push("Hotel location belongs to Barcelona, not this trip's destination");
      }
    }
    for (const [key, val] of [["flight", sel.flight || {}], ["hotel", hotel], ["car", sel.car || {}]]) {
      if (val && val.price != null && Number(val.price) < 0) errors.push(`${key} price cannot be negative`);
      if (val && val.total != null && Number(val.total) < 0) errors.push(`${key} total cannot be negative`);
    }
    const seenItems = new Set();
    ((st.itinerary || {}).days || []).forEach(day => {
      (day.items || []).forEach(item => {
        const id = item && item.id;
        if (id && seenItems.has(id)) errors.push(`Duplicate itinerary item id: ${id}`);
        if (id) seenItems.add(id);
      });
    });
    return { ok: errors.length === 0, errors };
  }

  let _inputState = null;
  function _readLegacyInput() {
    const p = (typeof S !== "undefined" && S.profile) || {};
    const b = (typeof S !== "undefined" && S.budget) || {};
    const pr = (typeof S !== "undefined" && S.prefs) || {};
    return {
      travelers: { adults: p.adults == null ? "2" : p.adults, children: p.children == null ? "0" : p.children },
      origin: p.origin || "",
      childAges: p.childAges || "",
      specialNeeds: p.specialNeeds || "",
      budget: {
        total: b.total == null ? "" : b.total,
        currency: b.currency || "USD ($)",
        dateFrom: b.dateFrom || "",
        dateTo: b.dateTo || "",
        flexibility: b.flexibility || "±1 week",
      },
      preferences: {
        interests: Array.isArray(pr.interests) ? pr.interests.slice() : [],
        style: pr.style || "",
        priority: pr.priority || "",
      },
    };
  }
  function _syncInputFromLegacy() { _inputState = _readLegacyInput(); return _clone(_inputState); }
  let _selectionState = null;
  function _readLegacySelections() {
    if (typeof S === "undefined") return { destination: null, flight: null, hotel: null, car: null, attractions: [] };
    return {
      destination: S.selectedDest == null ? null : S.selectedDest,
      flight: S.selectedFlight == null ? null : S.selectedFlight,
      hotel: S.selectedHotel == null ? null : S.selectedHotel,
      car: S.selectedCar == null ? null : S.selectedCar,
      attractions: Array.isArray(S.selectedAttractions) ? S.selectedAttractions.slice() : [],
    };
  }
  function _syncSelectionsFromLegacy() { _selectionState = _readLegacySelections(); return _clone(_selectionState); }
  let _resultsState = null;
  function _readLegacyResults() {
    const arr = (k) => Array.isArray(typeof S !== "undefined" && S[k]) ? _clone(S[k]) : [];
    return {
      destinations: arr("destinations"), flights: arr("flights"), hotels: arr("hotels"),
      carRentals: arr("carRentals"), attractions: arr("attractions"),
      itinerary: (typeof S !== "undefined" && S.itinerary) ? _clone(S.itinerary) : null,
      itineraryView: (typeof S !== "undefined" && S.itineraryView) || "list",
      skipped: {
        flights: !!(typeof S !== "undefined" && S.flightsSkipped),
        hotels: !!(typeof S !== "undefined" && S.hotelsSkipped),
        car: !!(typeof S !== "undefined" && S.carSkipped),
        attractions: !!(typeof S !== "undefined" && S.attractionsSkipped),
      },
    };
  }
  function _syncResultsFromLegacy() { _resultsState = _readLegacyResults(); return _clone(_resultsState); }

  const TripStore = {
    getInput() {
      if (!_inputState) _inputState = _readLegacyInput();
      return _clone(_inputState);
    },
    syncInputFromLegacy() {
      return _syncInputFromLegacy();
    },
    getSelections() {
      if (!_selectionState) _selectionState = _readLegacySelections();
      return _clone(_selectionState);
    },
    syncSelectionsFromLegacy() {
      return _syncSelectionsFromLegacy();
    },
    setSelection(kind, value) {
      if (!_selectionState) _selectionState = _readLegacySelections();
      const lengths = {
        destination: ((typeof S !== "undefined" && S.destinations) || []).length,
        flight: ((typeof S !== "undefined" && S.flights) || []).length,
        hotel: ((typeof S !== "undefined" && S.hotels) || []).length,
        car: ((typeof S !== "undefined" && S.carRentals) || []).length,
        attractions: ((typeof S !== "undefined" && S.attractions) || []).length,
      };
      const fail = (msg) => { const err = new Error(msg); err.code = "invalid_selection"; throw err; };
      if (kind === "destination" || kind === "flight" || kind === "hotel" || kind === "car") {
        if (value !== null && value !== undefined) {
          const idx = Number(value);
          if (!Number.isInteger(idx) || idx < 0 || idx >= lengths[kind]) fail(`Invalid ${kind} selection`);
          value = idx;
        } else {
          value = null;
        }
        _selectionState[kind] = value;
        if (typeof S !== "undefined") {
          if (kind === "destination") S.selectedDest = value;
          if (kind === "flight") S.selectedFlight = value;
          if (kind === "hotel") S.selectedHotel = value;
          if (kind === "car") S.selectedCar = value;
        }
        _emitCanonical(_canonicalCache || _selectionState);
        return value;
      }
      if (kind === "attractions" || kind === "attraction") {
        const arr = Array.isArray(value) ? value : [value];
        const clean = Array.from(new Set(arr.map(Number).filter(n => Number.isInteger(n) && n >= 0 && n < lengths.attractions)));
        _selectionState.attractions = clean;
        if (typeof S !== "undefined") S.selectedAttractions = clean.slice();
        _emitCanonical(_canonicalCache || _selectionState);
        return clean.slice();
      }
      fail(`Unknown selection kind: ${kind}`);
    },
    updateInput(path, value) {
      if (!_inputState) _inputState = _readLegacyInput();
      const parts = String(path || "").split(".");
      const sec = parts[0];
      const key = parts.slice(1).join(".");
      if (!key) {
        if (sec === "origin" || sec === "childAges" || sec === "specialNeeds") {
          _inputState[sec] = value;
          if (typeof S !== "undefined" && S.profile) S.profile[sec] = value;
          _emitCanonical(_canonicalCache || _inputState);
          return true;
        }
        return false;
      }
      if (sec === "travelers") {
        _inputState.travelers[key] = value;
        if (typeof S !== "undefined" && S.profile) S.profile[key] = value;
      } else if (sec === "budget") {
        _inputState.budget[key] = value;
        if (typeof S !== "undefined" && S.budget) S.budget[key] = value;
      } else if (sec === "preferences" || sec === "prefs") {
        _inputState.preferences[key] = Array.isArray(value) ? value.slice() : value;
        if (typeof S !== "undefined" && S.prefs) S.prefs[key] = Array.isArray(value) ? value.slice() : value;
      } else {
        return false;
      }
      _emitCanonical(_canonicalCache || _inputState);
      return true;
    },
    updateFromBind(sec, key, value) {
      if (sec === "profile") {
        const path = (key === "adults" || key === "children") ? `travelers.${key}` : key;
        return this.updateInput(path, value);
      }
      if (sec === "budget") return this.updateInput(`budget.${key}`, value);
      if (sec === "prefs") return this.updateInput(`preferences.${key}`, value);
      return false;
    },
    getResults() {
      if (!_resultsState) _resultsState = _readLegacyResults();
      return _clone(_resultsState);
    },
    getItinerary() {
      return this.getResults().itinerary;
    },
    syncResultsFromLegacy() {
      return _syncResultsFromLegacy();
    },
    setResults(partial) {
      if (!_resultsState) _resultsState = _readLegacyResults();
      const p = partial || {};
      const listKeys = ["destinations", "flights", "hotels", "carRentals", "attractions"];
      for (const k of listKeys) {
        if (Array.isArray(p[k])) {
          _resultsState[k] = _clone(p[k]);
          if (typeof S !== "undefined") S[k] = _clone(p[k]);
        }
      }
      if (Object.prototype.hasOwnProperty.call(p, "itinerary")) {
        _resultsState.itinerary = p.itinerary ? _clone(p.itinerary) : null;
        if (typeof S !== "undefined") S.itinerary = p.itinerary ? _clone(p.itinerary) : null;
      }
      if (p.itineraryView) {
        _resultsState.itineraryView = String(p.itineraryView);
        if (typeof S !== "undefined") S.itineraryView = _resultsState.itineraryView;
      }
      if (p.skipped && typeof p.skipped === "object") {
        for (const [k, v] of Object.entries(p.skipped)) {
          _resultsState.skipped[k] = !!v;
          if (typeof S !== "undefined") {
            if (k === "flights") S.flightsSkipped = !!v;
            if (k === "hotels") S.hotelsSkipped = !!v;
            if (k === "car") S.carSkipped = !!v;
            if (k === "attractions") S.attractionsSkipped = !!v;
          }
        }
      }
      _emitCanonical(_canonicalCache || _resultsState);
      return _clone(_resultsState);
    },
    setItinerary(itinerary) {
      return this.setResults({ itinerary });
    },
    capture() {
      return canonicalStateFromLegacy((typeof S !== "undefined" && S._serverTripId) || null);
    },
    get() {
      if (_canonicalCache && typeof S !== "undefined" && S._serverTripId && _canonicalCache.id === S._serverTripId) {
        return _clone(_canonicalCache);
      }
      return _clone(this.capture());
    },
    set(state) {
      if (!state || typeof state !== "object") throw new Error("TripStore.set requires a canonical trip state");
      const check = validateCanonicalState(state);
      if (!check.ok) {
        const err = new Error(check.errors.join("; "));
        err.code = "invalid_state"; err.errors = check.errors;
        throw err;
      }
      _canonicalCache = _clone(state);
      _emitCanonical(_canonicalCache);
      return _clone(_canonicalCache);
    },
    validate(state) {
      return validateCanonicalState(state || this.get());
    },
    subscribe(fn) {
      if (typeof fn !== "function") return () => {};
      _canonicalSubs.add(fn);
      return () => _canonicalSubs.delete(fn);
    },
    async ensureBackend() {
      if (typeof S !== "undefined" && S._serverTripId) return S._serverTripId;
      if (!window.TripLibrary) throw new Error("Trip Library API unavailable");
      const state = this.capture();
      const check = this.validate(state);
      if (!check.ok) {
        const err = new Error(check.errors.join("; "));
        err.code = "invalid_state"; err.errors = check.errors; throw err;
      }
      const res = await api("/trips", { method: "POST", body: JSON.stringify({ state: { ...state, id: "" } }) });
      S._serverTripId = res.trip.id;
      S._serverRevisionSeq = res.revisionSeq || 1;
      _canonicalCache = _clone(res.trip);
      _emitCanonical(_canonicalCache);
      return S._serverTripId;
    },
    async previewPatch(patch) {
      const tripId = await this.ensureBackend();
      const p = { ...(patch || {}), tripId };
      return api(`/trips/${tripId}/patches/preview`, { method: "POST", body: JSON.stringify({ patch: p }) });
    },
    async applyPatch(patch, opts) {
      const o = opts || {};
      const tripId = await this.ensureBackend();
      if (!patch || !Array.isArray(patch.ops) || !patch.ops.length) throw new Error("Patch requires ops");
      const p = { ...patch, tripId };
      const legacySnapshot = o.legacySnapshot || (typeof _compactSnapshot === "function" ? _compactSnapshot() : undefined);
      const res = await api(`/trips/${tripId}/patches/apply`, {
        method: "POST",
        body: JSON.stringify({
          patch: p,
          baseRevisionSeq: o.baseRevisionSeq || S._serverRevisionSeq || undefined,
          legacySnapshot,
        }),
      });
      S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (res && res.trip) {
        _canonicalCache = _clone(res.trip);
        _emitCanonical(_canonicalCache);
      }
      return res;
    },
    async undo() {
      const tripId = await this.ensureBackend();
      const res = await api(`/trips/${tripId}/undo`, { method: "POST", body: JSON.stringify({}) });
      S._serverRevisionSeq = (res.revision && res.revision.seq) || S._serverRevisionSeq;
      if (res && res.trip) {
        _canonicalCache = _clone(res.trip);
        _emitCanonical(_canonicalCache);
      }
      return res;
    },
    _pendingKey(tripId) { return "tw_sync_pending_" + tripId; },
    getPendingSync(tripId) {
      try {
        const raw = localStorage.getItem(this._pendingKey(tripId || S._serverTripId || ""));
        return raw ? JSON.parse(raw) : null;
      } catch (_) { return null; }
    },
    _queuePending(tripId, payload) {
      try { localStorage.setItem(this._pendingKey(tripId), JSON.stringify(payload)); } catch (_) {}
    },
    _clearPending(tripId) {
      try { localStorage.removeItem(this._pendingKey(tripId)); } catch (_) {}
    },
    async pushSync(label) {
      const tripId = S._serverTripId || await this.ensureBackend();
      const state = this.capture();
      const base = S._serverRevisionSeq || 1;
      const request = { baseRevisionSeq: base, state, label: label || "Synced from this device" };
      try {
        const res = await api(`/trips/${tripId}/sync`, { method: "POST", body: JSON.stringify(request) });
        S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
        if (res && res.trip) { _canonicalCache = _clone(res.trip); _emitCanonical(_canonicalCache); }
        this._clearPending(tripId);
        return { status: "synced", revisionSeq: S._serverRevisionSeq };
      } catch (e) {
        if (e && e.code === "sync_conflict") {
          const details = e.details || {};
          return { status: "conflict", serverRevisionSeq: details.serverRevisionSeq, serverState: details.serverState };
        }
        if (!e || !e.code) {
          this._queuePending(tripId, { state, baseRevisionSeq: base, label: request.label, at: Date.now() });
          return { status: "queued" };
        }
        throw e;
      }
    },
    async flushPendingSync() {
      const tripId = S._serverTripId;
      if (!tripId) return null;
      const p = this.getPendingSync(tripId);
      if (!p || !p.state) return null;
      try {
        const res = await api(`/trips/${tripId}/sync`, {
          method: "POST",
          body: JSON.stringify({ baseRevisionSeq: p.baseRevisionSeq || S._serverRevisionSeq || 1, state: p.state, label: p.label || "Synced from this device" }),
        });
        S._serverRevisionSeq = res.revisionSeq || S._serverRevisionSeq;
        if (res && res.trip) { _canonicalCache = _clone(res.trip); _emitCanonical(_canonicalCache); }
        this._clearPending(tripId);
        if (typeof showToast === "function") showToast("Pending sync uploaded");
        return { status: "synced", revisionSeq: S._serverRevisionSeq };
      } catch (e) {
        if (e && e.code) return { status: e.code === "sync_conflict" ? "conflict" : "error", message: e.message };
        return { status: "queued" };
      }
    },
  };
  if (typeof window !== "undefined" && window.addEventListener) {
    window.addEventListener("online", () => {
      try { if (window.TripStore && S && S._serverTripId) TripStore.flushPendingSync(); } catch (_) {}
    });
  }

  async function fetchRevisions(tripId) {
    const res = await api(`/trips/${tripId}/revisions`);
    return (res && res.revisions) || [];
  }

  async function undoServerTrip(tripId) {
    return api(`/trips/${tripId}/undo`, { method: "POST", body: JSON.stringify({}) });
  }

  async function restoreRevision(tripId, revisionId) {
    return api(`/trips/${tripId}/restore/${revisionId}`, { method: "POST", body: JSON.stringify({}) });
  }

  window.TripStore = TripStore;
  window.TripLibrary = {
    api,
    canonicalStateFromLegacy,
    saveLegacyTripToBackend,
    listServerTrips,
    deleteServerTrip,
    fetchServerTrip,
    restoreLegacyFromServer,
    fetchRevisions,
    undoServerTrip,
    restoreRevision,
  };
})();
