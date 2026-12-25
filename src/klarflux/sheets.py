"""Google Sheets implementation of the storage interface (ADR-0002, sheet contract).

The sheet follows docs/architecture/sheet-contract.md: one tab per model, row 1 holds the
column names, one record per row. Klarflux creates missing tabs and headers,
changes an existing header only as the contract allows, writes values with
``RAW`` input (counts and amounts as numbers, all else as text), appends to
the history tabs and rewrites the derived tabs (such as ``shortlist``) in
every run. Rows read from the sheet are validated by the models; invalid rows
are counted and skipped.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from klarflux.models import (
    Alert,
    AlertFinding,
    AlertLookup,
    AlertSuggestion,
    ApplicationEvent,
    CoarseOutcome,
    DriveTime,
    EvaluationRow,
    MustHaveCheck,
    NoGo,
    Posting,
    PostingVerdict,
    RecallPlace,
    RecallProbe,
    RejectedVerdictLine,
    ReviewItem,
    RoleFitResult,
    RoleName,
    RoleNameMatch,
    Rule,
    RuleStatus,
    Run,
    ShortlistItem,
    SortedOutItem,
    Source,
    SourceActivity,
    SourceStatus,
    TitleShadow,
    TriageItem,
    WorkModelAssessment,
)
from klarflux.storage import (
    StorageError,
    check_new_alert_findings,
    check_new_alert_lookups,
    check_new_alerts,
    check_new_application_events,
    check_new_must_have_checks,
    check_new_recall_probes,
    check_new_role_fits,
    check_new_role_name_matches,
    check_new_role_names,
    check_new_sources,
    check_new_title_shadows,
    check_new_verdicts,
    check_new_work_models,
)

SPREADSHEETS = "https://www.googleapis.com/auth/spreadsheets"
LIST_SEPARATOR = "; "

TABS: dict[str, type[BaseModel]] = {
    "sources": Source,
    "rules": Rule,
    "postings": Posting,
    "review_queue": ReviewItem,
    "runs": Run,
    "role_fit": RoleFitResult,
    "verdicts": PostingVerdict,
    "shortlist": ShortlistItem,
    "in_progress": ShortlistItem,
    "sorted_out": SortedOutItem,
    "title_triage": TriageItem,
    "work_model": WorkModelAssessment,
    "role_names": RoleName,
    "role_name_matches": RoleNameMatch,
    "alert_suggestions": AlertSuggestion,
    "source_status": SourceActivity,
    "alerts": Alert,
    "alert_findings": AlertFinding,
    "no_gos": NoGo,
    "must_have_checks": MustHaveCheck,
    "alert_lookups": AlertLookup,
    "drive_times": DriveTime,
    "verdict_rejects": RejectedVerdictLine,
    "application_events": ApplicationEvent,
    "recall_places": RecallPlace,
    "recall_probes": RecallProbe,
    "evaluations": EvaluationRow,
    "title_shadow": TitleShadow,
}
SYSTEM_TABS = (
    "sources",
    "postings",
    "review_queue",
    "runs",
    "role_fit",
    "verdicts",
    "shortlist",
    "in_progress",
    "sorted_out",
    "title_triage",
    "work_model",
    "role_names",
    "role_name_matches",
    "alert_suggestions",
    "source_status",
    "alerts",
    "alert_findings",
    "must_have_checks",
    "alert_lookups",
    "drive_times",
    "verdict_rejects",
    "application_events",
    "recall_probes",
    "evaluations",
    "title_shadow",
)
READ_RETRIES = 6
# Rows a rewritten tab keeps at least, like a new tab in Google Sheets.
MIN_ROWS = 1000
"""Reads retry on 429 and server errors with exponential backoff, up to about two
minutes: a run's reads can exceed the per-minute read quota (#285). Writes are
not retried, because a retried append could add its rows twice."""
PROTECTION_NOTE = "Written by Klarflux. Edit only if you know why (sheet contract)."


class SheetContractError(StorageError):
    """The sheet does not match the sheet contract."""


class SheetsApi(Protocol):
    """The few Sheets operations Klarflux needs."""

    def tabs(self) -> dict[str, int]:
        """Tab title -> sheet id."""
        ...

    def add_tab(self, title: str) -> int: ...

    def delete_tab(self, sheet_id: int) -> None: ...

    def read(self, tab: str) -> list[list[str]]:
        """All rows of a tab, including the header, as text."""
        ...

    def append(self, tab: str, rows: Sequence[Sequence[Cell]]) -> None:
        """Append rows as plain text."""
        ...

    def write_header(self, tab: str, header: list[str]) -> None:
        """Replace row 1 of a tab as plain text."""
        ...

    def replace_rows(self, tab: str, rows: Sequence[Sequence[Cell]]) -> None:
        """Replace every row below the header as plain text, all or nothing."""
        ...

    def protected_tabs(self) -> set[int]: ...

    def protect(self, sheet_id: int, description: str) -> None:
        """Protect a whole tab with a warning on manual edits."""
        ...


def columns(model: type[BaseModel]) -> list[str]:
    return list(model.model_fields)


Cell = str | int | float
"""A cell as written: numbers as numbers, so the sheet can sum them; all else as text."""


def to_cell(value: Any) -> Cell:
    """Serialise one value as the sheet contract prescribes.

    Whole numbers and amounts are written as numbers (with ``RAW`` input, so
    nothing is ever read as a formula); every other value is written as text.
    """
    if isinstance(value, int) and not isinstance(value, bool | Enum):
        return value
    if isinstance(value, Decimal):
        return float(value)
    return to_text(value)


def to_text(value: Any) -> str:
    """One value as text, as the sheet contract prescribes."""
    if value is None:
        return ""
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, tuple | list):
        return LIST_SEPARATOR.join(to_text(v) for v in value)
    if isinstance(value, dict):
        return LIST_SEPARATOR.join(f"{k}={v}" for k, v in value.items())
    return str(value)


def to_row(record: BaseModel) -> list[Cell]:
    return [to_cell(getattr(record, name)) for name in columns(type(record))]


def from_row[M: BaseModel](model: type[M], header: list[str], row: list[str]) -> M:
    """Build a model from a row; empty cells mean "not set"."""
    data: dict[str, Any] = {}
    for name, cell in zip(header, row, strict=False):
        if cell == "":
            continue
        annotation = str(model.model_fields[name].annotation)
        if "dict[" in annotation:
            pairs = (item.partition("=") for item in cell.split(LIST_SEPARATOR))
            data[name] = {k.strip(): v.strip() for k, _, v in pairs}
        elif "tuple[" in annotation:
            data[name] = [item.strip() for item in cell.split(LIST_SEPARATOR) if item.strip()]
        else:
            data[name] = cell
    return model.model_validate(data)


class SheetsStorage:
    """Storage in the Klarflux sheet."""

    def __init__(self, api: SheetsApi) -> None:
        self.api = api
        self.invalid_rows = 0
        self.invalid_tabs: set[str] = set()
        self.foreign_tabs = 0

    def ensure_structure(self) -> None:
        """Create missing tabs and headers, check existing headers, protect system tabs.

        A header that differs from the contract is updated only while the tab holds
        no data, or when the contract only appends columns at the end: existing rows
        then read the new columns as empty. Any other difference stops the run,
        because existing rows would be misread.
        Tabs outside the contract are deleted when they hold no data, such as the
        default tab of a new sheet; tabs with data are left alone and counted.
        """
        tabs = self.api.tabs()
        for title, model in TABS.items():
            if title not in tabs:
                tabs[title] = self.api.add_tab(title)
            rows = self.api.read(title)
            if not rows:
                self.api.append(title, [columns(model)])
            elif rows[0] != columns(model):
                appended = columns(model)[: len(rows[0])] == rows[0]
                if not appended and any(any(row) for row in rows[1:]):
                    raise SheetContractError(f"header of tab '{title}' differs from the contract")
                self.api.write_header(title, columns(model))
        self.foreign_tabs = 0
        for title, sheet_id in tabs.items():
            if title in TABS:
                continue
            if any(any(row) for row in self.api.read(title)):
                self.foreign_tabs += 1
            else:
                self.api.delete_tab(sheet_id)
        protected = self.api.protected_tabs()
        for title in SYSTEM_TABS:
            if tabs[title] not in protected:
                self.api.protect(tabs[title], PROTECTION_NOTE)

    def _records[M: BaseModel](self, tab: str, model: type[M]) -> list[M]:
        rows = self.api.read(tab)
        if not rows:
            return []
        header, records = rows[0], []
        for row in rows[1:]:
            if not any(row):
                continue
            try:
                records.append(from_row(model, header, row))
            except (ValidationError, KeyError, ValueError):
                self.invalid_rows += 1
                self.invalid_tabs.add(tab)
        return records

    def active_sources(self) -> list[Source]:
        return [s for s in self.all_sources() if s.status is SourceStatus.ACTIVE]

    def all_sources(self) -> list[Source]:
        return self._records("sources", Source)

    def source_ids(self) -> set[str]:
        return {s.source_id for s in self.all_sources()}

    def append_sources(self, sources: Sequence[Source]) -> None:
        check_new_sources(self.source_ids(), sources)
        if sources:
            self.api.append("sources", [to_row(s) for s in sources])

    def active_rules(self) -> list[Rule]:
        return [r for r in self._records("rules", Rule) if r.status is RuleStatus.ACTIVE]

    def known_posting_keys(self) -> set[str]:
        rows = self.api.read("postings")
        if not rows:
            return set()
        index = rows[0].index("posting_key")
        return {row[index] for row in rows[1:] if len(row) > index and row[index]}

    def append_postings(self, postings: Sequence[Posting]) -> None:
        keys = [p.posting_key for p in postings]
        if len(set(keys)) != len(keys):
            raise StorageError("duplicate posting keys in one write")
        if self.known_posting_keys().intersection(keys):
            raise StorageError("posting key already stored")
        if postings:
            self.api.append("postings", [to_row(p) for p in postings])

    def all_postings(self) -> list[Posting]:
        return self._records("postings", Posting)

    def role_fit_keys(self) -> set[str]:
        return {r.posting_key for r in self._records("role_fit", RoleFitResult)}

    def all_role_fits(self) -> list[RoleFitResult]:
        return self._records("role_fit", RoleFitResult)

    def append_role_fits(self, results: Sequence[RoleFitResult]) -> None:
        check_new_role_fits(self.all_role_fits(), results)
        if results:
            self.api.append("role_fit", [to_row(r) for r in results])

    def replace_shortlist(self, items: Sequence[ShortlistItem]) -> None:
        self.api.replace_rows("shortlist", [to_row(item) for item in items])

    def replace_in_progress(self, items: Sequence[ShortlistItem]) -> None:
        self.api.replace_rows("in_progress", [to_row(item) for item in items])

    def replace_sorted_out(self, items: Sequence[SortedOutItem]) -> None:
        self.api.replace_rows("sorted_out", [to_row(item) for item in items])

    def replace_title_triage(self, items: Sequence[TriageItem]) -> None:
        self.api.replace_rows("title_triage", [to_row(item) for item in items])

    def triage_items(self) -> list[TriageItem]:
        return self._records("title_triage", TriageItem)

    def title_shadows(self) -> list[TitleShadow]:
        return self._records("title_shadow", TitleShadow)

    def append_title_shadows(self, rows: Sequence[TitleShadow]) -> None:
        check_new_title_shadows(self.title_shadows(), rows)
        if rows:
            self.api.append("title_shadow", [to_row(row) for row in rows])

    def all_work_models(self) -> list[WorkModelAssessment]:
        return self._records("work_model", WorkModelAssessment)

    def append_work_models(self, assessments: Sequence[WorkModelAssessment]) -> None:
        check_new_work_models(self.all_work_models(), assessments)
        if assessments:
            self.api.append("work_model", [to_row(a) for a in assessments])

    def verdicts(self) -> list[PostingVerdict]:
        return self._records("verdicts", PostingVerdict)

    def append_verdicts(self, verdicts: Sequence[PostingVerdict]) -> None:
        check_new_verdicts(self.verdicts(), verdicts)
        if verdicts:
            self.api.append("verdicts", [to_row(v) for v in verdicts])

    def role_names(self) -> list[RoleName]:
        return self._records("role_names", RoleName)

    def append_role_names(self, entries: Sequence[RoleName]) -> None:
        check_new_role_names(self.role_names(), entries)
        if entries:
            self.api.append("role_names", [to_row(e) for e in entries])

    def role_name_matches(self) -> list[RoleNameMatch]:
        return self._records("role_name_matches", RoleNameMatch)

    def append_role_name_matches(self, matches: Sequence[RoleNameMatch]) -> None:
        check_new_role_name_matches(self.role_name_matches(), matches)
        if matches:
            self.api.append("role_name_matches", [to_row(m) for m in matches])

    def source_status(self) -> list[SourceActivity]:
        return self._records("source_status", SourceActivity)

    def replace_source_status(self, rows: Sequence[SourceActivity]) -> None:
        self.api.replace_rows("source_status", [to_row(r) for r in rows])

    def alert_ids(self) -> set[str]:
        return {a.alert_id for a in self._records("alerts", Alert)}

    def append_alerts(self, alerts: Sequence[Alert]) -> None:
        check_new_alerts(self.alert_ids(), alerts)
        if alerts:
            self.api.append("alerts", [to_row(a) for a in alerts])

    def alert_finding_pairs(self) -> set[tuple[str, str]]:
        return {f.pair() for f in self._records("alert_findings", AlertFinding)}

    def append_alert_findings(self, findings: Sequence[AlertFinding]) -> None:
        check_new_alert_findings(self.alert_finding_pairs(), findings)
        if findings:
            self.api.append("alert_findings", [to_row(f) for f in findings])

    def replace_alert_suggestions(self, suggestions: Sequence[AlertSuggestion]) -> None:
        self.api.replace_rows("alert_suggestions", [to_row(s) for s in suggestions])

    def awaiting_hand_over(self) -> list[Posting]:
        queued = {i.posting_key for i in self._records("review_queue", ReviewItem)}
        return [
            p
            for p in self._records("postings", Posting)
            if p.outcome is CoarseOutcome.PASSED and p.posting_key not in queued
        ]

    def hand_over(self, items: Sequence[ReviewItem]) -> None:
        passed = {
            p.posting_key
            for p in self._records("postings", Posting)
            if p.outcome is CoarseOutcome.PASSED
        }
        queued = {i.posting_key for i in self._records("review_queue", ReviewItem)}
        for item in items:
            if item.posting_key not in passed:
                raise StorageError("only stored postings that passed can be handed over")
            if item.posting_key in queued:
                raise StorageError("posting already in the review queue")
            queued.add(item.posting_key)
        if items:
            self.api.append("review_queue", [to_row(i) for i in items])

    def active_no_gos(self) -> list[NoGo]:
        return [n for n in self._records("no_gos", NoGo) if n.status is RuleStatus.ACTIVE]

    def must_have_checks(self) -> list[MustHaveCheck]:
        return self._records("must_have_checks", MustHaveCheck)

    def append_must_have_checks(self, checks: Sequence[MustHaveCheck]) -> None:
        check_new_must_have_checks(self.must_have_checks(), checks)
        if checks:
            self.api.append("must_have_checks", [to_row(c) for c in checks])

    def alert_lookups(self) -> list[AlertLookup]:
        return self._records("alert_lookups", AlertLookup)

    def drive_times(self) -> list[DriveTime]:
        return self._records("drive_times", DriveTime)

    def append_drive_times(self, rows: Sequence[DriveTime]) -> None:
        if rows:
            self.api.append("drive_times", [to_row(r) for r in rows])

    def append_alert_lookups(self, lookups: Sequence[AlertLookup]) -> None:
        check_new_alert_lookups(self.alert_lookups(), lookups)
        if lookups:
            self.api.append("alert_lookups", [to_row(lookup) for lookup in lookups])

    def application_events(self) -> list[ApplicationEvent]:
        return self._records("application_events", ApplicationEvent)

    def append_application_events(self, events: Sequence[ApplicationEvent]) -> None:
        check_new_application_events(self.application_events(), events)
        if events:
            self.api.append("application_events", [to_row(e) for e in events])

    def recall_places(self) -> list[RecallPlace]:
        return self._records("recall_places", RecallPlace)

    def recall_probes(self) -> list[RecallProbe]:
        return self._records("recall_probes", RecallProbe)

    def append_recall_probes(self, probes: Sequence[RecallProbe]) -> None:
        check_new_recall_probes(self.recall_probes(), probes)
        if probes:
            self.api.append("recall_probes", [to_row(p) for p in probes])

    def evaluations(self) -> list[EvaluationRow]:
        return self._records("evaluations", EvaluationRow)

    def append_evaluations(self, rows: Sequence[EvaluationRow]) -> None:
        if rows:
            self.api.append("evaluations", [to_row(r) for r in rows])

    def replace_verdict_rejects(self, lines: Sequence[RejectedVerdictLine]) -> None:
        self.api.replace_rows("verdict_rejects", [to_row(line) for line in lines])

    def append_run(self, run: Run) -> None:
        self.api.append("runs", [to_row(run)])

    def run_costs(self) -> list[tuple[datetime, Decimal]]:
        """Read only start time and cost, so older rows count even if other cells changed."""
        rows = self.api.read("runs")
        if not rows or "started_at" not in rows[0] or "cost_eur" not in rows[0]:
            return []
        started, cost = rows[0].index("started_at"), rows[0].index("cost_eur")
        found = []
        for row in rows[1:]:
            try:
                found.append((datetime.fromisoformat(row[started]), Decimal(row[cost] or "0")))
            except (IndexError, ValueError, ArithmeticError):
                continue
        return found


def _cell_data(cell: Cell) -> dict[str, Any]:
    """A cell as entered: text stays text and never becomes a formula."""
    if cell == "":
        return {}
    kind = "stringValue" if isinstance(cell, str) else "numberValue"
    return {"userEnteredValue": {kind: cell}}


class GoogleSheetsApi:
    """SheetsApi backed by the Google Sheets API (Application Default Credentials)."""

    def __init__(self, spreadsheet_id: str, service: Any = None) -> None:
        if service is None:
            import google.auth
            from googleapiclient.discovery import build

            credentials, _ = google.auth.default(scopes=[SPREADSHEETS])
            service = build("sheets", "v4", credentials=credentials, cache_discovery=False)
        self._sheets = service.spreadsheets()
        self._id = spreadsheet_id

    def _meta(self) -> dict[str, Any]:
        fields = "sheets(properties(sheetId,title),protectedRanges(range(sheetId)))"
        request = self._sheets.get(spreadsheetId=self._id, fields=fields)
        result: dict[str, Any] = request.execute(num_retries=READ_RETRIES)
        return result

    def tabs(self) -> dict[str, int]:
        return {
            s["properties"]["title"]: s["properties"]["sheetId"]
            for s in self._meta().get("sheets", [])
        }

    def add_tab(self, title: str) -> int:
        request = {"requests": [{"addSheet": {"properties": {"title": title}}}]}
        reply = self._sheets.batchUpdate(spreadsheetId=self._id, body=request).execute()
        sheet_id: int = reply["replies"][0]["addSheet"]["properties"]["sheetId"]
        return sheet_id

    def delete_tab(self, sheet_id: int) -> None:
        request = {"requests": [{"deleteSheet": {"sheetId": sheet_id}}]}
        self._sheets.batchUpdate(spreadsheetId=self._id, body=request).execute()

    def read(self, tab: str) -> list[list[str]]:
        reply = (
            self._sheets.values()
            .get(
                spreadsheetId=self._id,
                range=f"'{tab}'",
                valueRenderOption="UNFORMATTED_VALUE",
                dateTimeRenderOption="FORMATTED_STRING",
            )
            .execute(num_retries=READ_RETRIES)
        )
        return [[str(cell) for cell in row] for row in reply.get("values", [])]

    def append(self, tab: str, rows: Sequence[Sequence[Cell]]) -> None:
        self._sheets.values().append(
            spreadsheetId=self._id,
            range=f"'{tab}'!A1",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": rows},
        ).execute()

    def write_header(self, tab: str, header: list[str]) -> None:
        self._sheets.values().update(
            spreadsheetId=self._id,
            range=f"'{tab}'!1:1",
            valueInputOption="RAW",
            body={"values": [header]},
        ).execute()

    def replace_rows(self, tab: str, rows: Sequence[Sequence[Cell]]) -> None:
        """Google applies all requests of one batch or none, so a failure keeps the old rows.

        The tab gets exactly the rows it needs. Clearing and appending instead
        left blank rows behind in every run, up to the size limit of a sheet.
        """
        sheet_id = self.tabs()[tab]
        size = {"sheetId": sheet_id, "gridProperties": {"rowCount": max(len(rows) + 1, MIN_ROWS)}}
        resize = {"properties": size, "fields": "gridProperties.rowCount"}
        update = {
            "range": {"sheetId": sheet_id, "startRowIndex": 1},
            "rows": [{"values": [_cell_data(cell) for cell in row]} for row in rows],
            "fields": "userEnteredValue",
        }
        requests = [{"updateSheetProperties": resize}, {"updateCells": update}]
        self._sheets.batchUpdate(spreadsheetId=self._id, body={"requests": requests}).execute(
            num_retries=READ_RETRIES
        )

    def protected_tabs(self) -> set[int]:
        return {
            pr["range"]["sheetId"]
            for s in self._meta().get("sheets", [])
            for pr in s.get("protectedRanges", [])
            if "sheetId" in pr.get("range", {})
        }

    def protect(self, sheet_id: int, description: str) -> None:
        protected = {
            "range": {"sheetId": sheet_id},
            "description": description,
            "warningOnly": True,
        }
        request = {"requests": [{"addProtectedRange": {"protectedRange": protected}}]}
        self._sheets.batchUpdate(spreadsheetId=self._id, body=request).execute()
