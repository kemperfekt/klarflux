# ADR-0034: Presence by drive time with openrouteservice

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

The `presence` no-go (ADR-0032) compares a workplace with a hand-maintained list of places of the home region. Since #264, a listing that names only a place counts as presence there, so every nearby place missing from the list sorts a fitting posting out. On 2026-12-12 a posting in a town about an hour from home was sorted out for this reason. Keeping a list of every acceptable town is not feasible for the candidate. What matters to the candidate is the commute, and in hilly regions straight-line distance and drive time differ widely.

## Decision

1. **Drive time by car, from the home place.** The `presence` no-go gets an optional column `drive_minutes`; the first place of its `values` is the home place. A workplace within the limit counts as home region; beyond it, presence there conflicts. The candidate chose drive time over straight-line distance on 2026-12-12.
2. **Hosted openrouteservice API.** Geocoding (Pelias) and routing (driving-car) come from the hosted openrouteservice API of HeiGIT at `api.heigit.org`, free standard plan with an API key in the GitHub secret `KLARFLUX_ORS_API_KEY`. The key goes in a header that is never carried over to a redirect.
3. **Lookups in a step, comparison from stored results.** A run step looks up the places named by listings and stores coordinates and drive time per place in the system tab `drive_times` (P4). The must-have check and the shortlist read stored results only and never call the network. A place is looked up once, at most `KLARFLUX_DRIVE_TIME_MAX_LOOKUPS` (default 100) per run; a place whose straight-line distance rules out the limit even at 130 km/h is not routed.
4. **Unknown never excludes.** A place not looked up yet, not found or not routable is `unclear` (P9). Without the key or without `drive_minutes`, the place list applies as before.
5. **No personal data leaves for more than the lookup.** Only place names from listings and the home place are sent to the service; no posting content, no candidate data. Home place and limit live in the sheet only (ADR-0011); logs show counts only (P8).

## Alternatives considered

- **Straight-line distance with OpenStreetMap Nominatim** — no key, but the public instance allows one request per second and bulk use only with caching, and straight-line distance misjudges valleys and mountain roads. Rejected by the candidate in favour of drive time.
- **Google Maps Platform** — accurate, but needs a billing account with a credit card and per-request pricing beyond a free monthly allowance; cost risk for a personal tool (ADR-0007).
- **A bundled gazetteer with straight-line distance** — no external service at run time, but needs a data download and maintenance in the repository and still no drive time.
- **Extending the place list by hand** — the status quo; does not scale.

## Consequences

- A new external service and secret; if the service is down or the quota is used up, places stay `unclear` and postings stay listed, and the next run tries again.
- The free plan allows 2,000 routes and 3,000 geocodings a day; with the cache, a daily run needs a few dozen requests after the first runs.
- The `no_gos` tab gets one more column; the candidate's formula for the tab has to fill it.
- Public transport times are not covered.
