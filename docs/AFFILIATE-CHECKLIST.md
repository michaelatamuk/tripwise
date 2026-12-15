# Booking handoff and affiliate checklist

TripWise's **Book with provider** links open the provider's own website with the
trip's dates, guests and route prefilled. TripWise never shows a card form and
never receives or stores payment-card data.

## Before enabling partner tags

- [ ] Read and follow each provider's affiliate/partner terms (Booking.com,
      Google Flights, Booking.com Cars) and confirm deep-link rules for your account.
- [ ] Put real partner IDs only in Settings → Booking partner tags
      (`affiliate_hotel_tag`, `affiliate_flight_tag`, `affiliate_car_tag`) or the
      matching environment variables; leave blank to use plain provider links.
- [ ] Keep the commission disclosure visible wherever partner links appear
      ("TripWise may earn a commission if you book through this partner link").
- [ ] Update the Privacy Policy / affiliate disclosure page before hosted launch:
      what is logged (trip id, link type, provider, search parameters, time) and
      what is never collected (card numbers, CVV, bank details, provider passwords).
- [ ] Confirm local audit rows can be included in backup/export and deleted with the
      trip (they are stored in `booking_handoffs` and cascade on trip delete).
- [ ] Review that no prices shown by TripWise are presented as live provider prices
      unless they came from a configured live price provider; provider pages remain
      the source of truth for final price, availability and cancellation terms.
- [ ] Hosted deployments: add the affiliate disclosure to Terms of Service and
      check local consumer/travel-advertising rules for the countries you serve.

## What the local audit log stores

`booking_handoffs` stores only: id, trip id, kind (`hotel`/`flight`/`car`),
provider name, target URL, search parameters (dates, guests, route, room count,
currency, partner tag if configured) and timestamp. No card or payment fields are
accepted by the endpoint or written to the database.
