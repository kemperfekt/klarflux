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


class InvalidAnswer(Exception):
    """The answer has an unexpected form; nothing may be stored from it."""


def _same_place(first: tuple[float, float], second: tuple[float, float]) -> bool:
    """Less than about 100 metres apart."""
    return all(abs(a - b) < 0.001 for a, b in zip(first, second, strict=True))


class RouteService:
    """Geocoding and routing with the hosted openrouteservice API."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher

    def _get(self, url: str) -> object | None:
        try:
            answer: object = json.loads(self.fetcher.get(url))
            return answer
        except ValueError:
            raise InvalidAnswer from None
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
        try:
            lon, lat = features[0]["geometry"]["coordinates"][:2]
            return (float(lat), float(lon))
        except (KeyError, IndexError, TypeError, ValueError):
            raise InvalidAnswer from None

    def minutes(self, start: tuple[float, float], end: tuple[float, float]) -> int | None:
        """Drive time by car in whole minutes, or None if there is no route."""
        query = urlencode({"start": f"{start[1]},{start[0]}", "end": f"{end[1]},{end[0]}"})
        answer = self._get(f"{ROUTE_URL}?{query}")
        features = answer.get("features") if isinstance(answer, dict) else None
        if not features:
            return None
        try:
            duration = features[0]["properties"]["summary"].get("duration")
            if duration is None and _same_place(start, end):
                return 0  # the service leaves out a duration of zero
            return round(float(duration) / 60)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError):
            raise InvalidAnswer from None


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
