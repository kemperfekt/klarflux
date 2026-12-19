"""Title triage: postings without text are never judged by the AI (#331).

Spec *Finding postings*, behaviour 7 and its acceptance criteria.
"""

from __future__ import annotations

from datetime import date, timedelta

from klarflux.models import (
    AlertLookup,
    LookupResult,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
)
from klarflux.recall_causes import posting_results
from klarflux.shortlist_step import NOTICE_TRIAGE_FAILED, run_step
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.title_triage import KEPT_REASON, TRIAGE_SINCE, Texts, from_text
from tests.factories import TEXT_SOURCE, posting

DAY = date(2026, 12, 18)
BEFORE = TRIAGE_SINCE - timedelta(days=1)


def key(number: int) -> str:
    return f"https://www.linkedin.com/jobs/view/{number}"


def alert(number: int, title: str = "Product Owner", found_on: date = DAY) -> Posting:
    return posting(
        posting_key=key(number),
        url=key(number),
        source_id="linkedin-alerts",
        title=title,
        employer=f"Example Employer {number}",
        found_on=found_on,
    )


def fit(number: int, value: RoleFit, on: date = DAY) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=on,
        fit=value,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def verdict(number: int, value: Verdict) -> PostingVerdict:
    return PostingVerdict(
        posting_key=key(number),
        given_on=DAY,
        verdict=value,
        reason="title triage",
        taken_over_on=DAY,
    )


def found(number: int, on: date = DAY) -> AlertLookup:
    return AlertLookup(
        posting_key=key(number),
        looked_up_on=on,
        result=LookupResult.FOUND,
        board="greenhouse:example",
        url=f"https://boards.example.com/{number}",
    )


def test_a_posting_without_text_goes_to_the_triage_the_same_day() -> None:
    store = InMemoryStorage(postings=[alert(1)])
    step = run_step(store, DAY)
    assert step.title_triage == 1
    assert [(i.posting_key, i.title, i.employer) for i in store.title_triage] == [
        (key(1), "Product Owner", "Example Employer 1")
    ]
    assert (store.shortlist, store.sorted_out) == ([], [])


def test_a_title_only_judgement_since_the_triage_no_longer_counts() -> None:
    """Title-only *does not fit* rows of the 14 days before the change move once (#331)."""
    store = InMemoryStorage(
        postings=[alert(1), alert(2, found_on=BEFORE)],
        role_fits=[fit(1, RoleFit.DOES_NOT_FIT), fit(2, RoleFit.DOES_NOT_FIT, BEFORE)],
    )
    step = run_step(store, DAY)
    assert [i.posting_key for i in store.title_triage] == [key(1)]
    assert [(s.posting_key, s.exclusion) for s in store.sorted_out] == [(key(2), "role_fit")]
    assert (step.title_triage, step.role_fit_excluded) == (1, 1)


def test_deterministic_rules_still_sort_out_and_forward_deployed_goes_to_the_triage() -> None:
    store = InMemoryStorage(
        postings=[alert(1, "Senior Backend Engineer"), alert(2, "Forward Deployed Engineer")]
    )
    step = run_step(store, DAY)
    assert [(s.posting_key, s.exclusion) for s in store.sorted_out] == [(key(1), "level")]
    assert [i.posting_key for i in store.title_triage] == [key(2)]
    assert (step.level_excluded, step.waiting_for_text) == (1, 0)


def test_a_triage_decision_takes_the_posting_out_of_the_triage() -> None:
    store = InMemoryStorage(
        postings=[alert(1), alert(2)],
        stored_verdicts=[verdict(1, Verdict.DISMISS), verdict(2, Verdict.KEEP)],
    )
    run_step(store, DAY)
    assert store.title_triage == []
    assert store.sorted_out == []
    assert [(i.posting_key, i.reason) for i in store.in_progress] == [(key(2), KEPT_REASON)]


def test_a_found_text_judges_the_posting_and_takes_it_out_of_the_triage() -> None:
    later = DAY + timedelta(days=1)
    store = InMemoryStorage(
        postings=[alert(1), alert(2)],
        role_fits=[fit(1, RoleFit.FITS, later), fit(2, RoleFit.FITS, DAY)],
        lookups=[found(1, later), found(2, later)],
    )
    run_step(store, later)
    assert [i.posting_key for i in store.shortlist] == [key(1)]  # judged from the found text
    assert [i.posting_key for i in store.title_triage] == [key(2)]  # judged before: title only


def test_postings_from_text_sources_never_go_to_the_triage() -> None:
    from_sitemap = posting(source_id=TEXT_SOURCE.source_id, found_on=DAY)
    texts = Texts(frozenset({TEXT_SOURCE.source_id}))
    assert texts.delivers_text(from_sitemap)
    store = InMemoryStorage(sources=[TEXT_SOURCE], postings=[from_sitemap])
    run_step(store, DAY)
    assert store.title_triage == []  # waits for its role fit from text


def test_copies_are_listed_once() -> None:
    copy = alert(2).model_copy(update={"employer": "Example Employer 1"})
    store = InMemoryStorage(postings=[alert(1), copy])
    run_step(store, DAY)
    assert [(i.posting_key, i.copies) for i in store.title_triage] == [(key(1), 1)]


def test_failing_triage_tab_keeps_the_shortlist() -> None:
    class Broken(InMemoryStorage):
        def replace_title_triage(self, items: object) -> None:
            raise StorageError("unavailable")

    store = Broken(postings=[alert(1)])
    step = run_step(store, DAY)
    assert step.notices == [NOTICE_TRIAGE_FAILED]


def test_role_fits_from_text_are_kept() -> None:
    texts = Texts(found={key(1): DAY})
    postings = [alert(1), alert(2), alert(3, found_on=BEFORE)]
    fits = [fit(1, RoleFit.FITS), fit(2, RoleFit.FITS), fit(3, RoleFit.FITS, BEFORE)]
    assert [f.posting_key for f in from_text(postings, fits, texts)] == [key(1), key(3)]


def test_the_recall_probe_counts_a_triage_posting_as_shown() -> None:
    from klarflux.models import RecallResult

    store = InMemoryStorage(postings=[alert(1)])
    assert posting_results(store, store.postings) == {key(1): RecallResult.SHOWN}
