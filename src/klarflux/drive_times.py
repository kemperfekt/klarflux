"""Drive times from the home place to workplaces (#276, ADR-0034, #308).

The ``presence`` no-go can name the longest drive time by car from the home
place, the first place of its ``values``, and a separate one for on-site work.
The step looks up workplaces with ``klarflux.route_service`` and stores the
result per place in the system tab ``drive_times`` (P4); the comparison reads
stored results only. A place is looked up once, one not found again after
``RETRY_NOT_FOUND_DAYS``; a failed request stores nothing. A place whose
straight line already rules out the longer limit is not routed. A place that is
not known never excludes (P9). Logs carry counts only (P8).
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from klarflux import settings
from klarflux.exclusions import place_key, workplaces
from klarflux.fetching import FetchError
from klarflux.models import DriveTime, LookupResult, NoGo, NoGoType
from klarflux.route_service import InvalidAnswer, RouteService, ServiceRefused, service_from_env
from klarflux.rules import contains
from klarflux.storage import Storage

RETRY_NOT_FOUND_DAYS = 30
FASTEST_KM_PER_MINUTE = 130 / 60
"""130 km/h: no drive is faster than the straight line at this speed."""
EARTH_RADIUS_KM = 6371.0

NOTICE_NO_KEY = (
    "Drive times not looked up: the presence no-go names a drive time, "
    "but the secret KLARFLUX_ORS_API_KEY is not set."
)
NOTICE_HOME_NOT_FOUND = "Drive times not looked up: the home place was not found."
NOTICE_STOPPED = "Drive time lookups stopped: the service refused the requests."
NOTICE_WAITING = "Places are waiting for a drive time lookup; the next run continues."


def km(first: tuple[float, float], second: tuple[float, float]) -> float:
    """Straight-line distance in km between two (latitude, longitude) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*first, *second))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def too_far(home: tuple[float, float], place: tuple[float, float], limit: int) -> bool:
    """True when even the straight line takes longer than ``limit`` minutes by car."""
    return km(home, place) / FASTEST_KM_PER_MINUTE > limit


@dataclass(frozen=True)
class Limit:
    home: str
    minutes: int
    """Hybrid limit, and on-site limit unless ``on_site`` sets its own (#308)."""
    known: tuple[str, ...]
    """Places named in the no-go: never looked up."""
    on_site: int | None = None

    @property
    def widest(self) -> int:
        return max(self.minutes, self.on_site or self.minutes)


def presence_limit(no_gos: Iterable[NoGo]) -> Limit | None:
    """The drive time limit of the first ``presence`` no-go that names one."""
    for no_go in no_gos:
        if no_go.type is NoGoType.PRESENCE and no_go.drive_minutes and no_go.values:
            known = no_go.values + ((no_go.exception,) if no_go.exception else ())
            return Limit(no_go.values[0], no_go.drive_minutes, known, no_go.drive_minutes_on_site)
    return None


def _coordinates(row: DriveTime) -> tuple[float, float] | None:
    if row.latitude is None or row.longitude is None:
        return None
    return (row.latitude, row.longitude)


class Nearby:
    """Answers from stored drive times whether a place lies within the limit (#276)."""

    def __init__(self, limit: Limit, rows: Iterable[DriveTime]) -> None:
        self.limit = limit
        self.origin = place_key(limit.home)
        self.rows: dict[str, DriveTime] = {}
        for row in rows:
            if row.origin == self.origin:
                current = self.rows.get(row.place)
                if current is None or row.looked_up_on >= current.looked_up_on:
                    self.rows[row.place] = row

    @property
    def home(self) -> tuple[float, float] | None:
        row = self.rows.get(self.origin)
        return _coordinates(row) if row else None

    def __call__(self, place: str, minutes: int | None = None) -> bool | None:
        limit = minutes or self.limit.minutes
        key = place_key(place)
        row = self.rows.get(key) or self.rows.get(key.split(",", 1)[0].strip())
        if row is None or row.result is not LookupResult.FOUND:
            return None
        if row.minutes is not None:
            return row.minutes <= limit
        home, there = self.home, _coordinates(row)
        if home and there and too_far(home, there, limit):
            return False
        return None

    def settled(self, place: str, today: date) -> bool:
        """Whether a place needs no lookup today."""
        row = self.rows.get(place_key(place))
        if row is None:
            return False
        if row.result is not LookupResult.FOUND:
            return today - row.looked_up_on < timedelta(days=RETRY_NOT_FOUND_DAYS)
        return self(place, self.limit.widest) is not None


def nearby_for(no_gos: Sequence[NoGo], rows: Iterable[DriveTime]) -> Nearby | None:
    """The answer for the comparison, or None when no drive time limit is set."""
    limit = presence_limit(no_gos)
    return Nearby(limit, rows) if limit else None


def stored_nearby(storage: Storage, no_gos: Sequence[NoGo]) -> Nearby | None:
    """Like ``nearby_for`` with the stored drive times.

    If they cannot be read, every place is unknown. ``None`` would mean that no
    limit is set, and a place outside the home region would count as a conflict.
    """
    if presence_limit(no_gos) is None:
        return None
    try:
        rows = storage.drive_times()
    except Exception:
        rows = []
    return nearby_for(no_gos, rows)


@dataclass
class DriveTimeStep:
    """Outcome of the drive time step: technical figures and notices only (P8)."""

    looked_up: int = 0
    routed: int = 0
    not_found: int = 0
    waiting: int = 0
    notices: list[str] = field(default_factory=list)
    errors: Counter[str] = field(default_factory=Counter)


@dataclass
class _Lookup:
    service: RouteService
    nearby: Nearby
    today: date
    step: DriveTimeStep
    coordinates: dict[str, tuple[float, float]]
    new: list[DriveTime] = field(default_factory=list)

    def row(
        self, place: str, there: tuple[float, float] | None, minutes: int | None = None
    ) -> DriveTime:
        result = LookupResult.FOUND if there else LookupResult.NOT_FOUND
        row = DriveTime(
            place=place_key(place),
            origin=self.nearby.origin,
            looked_up_on=self.today,
            result=result,
            latitude=there[0] if there else None,
            longitude=there[1] if there else None,
            minutes=minutes,
        )
        self.new.append(row)
        self.nearby.rows[row.place] = row
        return row

    def place(self, place: str, home: tuple[float, float]) -> None:
        there = self.coordinates.get(place_key(place)) or self.service.locate(place)
        self.step.looked_up += 1
        if there is None:
            self.step.not_found += 1
            self.row(place, None)
            return
        if too_far(home, there, self.nearby.limit.widest):
            self.row(place, there)
            return
        minutes = self.service.minutes(home, there)
        self.step.routed += 1
        if minutes is None:
            self.step.not_found += 1
            self.row(place, None)
        else:
            self.row(place, there, minutes)


def look_up(
    service: RouteService,
    nearby: Nearby,
    places: Sequence[str],
    today: date,
    max_lookups: int,
    stored: Iterable[DriveTime] = (),
) -> tuple[DriveTimeStep, list[DriveTime]]:
    """Look up the home place and then up to ``max_lookups`` places not settled yet."""
    step = DriveTimeStep()
    coordinates = {
        r.place: there for r in stored if (there := _coordinates(r)) and r.origin != nearby.origin
    }
    lookup = _Lookup(service, nearby, today, step, coordinates)
    limit = nearby.limit
    todo = [
        p
        for p in places
        if not any(contains(p, known) for known in limit.known) and not nearby.settled(p, today)
    ]
    try:
        home = nearby.home
        if home is None:
            home = service.locate(limit.home)
            if home is None:
                step.notices.append(NOTICE_HOME_NOT_FOUND)
                return step, lookup.new
            lookup.row(limit.home, home, 0)
        for number, place in enumerate(todo):
            if number == max_lookups:
                step.waiting = len(todo) - number
                step.notices.append(NOTICE_WAITING)
                break
            try:
                lookup.place(place, home)
            except FetchError as error:
                step.errors[f"drive-time-failed-{error.status or 'network'}"] += 1
            except InvalidAnswer:
                step.errors["drive-time-invalid-answer"] += 1
    except ServiceRefused:
        step.errors["drive-time-refused"] += 1
        step.notices.append(NOTICE_STOPPED)
    except InvalidAnswer:
        step.errors["drive-time-invalid-answer"] += 1
    except FetchError as error:
        step.errors[f"drive-time-failed-{error.status or 'network'}"] += 1
    return step, lookup.new


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    service: RouteService | None = None,
) -> DriveTimeStep:
    """Look up drive times for new workplaces; never fails the run."""
    try:
        no_gos = storage.active_no_gos()
        limit = presence_limit(no_gos)
        if limit is None:
            return DriveTimeStep()
        stored = storage.drive_times()
        postings = storage.all_postings()
    except Exception:
        step = DriveTimeStep()
        step.errors["drive-time-unreadable"] += 1
        return step
    service = service or service_from_env(env)
    if service is None:
        step = DriveTimeStep()
        step.notices.append(NOTICE_NO_KEY)
        return step
    nearby = Nearby(limit, stored)
    max_lookups = max(0, settings.value(env, settings.DRIVE_TIME_MAX_LOOKUPS))
    step, new = look_up(service, nearby, workplaces(postings), today, max_lookups, stored)
    try:
        storage.append_drive_times(new)
    except Exception:
        step.errors["drive-time-unwritable"] += 1
    return step
