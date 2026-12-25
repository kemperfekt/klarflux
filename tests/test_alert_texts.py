"""Posting texts for alert postings from the employer's public job board (#216).

Synthetic employers and boards only (ADR-0011).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

import pytest

from klarflux.alert_lookup import employer_and_title, normalised_title, slugs
from klarflux.alert_texts import AlertTextStep, run_step
from klarflux.fetching import FetchError
from klarflux.google_drive import Document
from klarflux.models import (
    LOOK_UP_AGAIN_BEFORE,
    AlertLookup,
    CheckResult,
    LookupResult,
    MustHaveCheck,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
)
from klarflux.run_steps import STEPS
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.title_triage import TRIAGE_SINCE
from tests.factories import posting, source
from tests.fake_model import FakeModel, answer_all
from tests.test_must_have import NO_GOS, reply_with

TODAY = date(2026, 12, 12)
GREENHOUSE = "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true"
ENV = {"KLARFLUX_ROLE_PROFILE_ID": "synthetic-profile", "KLARFLUX_MUST_HAVE_SINCE": "2026-12-01"}
TEXT = "Synthetic board text: travel to customers most of the week."


class FakeFetcher:
    def __init__(self, responses: dict[str, bytes | FetchError]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        response = self.responses.get(url, FetchError("not found", 404))
        if isinstance(response, FetchError):
            raise response
        return response


def board(slug: str, *titles: str) -> dict[str, bytes | FetchError]:
    jobs = [
        {
            "absolute_url": f"https://boards.greenhouse.io/{slug}/jobs/{number}",
            "title": title,
            "location": {"name": "Musterstadt"},
            "content": f"&lt;p&gt;{TEXT} {number}&lt;/p&gt;",
            "updated_at": "2026-12-01T09:00:00Z",
        }
        for number, title in enumerate(titles, 1)
    ]
    return {GREENHOUSE.format(slug): json.dumps({"jobs": jobs}).encode()}


def alert_posting(number: int = 1, **overrides: Any) -> Posting:
    values: dict[str, Any] = {
        "posting_key": f"https://www.linkedin.com/jobs/view/{number}",
        "url": f"https://www.linkedin.com/jobs/view/{number}",
        "source_id": "linkedin-alerts",
        "title": "Product Manager (m/w/d)",
        "employer": "Example Analytics GmbH",
        "found_on": TODAY - timedelta(days=2),
    }
    return posting(**(values | overrides))


def fit(key: str, value: RoleFit = RoleFit.UNSURE, on: date = TODAY) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key,
        classified_on=on,
        fit=value,
        reason="Synthetic.",
        model="fake-model",
        profile_version="v1",
    )


def store(*postings: Posting, value: RoleFit = RoleFit.UNSURE) -> InMemoryStorage:
    storage = InMemoryStorage(
        # Alert sources are not in the source register; they come from alerts.PARSERS.
        sources=[source(source_id="example-sitemap", type="career_sitemap", name="Example")],
        no_gos=list(NO_GOS),
    )
    storage.postings.extend(postings)
    yesterday = TODAY - timedelta(days=1)
    storage.role_fits.extend(fit(p.posting_key, value, yesterday) for p in postings)
    return storage


def model_reply(prompt: str) -> str:
    if prompt.startswith("Role profile:"):
        return answer_all("fits")(prompt)
    return str(reply_with(travel_share=80, travel_scope="national")(prompt))


def step(
    storage: InMemoryStorage,
    fetcher: FakeFetcher,
    env: dict[str, str] | None = None,
    model: FakeModel | None = None,
    today: date = TODAY,
) -> AlertTextStep:
    used = model or FakeModel(reply=model_reply)
    return run_step(
        storage,
        today,
        ENV | (env or {}),
        lambda _: Document(text="Synthetic role profile.", version="v1"),
        lambda: used,
        fetcher,
    )


# Board names and titles


@pytest.mark.parametrize(
    ("employer", "expected"),
    [
        ("Example Analytics GmbH", ["exampleanalytics", "example-analytics"]),
        ("Beispiel Software GmbH & Co. KG", ["beispielsoftware", "beispiel-software"]),
        ("Exämple Inc.", ["exaemple"]),
        ("GmbH", []),
        ("", []),
    ],
)
def test_board_names_come_from_the_employer(employer: str, expected: list[str]) -> None:
    assert slugs(employer) == expected


@pytest.mark.parametrize(
    "title",
    [
        "Product Manager (m/w/d)",
        "Product Manager (w/m/d)",
        "Product Manager (all genders)",
        "Product Manager m/w/d",
        "product manager",
        "Product-Manager (f/m/x)",
    ],
)
def test_titles_compare_without_gender_markers(title: str) -> None:
    assert normalised_title(title) == "product manager"


def test_ba_title_names_its_employer() -> None:
    ba = alert_posting(source_id="ba-jobsuche-alerts", title="Example GmbH: Title")
    assert employer_and_title(ba) == ("Example GmbH", "Title")
    linkedin = alert_posting(title="Lead: Data")
    assert employer_and_title(linkedin) == ("Example Analytics GmbH", "Lead: Data")


# Lookups


def test_found_posting_is_recorded_and_its_text_judged() -> None:
    storage = store(alert_posting())
    model = FakeModel(reply=model_reply)
    found = step(storage, FakeFetcher(board("exampleanalytics", "Product Manager")), model=model)
    assert storage.lookups == [
        AlertLookup(
            posting_key=alert_posting().posting_key,
            looked_up_on=TODAY,
            result=LookupResult.FOUND,
            board="greenhouse:exampleanalytics",
            url="https://boards.greenhouse.io/exampleanalytics/jobs/1",
        )
    ]
    assert (found.tried, found.found, found.judged) == (1, 1, 1)
    assert all(TEXT in prompt for prompt in model.prompts)
    assert [r.fit for r in storage.role_fits[1:]] == [RoleFit.FITS]
    [checked] = storage.checks
    assert checked.result is CheckResult.CONFLICT
    assert checked.model == "fake-model"


def test_two_board_postings_with_the_same_title_are_ambiguous() -> None:
    storage = store(alert_posting())
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager", "Product Manager (w/m/d)"))
    found = step(storage, fetcher)
    assert [lookup.result for lookup in storage.lookups] == [LookupResult.AMBIGUOUS]
    assert storage.lookups[0].url is None
    assert (found.found, found.judged, storage.checks) == (0, 0, [])


def test_other_title_is_not_found() -> None:
    storage = store(alert_posting())
    step(storage, FakeFetcher(board("exampleanalytics", "Data Engineer")))
    assert [lookup.result for lookup in storage.lookups] == [LookupResult.NOT_FOUND]


def test_employer_without_board_stays_as_today() -> None:
    storage = store(alert_posting())
    fetcher = FakeFetcher({})
    step(storage, fetcher)
    assert storage.lookups[0].result is LookupResult.NO_BOARD
    assert storage.lookups[0].board is None
    assert len(fetcher.requested) == 10  # two names on five providers
    assert len(storage.role_fits) == 1
    assert storage.checks == []


def test_empty_board_counts_as_no_board_and_hyphen_variant_is_tried() -> None:
    storage = store(alert_posting())
    responses = board("exampleanalytics") | board("example-analytics", "Product Manager")
    step(storage, FakeFetcher(responses))
    assert storage.lookups[0].board == "greenhouse:example-analytics"
    assert storage.lookups[0].result is LookupResult.FOUND


def test_board_is_read_once_per_employer() -> None:
    storage = store(alert_posting(1), alert_posting(2, title="Data Engineer"))
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager", "Data Engineer"))
    step(storage, fetcher)
    assert len(fetcher.requested) == 1
    assert {lookup.result for lookup in storage.lookups} == {LookupResult.FOUND}


def test_posting_already_looked_up_is_not_looked_up_again() -> None:
    storage = store(alert_posting())
    step(storage, FakeFetcher({}), today=LOOK_UP_AGAIN_BEFORE)
    fetcher = FakeFetcher({})
    again = step(storage, fetcher, today=LOOK_UP_AGAIN_BEFORE + timedelta(days=1))
    assert (again.tried, fetcher.requested, len(storage.lookups)) == (0, [], 1)
    with pytest.raises(StorageError):
        storage.append_alert_lookups(storage.lookups)


def test_no_board_from_before_the_new_providers_is_looked_up_once_more() -> None:
    """Personio and Recruitee came later (#308): earlier no_board results get one more try."""
    storage = store(alert_posting())
    step(storage, FakeFetcher({}))
    assert storage.lookups[0].result is LookupResult.NO_BOARD
    later = LOOK_UP_AGAIN_BEFORE
    retried = step(storage, FakeFetcher({}), today=later)
    assert retried.tried == 1
    third = step(storage, FakeFetcher({}), today=later + timedelta(days=1))
    assert third.tried == 0


def test_does_not_fit_and_other_sources_are_not_looked_up() -> None:
    older = alert_posting(found_on=TRIAGE_SINCE - timedelta(days=1))
    unfit = store(older, value=RoleFit.DOES_NOT_FIT)
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    assert step(unfit, fetcher).tried == 0
    sitemap = store(alert_posting(source_id="example-sitemap"))
    assert step(sitemap, fetcher).tried == 0
    assert fetcher.requested == []


def test_a_judgement_from_the_title_alone_does_not_stop_the_lookup() -> None:
    """Since the title triage, only a role fit from text counts (#331)."""
    unfit = store(alert_posting(), value=RoleFit.DOES_NOT_FIT)
    assert step(unfit, FakeFetcher({})).tried == 1


def test_postings_without_role_fit_are_looked_up_except_senior_technical_ones() -> None:
    plain = alert_posting(1)
    senior = alert_posting(2, title="Senior Backend Engineer")
    storage = InMemoryStorage(postings=[plain, senior])
    assert step(storage, FakeFetcher({})).tried == 1
    assert [lookup.posting_key for lookup in storage.lookups] == [plain.posting_key]


def test_alert_postings_are_looked_up_without_a_register_entry() -> None:
    linkedin = alert_posting(1)
    ba = alert_posting(2, source_id="ba-jobsuche-alerts", title="Example GmbH: Title")
    assert step(store(linkedin, ba), FakeFetcher({})).tried == 2


def test_ba_posting_uses_employer_from_title() -> None:
    ba = alert_posting(source_id="ba-jobsuche-alerts", title="Example GmbH: Title", employer="X")
    storage = store(ba)
    step(storage, FakeFetcher(board("example", "Title (m/w/d)")))
    assert storage.lookups[0].result is LookupResult.FOUND


@pytest.mark.parametrize("status", [503, 429, None])
def test_board_that_does_not_answer_postpones_the_lookup(status: int | None) -> None:
    storage = store(alert_posting())
    down = FetchError("down", status)
    fetcher = FakeFetcher({GREENHOUSE.format("exampleanalytics"): down})
    found = step(storage, fetcher)
    assert (found.tried, found.postponed, storage.lookups) == (0, 1, [])
    assert found.notices


def test_an_unreachable_board_does_not_keep_the_other_postings_waiting() -> None:
    down, other = alert_posting(2, employer="Down GmbH"), alert_posting(1)
    storage = store(alert_posting(3), other, down)  # the newest is looked up first
    fetcher = FakeFetcher({GREENHOUSE.format("down"): FetchError("down", 503)})
    found = step(storage, fetcher, {"KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS": "2"})
    assert (found.tried, found.postponed) == (2, 1)


def test_lookup_cap_takes_open_postings_first() -> None:
    dismissed_later = alert_posting(2)
    storage = store(alert_posting(1), dismissed_later)
    env = {"KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS": "1"}
    storage.stored_verdicts.append(
        PostingVerdict(
            posting_key=dismissed_later.posting_key,
            given_on=TODAY,
            verdict=Verdict.DISMISS,
            taken_over_on=TODAY,
        )
    )
    step(storage, FakeFetcher({}), env)
    assert [lookup.posting_key for lookup in storage.lookups] == [alert_posting(1).posting_key]


# Cost bound and recheck


def test_only_capped_number_of_found_texts_is_judged_per_run() -> None:
    storage = store(alert_posting(1), alert_posting(2, title="Data Engineer"))
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager", "Data Engineer"))
    env = {"KLARFLUX_ALERT_TEXTS_MAX_JUDGED": "1"}
    first = step(storage, fetcher, env)
    assert (first.found, first.judged, len(storage.checks)) == (2, 1, 1)
    assert first.notices
    later = step(storage, fetcher, env, today=TODAY + timedelta(days=1))
    assert (later.tried, later.judged, len(storage.checks)) == (0, 1, 2)
    assert {c.posting_key for c in storage.checks} == {
        alert_posting(1).posting_key,
        alert_posting(2).posting_key,
    }


def test_found_text_is_rechecked_once() -> None:
    storage = store(alert_posting())
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    step(storage, fetcher)
    model = FakeModel(reply=model_reply)
    again = step(storage, fetcher, model=model, today=TODAY + timedelta(days=1))
    assert (again.judged, model.prompts) == (0, [])
    assert len(storage.role_fits) == 2


def checked_today(model: str | None) -> MustHaveCheck:
    return MustHaveCheck(
        posting_key=alert_posting().posting_key,
        checked_on=TODAY,
        result=CheckResult.UNCLEAR,
        model=model,
        prompt_version=1,
    )


def test_text_found_after_a_check_without_text_is_judged_in_the_same_run() -> None:
    storage = store(alert_posting())
    storage.checks.append(checked_today(model=None))
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    first = step(storage, fetcher)
    assert (first.found, first.judged, first.errors) == (1, 1, {})
    assert [c.model for c in storage.checks] == [None, "fake-model"]
    model = FakeModel(reply=model_reply)
    again = step(storage, fetcher, model=model)
    assert (again.judged, model.prompts) == (0, [])


def test_posting_checked_with_text_today_waits_for_the_next_day() -> None:
    storage = store(alert_posting())
    storage.checks.append(checked_today(model="fake-model"))
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    today = step(storage, fetcher)
    assert (today.found, today.judged) == (1, 0)


def test_posting_classified_today_waits_for_the_next_day() -> None:
    storage = store(alert_posting())
    storage.role_fits.append(fit(alert_posting().posting_key))
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    today = step(storage, fetcher)
    assert (today.found, today.judged) == (1, 0)
    tomorrow = step(storage, fetcher, today=TODAY + timedelta(days=1))
    assert tomorrow.judged == 1


def test_nothing_is_judged_before_the_must_have_check_starts() -> None:
    storage = store(alert_posting())
    fetcher = FakeFetcher(board("exampleanalytics", "Product Manager"))
    found = step(storage, fetcher, {"KLARFLUX_MUST_HAVE_SINCE": ""})
    assert (found.found, found.judged, storage.checks) == (1, 0, [])


def test_run_log_counts_lookups_only() -> None:
    entry = next(e for e in STEPS if e.name == "alert_texts")
    report = entry.report(AlertTextStep(tried=4, found=1, postponed=2, judged=1))
    assert report.fields == {"alert_lookups_tried": 4, "alert_lookups_found": 1}
    assert set(report.log) == {"tried", "found", "postponed", "judged", "notices"}
