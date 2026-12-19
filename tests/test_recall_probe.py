"""Recall probe take-over and causes (ADR-0035, #285). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from klarflux.google_drive import Document
from klarflux.models import (
    ApplicationEvent,
    ApplicationStatus,
    CheckResult,
    CoarseOutcome,
    EvaluationRow,
    MustHaveCheck,
    NoGo,
    PostingVerdict,
    RecallPlace,
    RecallProbe,
    RecallResult,
    RoleFit,
    RoleFitResult,
    Run,
    Verdict,
)
from klarflux.recall_causes import normalised_link
from klarflux.recall_probe import (
    NOTICE_FAILED,
    NOTICE_INBOX_UNREADABLE,
    NOTICE_INVALID_LINES,
    NOTICE_NO_INBOX,
    parse_inbox,
    run_step,
)
from klarflux.run_steps import STEPS
from klarflux.sheets import SheetsStorage, to_row
from klarflux.storage import InMemoryStorage, StorageError
from tests.factories import posting, source
from tests.fake_sheets import FakeSheetsApi

TODAY = date(2026, 12, 16)
ENV = {"KLARFLUX_RECALL_INBOX_ID": "synthetic-recall-inbox"}
PLACES = {"example-board", "example-search"}


def place(place_id: str = "example-board", **overrides: Any) -> RecallPlace:
    values: dict[str, Any] = {
        "place_id": place_id,
        "kind": "board_page",
        "address": "https://board.example.org/jobs",
        "status": "active",
        "added_on": TODAY,
    }
    return RecallPlace.model_validate(values | overrides)


def line(**overrides: Any) -> str:
    values: dict[str, Any] = {
        "probed_on": "2026-12-16",
        "place_id": "example-board",
        "url": "https://jobs.example.com/1",
        "title": "Solutions Engineer AI (m/w/d)",
        "employer": "Example Analytics GmbH",
        "location": "Remote, Germany",
        "why_fit": "Customer-facing AI deployment role.",
    }
    return json.dumps(values | overrides)


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def stored(number: int, **overrides: Any) -> Any:
    values: dict[str, Any] = {
        "posting_key": key(number),
        "url": key(number),
        "title": "Solutions Engineer AI",
        "employer": "Example Analytics GmbH",
        "found_on": TODAY,
        "source_id": PORTAL.source_id,
    }
    return posting(**(values | overrides))


def fit(number: int, value: RoleFit = RoleFit.FITS) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=TODAY,
        fit=value,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def verdict(number: int, value: Verdict = Verdict.KEEP) -> PostingVerdict:
    return PostingVerdict(
        posting_key=key(number), given_on=TODAY, verdict=value, taken_over_on=TODAY
    )


def conflict(number: int) -> MustHaveCheck:
    return MustHaveCheck(
        posting_key=key(number),
        checked_on=TODAY,
        result=CheckResult.CONFLICT,
        no_go_ids=("sales",),
        reason="Synthetic conflict.",
        model="fake-model",
        prompt_version=1,
    )


def presence() -> NoGo:
    return NoGo.model_validate(
        {
            "no_go_id": "presence",
            "type": "presence",
            "values": ("Musterstadt",),
            "limit": 1,
            "statement": "Synthetic no-go.",
            "status": "active",
            "added_on": TODAY,
            "changed_on": TODAY,
        }
    )


PORTAL = source(
    source_id="example-portal", type="portal", address="remote:example", name="Example Portal"
)
"""A source with posting texts: its postings get a role fit from text, not the triage (#331)."""


def store(**kwargs: Any) -> InMemoryStorage:
    sources = [PORTAL, *kwargs.pop("sources", [])]
    places = [place(), place("example-search", kind="web_search")]
    return InMemoryStorage(places=places, sources=sources, **kwargs)


def inbox(*lines: str) -> Any:
    def read(document_id: str) -> Document:
        assert document_id == ENV["KLARFLUX_RECALL_INBOX_ID"]
        return Document(text="\n".join(lines), version="v1")

    return read


def results(storage: InMemoryStorage) -> list[tuple[RecallResult, str | None]]:
    return [(p.result, p.posting_key) for p in storage.probes]


# Parsing


def test_valid_line_is_kept() -> None:
    parsed = parse_inbox("﻿# Klarflux recall inbox\n\n" + line(), TODAY, PLACES)
    assert parsed.invalid == 0
    assert parsed.lines[0].place_id == "example-board"


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        "[1, 2]",
        json.dumps({k: v for k, v in json.loads(line()).items() if k != "location"}),
        line(extra="field"),
        line(why_fit="x" * 201),
        line(why_fit=""),
        line(place_id="unknown-place"),
        line(probed_on="2026-12-17"),
        line(url="not a link"),
        line(title=""),
    ],
)
def test_invalid_lines_are_counted(bad: str) -> None:
    parsed = parse_inbox(bad, TODAY, PLACES)
    assert parsed.lines == []
    assert parsed.invalid == 1


def test_location_may_be_null_and_why_fit_up_to_200() -> None:
    parsed = parse_inbox(line(location=None, why_fit="x" * 200), TODAY, PLACES)
    assert parsed.invalid == 0


def test_normalised_link() -> None:
    a = normalised_link("http://www.Jobs.example.com/1/?utm_source=x#apply")
    assert a == normalised_link("https://jobs.example.com/1")
    assert normalised_link("https://jobs.example.com/?id=1") != normalised_link(
        "https://jobs.example.com/?id=2"
    )


# Causes


def test_url_match_in_shortlist_is_shown() -> None:
    storage = store(postings=[stored(1)], role_fits=[fit(1)])
    step = run_step(storage, TODAY, ENV, inbox(line()))
    assert step.taken_over == 1
    assert results(storage) == [(RecallResult.SHOWN, key(1))]


def test_a_verdict_or_application_status_counts_as_shown() -> None:
    event = ApplicationEvent(
        posting_key=key(2),
        given_on=TODAY,
        status=ApplicationStatus.APPLIED,
        taken_over_on=TODAY,
    )
    storage = store(
        postings=[stored(1), stored(2, title="Other Role")],
        role_fits=[fit(1, RoleFit.DOES_NOT_FIT), fit(2)],
        stored_verdicts=[verdict(1, Verdict.DISMISS)],
        events=[event],
    )
    run_step(storage, TODAY, ENV, inbox(line(), line(url=key(2), title="Other Role")))
    assert results(storage) == [(RecallResult.SHOWN, key(1)), (RecallResult.SHOWN, key(2))]


def test_does_not_fit_without_keep_is_sorted_out_by_role_fit() -> None:
    storage = store(postings=[stored(1)], role_fits=[fit(1, RoleFit.DOES_NOT_FIT)])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SORTED_OUT_ROLE_FIT, key(1))]


def test_must_have_conflict_is_sorted_out_by_must_have() -> None:
    storage = store(postings=[stored(1)], role_fits=[fit(1)], checks=[conflict(1)])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SORTED_OUT_MUST_HAVE, key(1))]


def test_location_is_sorted_out_by_location() -> None:
    storage = store(
        postings=[stored(1, location="Fernstadt (Vor Ort)")],
        role_fits=[fit(1)],
        no_gos=[presence()],
    )
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SORTED_OUT_LOCATION, key(1))]


def test_title_rule_is_sorted_out_by_title_rule() -> None:
    filtered = stored(1).model_copy(
        update={
            "outcome": CoarseOutcome.FILTERED,
            "rule_ids": ("no-junior",),
            "reason": "Synthetic rule.",
        }
    )
    storage = store(postings=[filtered])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SORTED_OUT_TITLE_RULE, key(1))]


def test_other_link_with_same_employer_and_title_matches() -> None:
    storage = store(
        postings=[stored(1, employer="Example Analytics AG")],
        role_fits=[fit(1, RoleFit.DOES_NOT_FIT)],
    )
    run_step(storage, TODAY, ENV, inbox(line(url="https://board.example.org/p/99")))
    assert results(storage) == [(RecallResult.SORTED_OUT_ROLE_FIT, key(1))]


def test_ba_title_names_its_employer() -> None:
    ba = stored(1, source_id="ba-jobsuche-alerts", employer="Arbeitsagentur Listing")
    ba = ba.model_copy(update={"title": "Example Analytics GmbH: Solutions Engineer AI"})
    storage = store(postings=[ba], role_fits=[fit(1)])
    run_step(storage, TODAY, ENV, inbox(line(url="https://board.example.org/p/99")))
    assert results(storage) == [(RecallResult.SHOWN, key(1))]


def test_furthest_copy_counts() -> None:
    storage = store(
        postings=[stored(1), stored(2, url=key(2))],
        role_fits=[fit(1, RoleFit.DOES_NOT_FIT), fit(2)],
        checks=[conflict(2)],
    )
    run_step(storage, TODAY, ENV, inbox(line(url="https://board.example.org/p/99")))
    assert results(storage) == [(RecallResult.SORTED_OUT_MUST_HAVE, key(2))]


@pytest.mark.parametrize(
    ("kind", "address"),
    [("ats_board", "greenhouse:exampleanalytics"), ("career_sitemap", "https://x.example/s.xml")],
)
def test_employer_of_an_active_source_is_source_not_delivered(kind: str, address: str) -> None:
    board = source(
        source_id="example-board-source", type=kind, address=address, name="Example Analytics"
    )
    storage = store(sources=[board])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SOURCE_NOT_DELIVERED, None)]


def test_board_slug_alone_names_the_source() -> None:
    board = source(
        source_id="example-board-source",
        type="ats_board",
        address="ashby:exampleanalytics",
        name="Example Analytics Group",
    )
    storage = store(sources=[board])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.SOURCE_NOT_DELIVERED, None)]


def test_paused_source_or_other_employer_is_not_collected() -> None:
    paused = source(
        source_id="example-board-source",
        type="ats_board",
        address="ashby:exampleanalytics",
        name="Example Analytics",
        status="paused",
    )
    alert = source(name="Example Analytics")
    storage = store(sources=[paused, alert])
    run_step(storage, TODAY, ENV, inbox(line()))
    assert results(storage) == [(RecallResult.NOT_COLLECTED, None)]


def test_posting_without_role_fit_waits() -> None:
    storage = store(postings=[stored(1)])
    step = run_step(storage, TODAY, ENV, inbox(line()))
    assert (step.taken_over, step.waiting, storage.probes) == (0, 1, [])
    assert storage.evaluation_rows == []
    storage.role_fits.append(fit(1))
    later = run_step(storage, TODAY, ENV, inbox(line()))
    assert later.taken_over == 1
    assert results(storage) == [(RecallResult.SHOWN, key(1))]


# Take-over


def test_line_is_taken_over_once() -> None:
    storage = store()
    run_step(storage, TODAY, ENV, inbox(line(), line()))
    again = run_step(storage, TODAY, ENV, inbox(line()))
    assert len(storage.probes) == 1
    assert again.taken_over == 0
    assert again.evaluation_rows == 0


def test_invalid_lines_are_counted_with_notice() -> None:
    storage = store()
    step = run_step(storage, TODAY, ENV, inbox("not json", line(place_id="unknown"), line()))
    assert (step.taken_over, step.invalid) == (1, 2)
    assert NOTICE_INVALID_LINES in step.notices


def test_missing_secret_and_unreadable_inbox() -> None:
    assert run_step(store(), TODAY, {}, inbox()).notices == [NOTICE_NO_INBOX]

    def broken(document_id: str) -> Document:
        raise OSError("synthetic")

    step = run_step(store(), TODAY, ENV, broken)
    assert step.notices == [NOTICE_INBOX_UNREADABLE]
    assert step.errors["recall-inbox-unreadable"] == 1


def test_storage_failure_never_fails_the_run() -> None:
    class Broken(InMemoryStorage):
        def append_recall_probes(self, probes: Any) -> None:
            raise StorageError("synthetic")

    step = run_step(Broken(places=[place()]), TODAY, ENV, inbox(line()))
    assert step.notices == [NOTICE_FAILED]
    assert step.errors["recall-probe-failed"] == 1


def test_storage_refuses_a_stored_line_again() -> None:
    storage = store()
    run_step(storage, TODAY, ENV, inbox(line()))
    with pytest.raises(StorageError):
        storage.append_recall_probes(storage.probes)


def test_matched_result_needs_a_posting_key() -> None:
    with pytest.raises(ValueError):
        RecallProbe.model_validate(json.loads(line()) | {"taken_over_on": TODAY, "result": "shown"})


# Measures


def test_measures_per_probe_date() -> None:
    storage = store(
        postings=[stored(1), stored(2, title="Other Role")],
        role_fits=[fit(1), fit(2, RoleFit.DOES_NOT_FIT)],
    )
    lines = (
        line(),
        line(url=key(2), title="Other Role", place_id="example-search"),
        line(url="https://elsewhere.example.net/7", employer="Unknown Example"),
    )
    step = run_step(storage, TODAY, ENV, inbox(*lines))
    rows = {(r.subject, r.metric): r for r in storage.evaluation_rows}
    assert step.evaluation_rows == len(storage.evaluation_rows) == 3 * 11
    found = rows[("all", "probe_found_count")]
    assert (found.value, found.n, found.touchpoint, found.arm) == (
        Decimal(3),
        3,
        "recall",
        "champion",
    )
    assert (found.period_start, found.period_end, found.final) == (
        date(2026, 12, 3),
        TODAY,
        True,
    )
    assert rows[("all", "probe_shown_count")].value == 1
    assert rows[("all", "probe_missed_count")].value == 2
    role_fit = rows[("all", "probe_missed_sorted_out_role_fit_count")]
    assert (role_fit.value, role_fit.signal) == (Decimal(1), "miss")
    not_collected = rows[("all", "probe_missed_not_collected_count")]
    assert (not_collected.value, not_collected.signal) == (Decimal(1), None)
    location = rows[("all", "probe_missed_sorted_out_location_count")]
    assert (location.value, location.signal) == (Decimal(0), None)
    assert rows[("example-search", "probe_found_count")].value == 1
    assert rows[("example-board", "probe_found_count")].n == 2


def test_date_with_waiting_lines_is_not_final() -> None:
    storage = store(postings=[stored(1)])
    other = line(url="https://elsewhere.example.net/7", employer="Unknown Example")
    run_step(storage, TODAY, ENV, inbox(line(), other))
    assert storage.evaluation_rows
    assert not any(r.final for r in storage.evaluation_rows)


# Run log


def test_run_log_fields() -> None:
    entry = next(e for e in STEPS if e.name == "recall")
    step = run_step(store(), TODAY, ENV, inbox(line(), "not json"))
    report = entry.report(step)
    assert dict(report.fields) == {
        "recall_lines_taken_over": 1,
        "recall_lines_invalid": 1,
        "sample_lines_taken_over": 0,
    }
    assert set(report.log) == {
        "taken_over",
        "samples_taken_over",
        "invalid",
        "waiting",
        "evaluation_rows",
        "notices",
    }
    assert "recall_lines_taken_over" in Run.model_fields


# Sheet


def test_recall_tabs_round_trip_through_the_sheet() -> None:
    api = FakeSheetsApi()
    sheet = SheetsStorage(api)
    sheet.ensure_structure()
    assert api.ids["recall_places"] not in api.protected
    assert {api.ids["recall_probes"], api.ids["evaluations"]} <= set(api.protected)
    api.append("recall_places", [to_row(place())])
    step = run_step(sheet, TODAY, ENV, inbox(line()))
    assert step.taken_over == 1
    assert sheet.recall_probes()[0].result is RecallResult.NOT_COLLECTED
    rows = sheet._records("evaluations", EvaluationRow)
    assert len(rows) == step.evaluation_rows
    assert rows[0].final is True
    assert sheet.invalid_rows == 0


def test_inbox_without_lines_reads_no_tab() -> None:
    class CountingApi(FakeSheetsApi):
        reads = 0

        def read(self, tab: str) -> list[list[str]]:
            CountingApi.reads += 1
            return super().read(tab)

    api = CountingApi()
    sheet = SheetsStorage(api)
    sheet.ensure_structure()
    CountingApi.reads = 0
    step = run_step(sheet, TODAY, ENV, inbox("# Klarflux recall inbox", ""))
    assert (CountingApi.reads, step.notices, step.taken_over) == (0, [], 0)


def test_every_exclusion_has_a_recall_result() -> None:
    """A new exclusion kind must not break the recall step (#308)."""
    from klarflux.exclusions import Exclusion
    from klarflux.recall_causes import EXCLUSION_RESULT, RANK

    assert set(EXCLUSION_RESULT) == set(Exclusion)
    assert set(EXCLUSION_RESULT.values()) <= set(RANK)
