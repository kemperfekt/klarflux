from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock

import pytest

from klarflux.models import (
    Alert,
    AlertFinding,
    PostingVerdict,
    ReviewItem,
    RoleFit,
    RoleFitResult,
    Run,
    Verdict,
)
from klarflux.sheets import (
    READ_RETRIES,
    SYSTEM_TABS,
    TABS,
    GoogleSheetsApi,
    SheetContractError,
    SheetsStorage,
    columns,
    from_row,
    to_row,
)
from klarflux.storage import StorageError
from tests import synthetic
from tests.factories import DAY, posting, rule, run, source
from tests.fake_sheets import FakeSheetsApi


def storage() -> tuple[SheetsStorage, FakeSheetsApi]:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    return store, api


def test_structure_is_created_with_contract_headers() -> None:
    _, api = storage()
    assert set(api.data) == set(TABS)
    for title, model in TABS.items():
        assert api.data[title] == [columns(model)]


def test_system_tabs_are_protected_with_warning() -> None:
    _, api = storage()
    assert {api.ids[t] for t in SYSTEM_TABS} == set(api.protected)


def test_structure_is_idempotent() -> None:
    store, api = storage()
    appends = api.appends
    store.ensure_structure()
    assert api.appends == appends
    assert len(api.protected) == len(SYSTEM_TABS)


def test_empty_tabs_outside_the_contract_are_deleted() -> None:
    api = FakeSheetsApi()
    api.add_tab("Sheet1")
    api.add_tab("blank rows")
    api.data["blank rows"] = [["", ""], []]
    store = SheetsStorage(api)
    store.ensure_structure()
    assert set(api.ids) == set(TABS)
    assert store.foreign_tabs == 0


def test_tabs_outside_the_contract_with_data_are_kept_and_counted() -> None:
    api = FakeSheetsApi()
    api.add_tab("notes")
    api.data["notes"] = [["", "my note"]]
    store = SheetsStorage(api)
    store.ensure_structure()
    assert api.data["notes"] == [["", "my note"]]
    assert store.foreign_tabs == 1
    store.ensure_structure()
    assert store.foreign_tabs == 1


def test_header_of_a_tab_with_data_is_never_changed() -> None:
    api = FakeSheetsApi()
    api.add_tab("postings")
    api.data["postings"] = [["posting_key", "title"], ["k", "t"]]
    with pytest.raises(SheetContractError):
        SheetsStorage(api).ensure_structure()
    assert api.data["postings"][0] == ["posting_key", "title"]


def test_columns_appended_by_the_contract_extend_a_tab_with_data() -> None:
    api = FakeSheetsApi()
    api.add_tab("runs")
    old_header = columns(Run)[: columns(Run).index("verdicts_taken_over")]
    old_row = to_row(run())[: len(old_header)]
    api.data["runs"] = [list[str | int | float](old_header), old_row]
    store = SheetsStorage(api)
    store.ensure_structure()
    assert api.data["runs"][0] == columns(Run)
    assert store._records("runs", Run)[0].verdicts_taken_over == 0


def test_role_fit_results_are_appended_once() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    result = RoleFitResult(
        posting_key="https://jobs.example.com/1",
        classified_on=DAY,
        fit=RoleFit.FITS,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="2026-11-26T18:38:53Z",
    )
    store.append_role_fits([result])
    assert store.role_fit_keys() == {"https://jobs.example.com/1"}
    with pytest.raises(StorageError):
        store.append_role_fits([result])


def test_verdicts_are_appended_once_and_read_back() -> None:
    store, api = storage()
    verdict = PostingVerdict(
        posting_key="https://jobs.example.com/1",
        given_on=DAY,
        verdict=Verdict.DISMISS,
        taken_over_on=DAY,
    )
    store.append_verdicts([verdict])
    assert store.verdicts() == [verdict]
    assert api.data["verdicts"][1][3] == ""
    with pytest.raises(StorageError):
        store.append_verdicts([verdict])
    assert "verdicts" in SYSTEM_TABS


def test_header_of_an_empty_tab_is_updated_to_the_contract() -> None:
    api = FakeSheetsApi()
    api.add_tab("review_queue")
    old_header = [c for c in columns(ReviewItem) if c != "location"]
    api.data["review_queue"] = [list[str | int | float](old_header)]
    SheetsStorage(api).ensure_structure()
    assert api.data["review_queue"] == [columns(ReviewItem)]


@pytest.mark.parametrize(
    "record",
    [
        source(status="not_supported", status_reason="No connector yet"),
        rule(keywords=("Internship", "Praktikum")),
        posting(outcome="filtered", rule_ids=("no-internship",), reason="Internship"),
        ReviewItem.from_posting(posting(outcome="passed", rule_ids=("remote",)), DAY),
        Alert(
            alert_id="1000000001",
            source_id="linkedin-alerts",
            label="Tester in X",
            first_seen_on=DAY,
        ),
        AlertFinding(
            posting_key="https://example.com/1", alert_id="1000000001", first_found_on=DAY
        ),
        run(
            postings_found=2,
            postings_new=2,
            postings_filtered=1,
            postings_passed=1,
            filtered_by_rule={"no-internship": 1},
            cost_eur=Decimal("0.0125"),
            started_at=datetime(2026, 11, 24, 6, tzinfo=UTC),
        ),
    ],
)
def test_records_round_trip_through_rows(record: Any) -> None:
    model = type(record)
    assert from_row(model, columns(model), [str(c) for c in to_row(record)]) == record


def test_cells_follow_the_contract_format() -> None:
    row = dict(zip(columns(type(rule())), to_row(rule(keywords=("A", "B"))), strict=True))
    assert row["keywords"] == "A; B"
    assert row["added_on"] == "2026-11-24"
    assert row["strength"] == "must_have"


def test_known_keys_and_append() -> None:
    store, api = storage()
    store.append_postings([posting()])
    assert store.known_posting_keys() == {posting().posting_key}
    with pytest.raises(StorageError):
        store.append_postings([posting()])
    assert len(api.data["postings"]) == 2


def test_invalid_rows_are_counted_and_skipped() -> None:
    store, api = storage()
    api.append("sources", [to_row(source())])
    api.append("sources", [["broken", "no_such_type"]])
    api.append("rules", [to_row(rule()), to_row(rule(rule_id="draft", status="proposed"))])
    assert [s.source_id for s in store.active_sources()] == ["example-alert"]
    assert [r.rule_id for r in store.active_rules()] == ["no-internship"]
    assert store.invalid_rows == 1


def test_hand_over_appends_review_items() -> None:
    store, api = storage()
    passed = posting(outcome="passed")
    store.append_postings([passed])
    store.hand_over([ReviewItem.from_posting(passed, DAY)])
    assert len(api.data["review_queue"]) == 2
    with pytest.raises(StorageError):
        store.hand_over([ReviewItem.from_posting(passed, DAY)])


def test_awaiting_hand_over_lists_passed_postings_not_in_queue() -> None:
    store, _ = storage()
    passed = posting(outcome="passed")
    other = posting(
        posting_key="https://jobs.example.com/acme/2",
        url="https://jobs.example.com/acme/2",
        outcome="passed",
    )
    filtered = posting(
        posting_key="https://jobs.example.com/acme/3",
        url="https://jobs.example.com/acme/3",
        outcome="filtered",
        rule_ids=("no-internship",),
        reason="Internship",
    )
    store.append_postings([passed, other, filtered])
    store.hand_over([ReviewItem.from_posting(passed, DAY)])
    assert [p.posting_key for p in store.awaiting_hand_over()] == [other.posting_key]


def test_google_api_header_update_is_plain_text() -> None:
    service = MagicMock()
    GoogleSheetsApi("sheet-id", service=service).write_header("review_queue", ["a", "b"])
    kwargs = service.spreadsheets().values().update.call_args.kwargs
    assert kwargs["valueInputOption"] == "RAW"
    assert kwargs["range"] == "'review_queue'!1:1"


def test_run_is_appended() -> None:
    store, api = storage()
    store.append_run(run())
    assert api.data["runs"][1][0] == "run-2026-11-24-0600"


def test_fixture_postings_fit_the_sheet() -> None:
    store, _ = storage()
    store.append_postings(synthetic.expected_postings())
    assert len(store.known_posting_keys()) == 10


def test_google_api_writes_plain_text_only() -> None:
    service = MagicMock()
    api = GoogleSheetsApi("sheet-id", service=service)
    api.append("postings", [['=IMAGE("https://attacker.example")']])
    kwargs = service.spreadsheets().values().append.call_args.kwargs
    assert kwargs["valueInputOption"] == "RAW"
    assert kwargs["insertDataOption"] == "INSERT_ROWS"


def _replace(rows: list[list[str | int | float]]) -> tuple[MagicMock, list[dict[str, Any]]]:
    service = MagicMock()
    sheet = {"properties": {"title": "sorted_out", "sheetId": 7}}
    service.spreadsheets().get().execute.return_value = {"sheets": [sheet]}
    GoogleSheetsApi("sheet-id", service=service).replace_rows("sorted_out", rows)
    service.spreadsheets().batchUpdate.assert_called_once()
    return service, service.spreadsheets().batchUpdate.call_args.kwargs["body"]["requests"]


@pytest.mark.parametrize(("count", "size"), [(0, 1000), (999, 1000), (1700, 1701)])
def test_replaced_tab_has_only_the_rows_it_needs(count: int, size: int) -> None:
    service, (resize, update) = _replace([["a"]] * count)
    properties = resize["updateSheetProperties"]["properties"]
    assert properties == {"sheetId": 7, "gridProperties": {"rowCount": size}}
    assert resize["updateSheetProperties"]["fields"] == "gridProperties.rowCount"
    assert len(update["updateCells"]["rows"]) == count
    service.spreadsheets().values().append.assert_not_called()
    service.spreadsheets().values().clear.assert_not_called()


def test_replaced_rows_are_plain_text_and_numbers_below_the_header() -> None:
    _, (_, update) = _replace([['=IMAGE("https://attacker.example")', "", 3, 0.5]])
    cells = update["updateCells"]
    assert cells["range"] == {"sheetId": 7, "startRowIndex": 1}
    assert cells["fields"] == "userEnteredValue"
    assert cells["rows"][0]["values"] == [
        {"userEnteredValue": {"stringValue": '=IMAGE("https://attacker.example")'}},
        {},
        {"userEnteredValue": {"numberValue": 3}},
        {"userEnteredValue": {"numberValue": 0.5}},
    ]


def test_google_api_protects_with_warning_only() -> None:
    service = MagicMock()
    GoogleSheetsApi("sheet-id", service=service).protect(7, "note")
    body = service.spreadsheets().batchUpdate.call_args.kwargs["body"]
    protected = body["requests"][0]["addProtectedRange"]["protectedRange"]
    assert protected["warningOnly"] is True
    assert protected["range"] == {"sheetId": 7}


def test_google_api_deletes_tab_by_id() -> None:
    service = MagicMock()
    GoogleSheetsApi("sheet-id", service=service).delete_tab(0)
    body = service.spreadsheets().batchUpdate.call_args.kwargs["body"]
    assert body == {"requests": [{"deleteSheet": {"sheetId": 0}}]}


def test_role_names_matches_and_alert_suggestions_round_trip() -> None:
    from klarflux.models import (
        AlertSuggestion,
        RoleName,
        RoleNameMatch,
        RoleNameOrigin,
        RoleNameStatus,
    )

    store, api = storage()
    entry = RoleName(
        name="Solutions Engineer",
        origin=RoleNameOrigin.SEED,
        status=RoleNameStatus.APPROVED,
        added_on=DAY,
    )
    match = RoleNameMatch(
        posting_key="https://jobs.example.com/1",
        judged_on=DAY,
        role_name="Solutions Engineer",
        new=True,
        reason="Synthetic reason.",
        model="fake-model",
    )
    store.append_role_names([entry])
    store.append_role_name_matches([match])
    for place in ("Germany", "Musterstadt"):
        suggestion = AlertSuggestion(role_name="Solutions Engineer", location=place)
        store.replace_alert_suggestions([suggestion])
    assert store.role_names() == [entry]
    assert store.role_name_matches() == [match]
    assert api.data["alert_suggestions"][1:] == [["Solutions Engineer", "Musterstadt"]]
    with pytest.raises(StorageError):
        store.append_role_name_matches([match])


def test_counts_and_amounts_are_written_as_numbers() -> None:
    from klarflux.sheets import to_cell

    assert to_cell(12) == 12
    assert to_cell(Decimal("0.1234")) == 0.1234
    assert to_cell(True) == "True"
    assert to_cell("12") == "12"
    store, api = storage()
    store.append_run(run(cost_eur=Decimal("0.0123")))
    row = api.data["runs"][1]
    assert row[columns(Run).index("cost_eur")] == 0.0123
    assert store.run_costs()[0][1] == Decimal("0.0123")


def test_google_api_reads_numbers_unformatted_and_dates_as_shown() -> None:
    service = MagicMock()
    service.spreadsheets().values().get().execute.return_value = {"values": [["a", 0.5, 3]]}
    rows = GoogleSheetsApi("sheet-id", service=service).read("runs")
    kwargs = service.spreadsheets().values().get.call_args.kwargs
    assert kwargs["valueRenderOption"] == "UNFORMATTED_VALUE"
    assert kwargs["dateTimeRenderOption"] == "FORMATTED_STRING"
    assert rows == [["a", "0.5", "3"]]


def test_google_api_reads_retry_on_quota_errors() -> None:
    service = MagicMock()
    service.spreadsheets().values().get().execute.return_value = {"values": []}
    service.spreadsheets().get().execute.return_value = {"sheets": []}
    api = GoogleSheetsApi("sheet-id", service=service)
    api.read("runs")
    api.tabs()
    service.spreadsheets().values().get().execute.assert_called_with(num_retries=READ_RETRIES)
    service.spreadsheets().get().execute.assert_called_with(num_retries=READ_RETRIES)


def test_a_row_with_an_invalid_value_is_left_out_and_its_tab_named() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    assert store.invalid_tabs == set()
    api.append("rules", [["no-internship", "must"]])
    assert store.active_rules() == []
    assert store.invalid_tabs == {"rules"}
