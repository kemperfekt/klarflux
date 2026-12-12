"""Geocoding and routing with the hosted openrouteservice API (#276, ADR-0034).

Requests go to ``api.heigit.org`` with the API key in a header that is never
carried over to a redirect. Answers are parsed in code; nothing from them is
logged (P8).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from urllib.parse import urlencode

from klarflux.fetching import Deadline, Fetcher, FetchError, UrlFetcher

API_KEY = "KLARFLUX_ORS_API_KEY"
GEOCODE_URL = "https://api.heigit.org/pelias/v1/search"
ROUTE_URL = "https://api.heigit.org/openrouteservice/v2/directions/driving-car"
PLACE_LAYERS = "locality,localadmin,borough,county"
REQUEST_DELAY_SECONDS = 1.6
"""Keeps well below the per-minute limits of the free plan."""
QUOTA_STATUSES = frozenset({401, 403, 429})
ACCEPT = "application/json, application/geo+json"
"""Routing by GET answers in GeoJSON; a plain JSON Accept header is refused (406)."""


class ServiceRefused(Exception):
    """The service refused a request: key, quota or rate limit."""


class RouteService:
    """Geocoding and routing with the hosted openrouteservice API."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher

    def _get(self, url: str) -> object | None:
        try:
            answer: object = json.loads(self.fetcher.get(url))
            return answer
        except FetchError as error:
            if error.status in QUOTA_STATUSES:
                raise ServiceRefused from None
            if error.status == 404:
                return None
            raise

    def locate(self, place: str) -> tuple[float, float] | None:
        """(latitude, longitude) of a town or district, or None if not found."""
        query = urlencode({"text": place, "size": 1, "layers": PLACE_LAYERS})
        answer = self._get(f"{GEOCODE_URL}?{query}")
        features = answer.get("features") if isinstance(answer, dict) else None
        if not features:
            return None
        lon, lat = features[0]["geometry"]["coordinates"][:2]
        return (float(lat), float(lon))

    def minutes(self, start: tuple[float, float], end: tuple[float, float]) -> int | None:
        """Drive time by car in whole minutes, or None if there is no route."""
        query = urlencode({"start": f"{start[1]},{start[0]}", "end": f"{end[1]},{end[0]}"})
        answer = self._get(f"{ROUTE_URL}?{query}")
        features = answer.get("features") if isinstance(answer, dict) else None
        if not features:
            return None
        summary = features[0].get("properties", {}).get("summary", {})
        return round(float(summary.get("duration", 0)) / 60)


def service_from_env(env: Mapping[str, str]) -> RouteService | None:
    key = env.get(API_KEY, "").strip()
    if not key:
        return None
    fetcher = UrlFetcher(
        delay_seconds=REQUEST_DELAY_SECONDS,
        headers={"Authorization": key, "Accept": ACCEPT},
        deadline=Deadline(),
    )
    return RouteService(fetcher)
