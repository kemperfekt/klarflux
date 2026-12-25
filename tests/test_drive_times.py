"""Presence by drive time from the home place (#276). Synthetic places only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

import pytest

from klarflux.drive_times import (
    NOTICE_HOME_NOT_FOUND,
    NOTICE_NO_KEY,
    NOTICE_STOPPED,
    NOTICE_WAITING,
    Nearby,
    look_up,
    presence_limit,
    run_step,
    stored_nearby,
    too_far,
)
from klarflux.exclusions import location_conflict, place_key, workplaces
from klarflux.fetching import FetchError
from klarflux.models import CheckResult, DriveTime, LookupResult, NoGo
from klarflux.must_have_facts import Facts, WorkMode, compare
from klarflux.route_service import (
    GEOCODE_URL,
    ROUTE_URL,
    RouteService,
    ServiceRefused,
    service_from_env,
)
from klarflux.storage import InMemoryStorage
from tests.factories import posting

DAY = date(2026, 12, 12)
HOME = "Musterstadt"
HOME_AT = (48.0, 8.0)
# About 0.009 degrees of latitude per km.
NEAR_AT = (48.3, 8.0)  # about 33 km
FAR_AT = (50.0, 8.0)  # about 222 km: more than 75 minutes even at 130 km/h


def presence(**overrides: Any) -> NoGo:
    values: dict[str, Any] = {
        "no_go_id": "presence",
        "type": "presence",
        "values": (HOME, "Nachbardorf"),
        "exception": "Beispielburg",
        "limit": 1,
        "drive_minutes": 75,
        "statement": "Synthetic no-go.",
        "status": "active",
        "added_on": DAY,
        "changed_on": DAY,
    }
    return NoGo.model_validate(values | overrides)


def row(place: str, at: tuple[float, float] | None, minutes: int | None = None, **kw: Any) -> Any:
    values: dict[str, Any] = {
        "place": place_key(place),
        "origin": place_key(HOME),
        "looked_up_on": DAY,
        "result": LookupResult.FOUND if at else LookupResult.NOT_FOUND,
        "latitude": at[0] if at else None,
        "longitude": at[1] if at else None,
        "minutes": minutes,
    }
    return DriveTime.model_validate(values | kw)


def nearby(*rows: DriveTime) -> Nearby:
    limit = presence_limit([presence()])
    assert limit is not None
    return Nearby(limit, [row(HOME, HOME_AT, 0), *rows])


class FakeService(RouteService):
    """Answers from a dict of places; counts the calls."""

    def __init__(self, places: dict[str, tuple[float, float]], minutes: int | None = 40) -> None:
        self.places = places
        self.route_minutes = minutes
        self.located: list[str] = []
        self.routed = 0
        self.fail: Exception | None = None

    def locate(self, place: str) -> tuple[float, float] | None:
        if self.fail:
            raise self.fail
        self.located.append(place)
        return self.places.get(place)

    def minutes(self, start: tuple[float, float], end: tuple[float, float]) -> int | None:
        self.routed += 1
        return self.route_minutes


# Models and keys


def test_drive_minutes_only_for_presence() -> None:
    with pytest.raises(ValueError, match="drive time"):
        presence(type="travel", exception=None, drive_minutes=60)
    assert presence(drive_minutes=None).drive_minutes is None


def test_found_place_needs_coordinates() -> None:
    with pytest.raises(ValueError):
        row("Fernstadt", None, 30)
    with pytest.raises(ValueError):
        row("Fernstadt", NEAR_AT, result=LookupResult.NOT_FOUND)


def test_place_key_ignores_marker_case_and_spaces() -> None:
    assert place_key("Fernstadt,  Land (Hybrid)") == place_key("fernstadt, land")
    assert place_key(" Fernstadt ") == "fernstadt"


def test_presence_limit_uses_first_place_as_home() -> None:
    limit = presence_limit([presence()])
    assert limit is not None
    assert (limit.home, limit.minutes) == (HOME, 75)
    assert "Beispielburg" in limit.known
    assert presence_limit([presence(drive_minutes=None)]) is None


def test_too_far_uses_straight_line_at_highway_speed() -> None:
    assert too_far(HOME_AT, FAR_AT, 75)
    assert not too_far(HOME_AT, NEAR_AT, 75)


# Answers from stored drive times


def test_nearby_answers_within_beyond_and_unknown() -> None:
    answer = nearby(
        row("Nahstadt", NEAR_AT, 50),
        row("Bergstadt", NEAR_AT, 90),
        row("Fernstadt", FAR_AT),
        row("Nirgendwo", None),
    )
    assert answer("Nahstadt (Hybrid)") is True
    assert answer("Bergstadt") is False
    assert answer("Fernstadt") is False
    assert answer("Nirgendwo") is None
    assert answer("Unbekannt") is None


def test_latest_row_counts_and_other_origin_is_ignored() -> None:
    old = row("Nahstadt", NEAR_AT, 90, looked_up_on=DAY - timedelta(days=1))
    other = row("Bergstadt", NEAR_AT, 10, origin="anderswo")
    answer = nearby(old, row("Nahstadt", NEAR_AT, 50), other)
    assert answer("Nahstadt") is True
    assert answer("Bergstadt") is None


def facts(place: str, mode: WorkMode = WorkMode.HYBRID) -> Facts:
    return Facts(id=1, work_mode=mode, workplace=place)


def test_compare_with_drive_times() -> None:
    answer = nearby(row("Nahstadt", NEAR_AT, 50), row("Fernstadt", FAR_AT))
    item = posting()
    within = compare(facts("Nahstadt"), [presence()], item, answer)
    beyond = compare(facts("Fernstadt"), [presence()], item, answer)
    unknown = compare(facts("Unbekannt"), [presence()], item, answer)
    home = compare(facts("Nachbardorf"), [presence()], item, answer)
    assert within.result is CheckResult.CLEAR
    assert beyond.result is CheckResult.CONFLICT
    assert beyond.reason == "hybrid more than 75 minutes by car from home."
    assert unknown.result is CheckResult.UNCLEAR
    assert home.result is CheckResult.CLEAR


def test_compare_falls_back_to_listing_location() -> None:
    answer = nearby(row("Nahstadt", NEAR_AT, 50))
    item = posting(location="Nahstadt (Vor Ort)")
    found = compare(facts("Nahstadt Zentrum"), [presence()], item, answer)
    assert found.result is CheckResult.CLEAR


def test_without_drive_minutes_places_list_applies() -> None:
    answer = nearby(row("Nahstadt", NEAR_AT, 50))
    found = compare(facts("Nahstadt"), [presence(drive_minutes=None)], posting(), answer)
    assert found.result is CheckResult.CONFLICT
    assert found.reason == "hybrid outside the home region."


def test_exception_place_keeps_office_day_limit() -> None:
    answer = nearby(row("Beispielburg", NEAR_AT, 20))
    found = compare(facts("Beispielburg", WorkMode.ON_SITE), [presence()], posting(), answer)
    assert found.result is CheckResult.CONFLICT


def test_location_exclusion_uses_drive_times() -> None:
    answer = nearby(row("Nahstadt", NEAR_AT, 50), row("Fernstadt", FAR_AT))
    near = posting(location="Nahstadt, Land")
    far = posting(location="Fernstadt, Land")
    unknown = posting(location="Unbekannt")
    assert location_conflict(near, [presence()], nearby=answer) is None
    assert location_conflict(far, [presence()], nearby=answer) is not None
    assert location_conflict(unknown, [presence()], nearby=answer) is None
    assert location_conflict(near, [presence()]) is not None


# Lookups


def test_workplaces_skip_remote_and_areas_and_repeat() -> None:
    found = workplaces(
        [
            posting(posting_key="a", location="Nahstadt (Hybrid)", found_on=DAY),
            posting(posting_key="b", location="nahstadt", found_on=DAY - timedelta(days=1)),
            posting(posting_key="c", location="Fernstadt (Remote)"),
            posting(posting_key="d", location="Deutschland"),
            posting(posting_key="e", location=None),
        ]
    )
    assert found == ["Nahstadt"]


def test_look_up_routes_near_places_only() -> None:
    service = FakeService({HOME: HOME_AT, "Nahstadt": NEAR_AT, "Fernstadt": FAR_AT})
    limit = presence_limit([presence()])
    assert limit is not None
    answer = Nearby(limit, [])
    step, new = look_up(service, answer, ["Nahstadt", "Fernstadt", "Nirgendwo"], DAY, 10)
    assert service.located == [HOME, "Nahstadt", "Fernstadt", "Nirgendwo"]
    assert service.routed == 1
    assert (step.looked_up, step.routed, step.not_found) == (3, 1, 1)
    assert [(r.place, r.minutes) for r in new] == [
        ("musterstadt", 0),
        ("nahstadt", 40),
        ("fernstadt", None),
        ("nirgendwo", None),
    ]
    assert answer("Nahstadt") is True
    assert answer("Fernstadt") is False


def test_look_up_skips_settled_and_known_places() -> None:
    service = FakeService({"Nahstadt": NEAR_AT})
    answer = nearby(
        row("Nahstadt", NEAR_AT, 50),
        row("Nirgendwo", None, looked_up_on=DAY - timedelta(days=5)),
    )
    _step, new = look_up(
        service, answer, ["Nahstadt", "Nirgendwo", "Nachbardorf", "Beispielburg"], DAY, 10
    )
    assert service.located == []
    assert new == []


def test_not_found_is_tried_again_after_30_days() -> None:
    service = FakeService({"Nirgendwo": NEAR_AT})
    answer = nearby(row("Nirgendwo", None, looked_up_on=DAY - timedelta(days=30)))
    look_up(service, answer, ["Nirgendwo"], DAY, 10)
    assert service.located == ["Nirgendwo"]


def test_coordinates_are_reused_after_home_change() -> None:
    service = FakeService({HOME: HOME_AT})
    limit = presence_limit([presence()])
    assert limit is not None
    stored = [row("Nahstadt", NEAR_AT, 10, origin="altes zuhause")]
    _, new = look_up(service, Nearby(limit, stored), ["Nahstadt"], DAY, 10, stored)
    assert service.located == [HOME]
    assert new[-1].minutes == 40


def test_look_up_stops_at_cap() -> None:
    service = FakeService({"A": NEAR_AT, "B": NEAR_AT, "C": NEAR_AT})
    step, _new = look_up(service, nearby(), ["A", "B", "C"], DAY, 2)
    assert step.looked_up == 2
    assert step.waiting == 1
    assert step.notices == [NOTICE_WAITING]


def test_home_not_found_stops() -> None:
    limit = presence_limit([presence()])
    assert limit is not None
    step, new = look_up(FakeService({}), Nearby(limit, []), ["A"], DAY, 10)
    assert step.notices == [NOTICE_HOME_NOT_FOUND]
    assert new == []


def test_refused_service_stops_and_failure_stores_nothing() -> None:
    refused = FakeService({})
    refused.fail = ServiceRefused()
    step, _ = look_up(refused, nearby(), ["A", "B"], DAY, 10)
    assert step.errors == {"drive-time-refused": 1}
    assert step.notices == [NOTICE_STOPPED]
    failing = FakeService({})
    failing.fail = FetchError("request failed", 500)
    step, new = look_up(failing, nearby(), ["A", "B"], DAY, 10)
    assert step.errors == {"drive-time-failed-500": 2}
    assert new == []


# Step


def test_step_without_limit_does_nothing() -> None:
    store = InMemoryStorage(no_gos=[presence(drive_minutes=None)])
    step = run_step(store, DAY, {}, FakeService({}))
    assert (step.looked_up, step.notices) == (0, [])


def test_step_without_key_shows_notice() -> None:
    store = InMemoryStorage(no_gos=[presence()])
    assert run_step(store, DAY, {}).notices == [NOTICE_NO_KEY]


def test_step_stores_rows() -> None:
    store = InMemoryStorage(no_gos=[presence()], postings=[posting(location="Nahstadt")])
    service = FakeService({HOME: HOME_AT, "Nahstadt": NEAR_AT})
    step = run_step(store, DAY, {"KLARFLUX_DRIVE_TIME_MAX_LOOKUPS": "5"}, service)
    assert step.looked_up == 1
    assert [r.place for r in store.drive_times()] == ["musterstadt", "nahstadt"]


# Route service


class FakeFetcher:
    def __init__(self, answers: dict[str, object]) -> None:
        self.answers = answers
        self.urls: list[str] = []

    def get(self, url: str) -> bytes:
        self.urls.append(url)
        base = url.split("?", 1)[0]
        answer = self.answers[base]
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer).encode()


def test_route_service_parses_answers() -> None:
    fetcher = FakeFetcher(
        {
            GEOCODE_URL: {"features": [{"geometry": {"coordinates": [8.0, 48.3]}}]},
            ROUTE_URL: {"features": [{"properties": {"summary": {"duration": 2970.0}}}]},
        }
    )
    service = RouteService(fetcher)
    assert service.locate("Nahstadt") == (48.3, 8.0)
    assert service.minutes(HOME_AT, NEAR_AT) == 50
    assert "start=8.0%2C48.0" in fetcher.urls[1]


def test_route_service_not_found_and_refused() -> None:
    fetcher = FakeFetcher({GEOCODE_URL: {"features": []}, ROUTE_URL: FetchError("x", 404)})
    service = RouteService(fetcher)
    assert service.locate("Nirgendwo") is None
    assert service.minutes(HOME_AT, NEAR_AT) is None
    service = RouteService(FakeFetcher({GEOCODE_URL: FetchError("x", 429)}))
    with pytest.raises(ServiceRefused):
        service.locate("Nahstadt")


def test_client_accepts_geojson_and_sends_key_as_header() -> None:
    service = service_from_env({"KLARFLUX_ORS_API_KEY": "test-key"})
    assert service is not None
    headers = service.fetcher.headers  # type: ignore[attr-defined]
    assert "application/geo+json" in headers["Accept"]
    assert headers["Authorization"] == "test-key"


# Separate limits for on-site and hybrid work (spec Finding postings, behaviour 8; #308)


def test_on_site_limit_needs_the_hybrid_limit() -> None:
    with pytest.raises(ValueError, match="on-site drive time"):
        presence(drive_minutes=None, drive_minutes_on_site=30)


def test_on_site_and_hybrid_postings_have_their_own_limit() -> None:
    no_go = presence(drive_minutes=75, drive_minutes_on_site=30)
    limit = presence_limit([no_go])
    assert limit is not None
    answer = Nearby(limit, [row(HOME, HOME_AT, 0), row("Nahstadt", NEAR_AT, 50)])
    hybrid = compare(facts("Nahstadt"), [no_go], posting(), answer)
    on_site = compare(facts("Nahstadt", WorkMode.ON_SITE), [no_go], posting(), answer)
    assert hybrid.result is CheckResult.CLEAR
    assert on_site.result is CheckResult.CONFLICT
    assert on_site.reason == "on-site more than 30 minutes by car from home."


def test_without_an_on_site_limit_on_site_uses_the_hybrid_limit() -> None:
    answer = nearby(row("Nahstadt", NEAR_AT, 50))
    found = compare(facts("Nahstadt", WorkMode.ON_SITE), [presence()], posting(), answer)
    assert found.result is CheckResult.CLEAR


def test_the_listing_marker_picks_the_limit() -> None:
    no_go = presence(drive_minutes=75, drive_minutes_on_site=30)
    limit = presence_limit([no_go])
    assert limit is not None
    answer = Nearby(limit, [row(HOME, HOME_AT, 0), row("Nahstadt", NEAR_AT, 50)])
    on_site = posting(location="Nahstadt (Vor Ort)")
    hybrid = posting(location="Nahstadt (Hybrid)")
    assert location_conflict(on_site, [no_go], nearby=answer) is not None
    assert location_conflict(hybrid, [no_go], nearby=answer) is None


def test_lookups_route_up_to_the_longer_limit() -> None:
    """A place beyond the shorter but within the longer limit is still routed."""
    service = FakeService({HOME: HOME_AT, "Nahstadt": NEAR_AT})
    limit = presence_limit([presence(drive_minutes=10, drive_minutes_on_site=60)])
    assert limit is not None
    assert limit.widest == 60
    answer = Nearby(limit, [])
    step, _ = look_up(service, answer, ["Nahstadt"], DAY, 10)
    assert step.routed == 1
    assert answer("Nahstadt") is False
    assert answer("Nahstadt", 60) is True


def test_unreadable_drive_times_make_a_place_unknown_not_a_conflict() -> None:
    class Unreadable(InMemoryStorage):
        def drive_times(self) -> list[DriveTime]:
            raise RuntimeError("synthetic")

    no_go = presence()
    near = stored_nearby(Unreadable(), [no_go])
    found = compare(facts("Fernstadt"), [no_go], posting(), near)
    assert found.result is CheckResult.UNCLEAR
