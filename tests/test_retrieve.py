from datetime import date

import pytest

from klarflux.models import CoarseOutcome
from klarflux.retrieve import Retrieval, main, report, retrieve
from klarflux.sheets import SheetsStorage
from klarflux.storage import InMemoryStorage
from tests import synthetic
from tests.factories import rule
from tests.fake_sheets import FakeSheetsApi


def test_new_postings_are_stored_as_passed() -> None:
    store = InMemoryStorage()
    result = retrieve(synthetic.alert_files(), store)
    assert result.new == 4
    assert result.known == 0
    assert all(p.outcome is CoarseOutcome.PASSED for p in store.postings)


def test_second_run_adds_nothing() -> None:
    store = InMemoryStorage()
    retrieve(synthetic.alert_files(), store)
    second = retrieve(synthetic.alert_files(), store)
    assert (second.new, second.known) == (0, 4)
    assert len(store.postings) == 4


def test_retrieve_with_sheets_storage() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    retrieve(synthetic.alert_files(), store)
    retrieve(synthetic.alert_files(), store)
    assert len(api.data["postings"]) == 1 + 4
    assert api.data["postings"][1][8] == "passed"
    assert len(api.data["review_queue"]) == 1 + 4


def test_passed_postings_are_handed_over_once() -> None:
    store = InMemoryStorage()
    first = retrieve(synthetic.alert_files(), store, today=date(2026, 11, 26))
    second = retrieve(synthetic.alert_files(), store, today=date(2026, 11, 27))
    assert (first.handed_over, second.handed_over) == (4, 0)
    assert {i.handed_over_on for i in store.review_queue} == {date(2026, 11, 26)}
    assert store.review_queue[0].location == "Musterstadt (Hybrid)"


def test_interrupted_run_is_healed_in_the_next_run() -> None:
    store = InMemoryStorage()
    retrieve(synthetic.alert_files(), store)
    store.review_queue.clear()
    healed = retrieve(synthetic.alert_files(), store)
    assert (healed.new, healed.handed_over) == (0, 4)


def test_active_rules_are_reported_as_not_applied() -> None:
    store = InMemoryStorage(rules=[rule()])
    assert retrieve(synthetic.alert_files(), store).rules_not_applied == 1


def test_report_logs_counts_only(capsys: pytest.CaptureFixture[str]) -> None:
    store = InMemoryStorage()
    report(retrieve(synthetic.alert_files(), store))
    line = capsys.readouterr().out.strip()
    assert line == (
        "postings.retrieve files=4 postings=4 duplicates=1 known=0 new=4 handed_over=4 "
        "unsupported=1 "
        "errors=1 invalid_rows=0 rules_not_applied=0 error_no_postings=1"
    )


def test_missing_configuration_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KLARFLUX_SHEET_ID", raising=False)
    monkeypatch.setenv("KLARFLUX_BUFFER_FOLDER_ID", "1AbCdEfGhIjK_lmn-OPQ")
    assert main() == 1
    assert "config_missing" in capsys.readouterr().out


def test_retrieval_defaults() -> None:
    assert Retrieval(extraction=retrieve([], InMemoryStorage()).extraction).new == 0
