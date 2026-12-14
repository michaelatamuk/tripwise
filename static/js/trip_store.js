/* ── Trip Library backend bridge (Phase A) ─────────────────────────────
   Keeps the legacy localStorage flow working instantly, and mirrors saved
   trips + revisions to the local SQLite Trip Library API when available. */
(function () {
  const API = "/api";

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
    const dest = S.selectedDest != null && S.destinations && S.destinations[S.selectedDest];
    const title = dest && dest.name ? `${dest.name}${dest.country ? ", " + dest.country : ""}` : "My Trip";
    const dateFrom = (S.budget && S.budget.dateFrom) || new Date().toISOString().slice(0, 10);
    const dateTo = (S.budget && S.budget.dateTo) || dateFrom;
    const adults = Math.max(1, _num(S.profile && S.profile.adults, 1) || 1);
    const children = Math.max(0, _num(S.profile && S.profile.children, 0) || 0);
    const travelerCount = Math.max(1, adults + children);
    const total = Math.max(1, _num(S.budget && S.budget.total, 2000) || 2000);
    const nights = Math.max(0, typeof tripNights === "function" ? tripNights(dateFrom, dateTo) : Math.round((Date.parse(dateTo) - Date.parse(dateFrom)) / 86400000) || 0);
    const tripLen = Math.max(1, typeof tripDays === "function" ? tripDays(dateFrom, dateTo) : nights + 1);
    let legacyBudget = null;
    try { if (typeof computeBudget === "function") legacyBudget = computeBudget(); } catch (_) { legacyBudget = null; }
    const flight = S.selectedFlight != null && S.flights ? S.flights[S.selectedFlight] : null;
    const hotel = S.selectedHotel != null && S.hotels ? S.hotels[S.selectedHotel] : null;
    const car = S.selectedCar != null && S.carRentals ? S.carRentals[S.selectedCar] : null;
    const atts = Array.isArray(S.selectedAttractions)
      ? S.selectedAttractions.map(i => (S.attractions || [])[i]).filter(Boolean) : [];
    const attSel = atts.map((a, i) => {
      const unit = _num(a.estimatedCost != null ? a.estimatedCost : a.price, 0);
      return {
        id: "att-" + i, name: a.name || "Attraction",
        price: Math.round(unit * travelerCount * 100) / 100, unitPrice: unit, currency: "USD",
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
        from: (S.profile && S.profile.origin) || "", to: dest ? (dest.name || "") : "",
        date: flight.date || dateFrom,
        depart: flight.outboundDepart || flight.depart || flight.departTime || "",
        arrive: flight.outboundArrive || flight.arrive || flight.arriveTime || "",
        returnFlightNo: flight.returnFlightNumber || flight.flightNumber || "",
        returnDate: flight.returnDate || dateTo,
        returnDepart: flight.returnDepart || flight.returnDepartTime || "",
        returnArrive: flight.returnArrive || flight.returnArriveTime || "",
        price: _priceOf(flight) || _num(flight.price, 0) * travelerCount, currency: "USD",
        confirmation: flight.confirmedCode || flight.confirmation || "",
      } : {},
      hotel: hotel ? {
        name: hotel.name || "Hotel", pricePerNight: hotelRate,
        nights, total: Math.round(hotelRate * nights * 100) / 100, currency: "USD",
        lat: hotel.lat, lng: hotel.lng, neighborhood: hotel.neighborhood || "",
        roomType: hotel.type || hotel.roomType || "Room", rating: hotel.rating,
        amenities: Array.isArray(hotel.amenities) ? hotel.amenities : [],
        checkIn: dateFrom, checkOut: dateTo,
        confirmation: hotel.confirmedCode || hotel.confirmation || "",
      } : {},
      car: car ? {
        company: car.company || car.provider || "Car rental", model: car.model || car.name || "",
        type: car.carType || car.type || "Compact", transmission: car.transmission || "Automatic",
        pricePerDay: carRate, days: tripLen, total: Math.round(carRate * tripLen * 100) / 100, currency: "USD",
        pickup: car.pickupLocation || car.pickup || "", pickupDate: dateFrom, returnDate: dateTo,
        lat: car.lat, lng: car.lng,
        confirmation: car.confirmedCode || car.confirmation || "",
      } : {},
      attractions: attSel,
    };
    const _mins = (t) => { try { const [h, m] = String(t).split(":").map(Number); return h * 60 + m; } catch (_) { return null; } };
    const days = [];
    if (S.itinerary && Array.isArray(S.itinerary.days)) {
      S.itinerary.days.forEach((d, di) => {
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
      origin: (S.profile && S.profile.origin) || "",
      destination: dest ? (dest.name || "") : "",
      dateFrom, dateTo,
      travelers: { adults, children },
      currency: "USD",
      budget: {
        total, currency: "USD",
        city_tax: Math.max(0, _num(S.budget && S.budget.cityTax, 0)),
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
      preferences: S.prefs ? JSON.parse(JSON.stringify(S.prefs)) : {},
      weatherSnapshot: {},
      legacySnapshot: snap,
      createdAt: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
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
    return true;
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
