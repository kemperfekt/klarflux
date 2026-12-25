"""Storage interface.

The rest of Klarflux talks to storage only through :class:`Storage` (P6), so that
Google Sheets can later be replaced by a database or a service. The in-memory
implementation serves tests and dry runs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from klarflux.models import (
    LOOK_UP_AGAIN_BEFORE,
    Alert,
    AlertFinding,
    AlertLookup,
    AlertSuggestion,
    ApplicationEvent,
    CoarseOutcome,
    DriveTime,
    EvaluationRow,
    LookupResult,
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
    latest_verdicts,
)


class StorageError(Exception):
    """A write was rejected because it would violate the sheet contract."""


class Storage(Protocol):
    """What Klarflux needs from storage, independent of the technology behind it."""

    def active_sources(self) -> list[Source]:
        """Sources with status ``active``."""
        ...

    def all_sources(self) -> list[Source]:
        """Every source in the register, whatever its status."""
        ...

    def source_ids(self) -> set[str]:
        """Identifiers of every source in the register, whatever its status."""
        ...

    def append_sources(self, sources: Sequence[Source]) -> None:
        """Add new sources to the register. Known identifiers are rejected."""
        ...

    def active_rules(self) -> list[Rule]:
        """Rules with status ``active``."""
        ...

    def known_posting_keys(self) -> set[str]:
        """Keys of all postings ever stored, including filtered ones."""
        ...

    def append_postings(self, postings: Sequence[Posting]) -> None:
        """Add new postings to the posting inventory. Known keys are rejected."""
        ...

    def awaiting_hand_over(self) -> list[Posting]:
        """Stored postings that passed coarse qualification but are not in the review queue."""
        ...

    def hand_over(self, items: Sequence[ReviewItem]) -> None:
        """Add postings that passed coarse qualification to the review queue."""
        ...

    def all_postings(self) -> list[Posting]:
        """Every valid posting in the inventory, oldest first."""
        ...

    def role_fit_keys(self) -> set[str]:
        """Posting keys that already have a role fit result."""
        ...

    def all_role_fits(self) -> list[RoleFitResult]:
        """Every valid role fit result, in the order appended; the latest per posting counts."""
        ...

    def append_role_fits(self, results: Sequence[RoleFitResult]) -> None:
        """Append role fit results; a posting key gets at most one valid result per day."""
        ...

    def replace_shortlist(self, items: Sequence[ShortlistItem]) -> None:
        """Replace the whole shortlist with the given entries (#123)."""
        ...

    def replace_in_progress(self, items: Sequence[ShortlistItem]) -> None:
        """Replace the tab of kept postings (#280)."""
        ...

    def replace_sorted_out(self, items: Sequence[SortedOutItem]) -> None:
        """Replace the tab of postings sorted out by a no-go (#257)."""
        ...

    def replace_title_triage(self, items: Sequence[TriageItem]) -> None:
        """Replace the tab of postings without text for the title triage (#331)."""
        ...

    def triage_items(self) -> list[TriageItem]:
        """The rows of the title triage as last written."""
        ...

    def title_shadows(self) -> list[TitleShadow]:
        """Every shadow answer on a title, in the order appended (#340)."""
        ...

    def append_title_shadows(self, rows: Sequence[TitleShadow]) -> None:
        """Append shadow answers; a posting is judged once."""
        ...

    def all_work_models(self) -> list[WorkModelAssessment]:
        """Every valid work model assessment (#128)."""
        ...

    def append_work_models(self, assessments: Sequence[WorkModelAssessment]) -> None:
        """Append work model assessments; a posting is assessed at most once."""
        ...

    def verdicts(self) -> list[PostingVerdict]:
        """Every valid verdict stored, in the order taken over."""
        ...

    def append_verdicts(self, verdicts: Sequence[PostingVerdict]) -> None:
        """Append verdicts; the same verdict is stored at most once."""
        ...

    def role_names(self) -> list[RoleName]:
        """Every valid role name entry, in the order appended (#143)."""
        ...

    def append_role_names(self, entries: Sequence[RoleName]) -> None:
        """Append role name entries; the same entry is stored at most once."""
        ...

    def role_name_matches(self) -> list[RoleNameMatch]:
        """Every valid role name match (#143)."""
        ...

    def append_role_name_matches(self, matches: Sequence[RoleNameMatch]) -> None:
        """Append matches; a posting is matched at most once."""
        ...

    def replace_alert_suggestions(self, suggestions: Sequence[AlertSuggestion]) -> None:
        """Replace all alert suggestions (#143)."""
        ...

    def source_status(self) -> list[SourceActivity]:
        """The source status as written by the previous run (#9)."""
        ...

    def replace_source_status(self, rows: Sequence[SourceActivity]) -> None:
        """Replace all rows of the source status (#9)."""
        ...

    def alert_ids(self) -> set[str]:
        """IDs of every alert stored (#195)."""
        ...

    def append_alerts(self, alerts: Sequence[Alert]) -> None:
        """Add alerts not seen before; known IDs are rejected (#195)."""
        ...

    def alert_finding_pairs(self) -> set[tuple[str, str]]:
        """(posting key, alert ID) of every alert finding stored (#195)."""
        ...

    def append_alert_findings(self, findings: Sequence[AlertFinding]) -> None:
        """Add alert findings; a posting and alert pair is stored at most once (#195)."""
        ...

    def active_no_gos(self) -> list[NoGo]:
        """No-gos with status ``active`` (ADR-0032)."""
        ...

    def must_have_checks(self) -> list[MustHaveCheck]:
        """Every valid must-have check, in the order appended (ADR-0032)."""
        ...

    def append_must_have_checks(self, checks: Sequence[MustHaveCheck]) -> None:
        """Append must-have checks: one per posting and day, and one with text after one without."""
        ...

    def alert_lookups(self) -> list[AlertLookup]:
        """Every valid alert lookup, in the order appended (#216)."""
        ...

    def drive_times(self) -> list[DriveTime]:
        """Every valid drive time lookup, in the order appended (#276)."""
        ...

    def append_drive_times(self, rows: Sequence[DriveTime]) -> None:
        """Append drive time lookups (#276)."""
        ...

    def append_alert_lookups(self, lookups: Sequence[AlertLookup]) -> None:
        """Append alert lookups; a posting is looked up once."""
        ...

    def application_events(self) -> list[ApplicationEvent]:
        """Every valid application event, in the order appended (ADR-0030)."""
        ...

    def append_application_events(self, events: Sequence[ApplicationEvent]) -> None:
        """Append application events; the same event is stored at most once."""
        ...

    def replace_verdict_rejects(self, lines: Sequence[RejectedVerdictLine]) -> None:
        """Replace the list of verdict inbox lines not taken over (#249)."""
        ...

    def recall_places(self) -> list[RecallPlace]:
        """Every valid place of the recall probe, of any status (ADR-0035, #285)."""
        ...

    def recall_probes(self) -> list[RecallProbe]:
        """Every recall probe line taken over, in the order appended (#285)."""
        ...

    def append_recall_probes(self, probes: Sequence[RecallProbe]) -> None:
        """Append recall probe lines; the same line is stored at most once."""
        ...

    def evaluations(self) -> list[EvaluationRow]:
        """Every field evaluation row, in the order appended (ADR-0035, section 6)."""
        ...

    def append_evaluations(self, rows: Sequence[EvaluationRow]) -> None:
        """Append field evaluation rows (ADR-0035, section 6)."""
        ...

    def append_run(self, run: Run) -> None:
        """Add an entry to the run log."""
        ...

    def run_costs(self) -> list[tuple[datetime, Decimal]]:
        """Start time and AI cost of every run log row that has both (#23)."""
        ...


@dataclass
class InMemoryStorage:
    """Storage held in memory, for tests and dry runs."""

    sources: list[Source] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    postings: list[Posting] = field(default_factory=list)
    review_queue: list[ReviewItem] = field(default_factory=list)
    runs: list[Run] = field(default_factory=list)
    role_fits: list[RoleFitResult] = field(default_factory=list)
    stored_verdicts: list[PostingVerdict] = field(default_factory=list)
    shortlist: list[ShortlistItem] = field(default_factory=list)
    in_progress: list[ShortlistItem] = field(default_factory=list)
    sorted_out: list[SortedOutItem] = field(default_factory=list)
    title_triage: list[TriageItem] = field(default_factory=list)
    shadows: list[TitleShadow] = field(default_factory=list)
    work_models: list[WorkModelAssessment] = field(default_factory=list)
    stored_role_names: list[RoleName] = field(default_factory=list)
    matches: list[RoleNameMatch] = field(default_factory=list)
    alert_suggestions: list[AlertSuggestion] = field(default_factory=list)
    status_rows: list[SourceActivity] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    alert_findings: list[AlertFinding] = field(default_factory=list)
    no_gos: list[NoGo] = field(default_factory=list)
    checks: list[MustHaveCheck] = field(default_factory=list)
    lookups: list[AlertLookup] = field(default_factory=list)
    drive_time_rows: list[DriveTime] = field(default_factory=list)
    verdict_rejects: list[RejectedVerdictLine] = field(default_factory=list)
    events: list[ApplicationEvent] = field(default_factory=list)
    places: list[RecallPlace] = field(default_factory=list)
    probes: list[RecallProbe] = field(default_factory=list)
    evaluation_rows: list[EvaluationRow] = field(default_factory=list)

    def active_sources(self) -> list[Source]:
        return [s for s in self.sources if s.status is SourceStatus.ACTIVE]

    def all_sources(self) -> list[Source]:
        return list(self.sources)

    def source_ids(self) -> set[str]:
        return {s.source_id for s in self.sources}

    def append_sources(self, sources: Sequence[Source]) -> None:
        check_new_sources(self.source_ids(), sources)
        self.sources.extend(sources)

    def active_rules(self) -> list[Rule]:
        return [r for r in self.rules if r.status is RuleStatus.ACTIVE]

    def known_posting_keys(self) -> set[str]:
        return {p.posting_key for p in self.postings}

    def append_postings(self, postings: Sequence[Posting]) -> None:
        keys = [p.posting_key for p in postings]
        if len(set(keys)) != len(keys):
            raise StorageError("duplicate posting keys in one write")
        if self.known_posting_keys().intersection(keys):
            raise StorageError("posting key already stored")
        self.postings.extend(postings)

    def awaiting_hand_over(self) -> list[Posting]:
        queued = {i.posting_key for i in self.review_queue}
        return [
            p
            for p in self.postings
            if p.outcome is CoarseOutcome.PASSED and p.posting_key not in queued
        ]

    def hand_over(self, items: Sequence[ReviewItem]) -> None:
        passed = {p.posting_key for p in self.postings if p.outcome is CoarseOutcome.PASSED}
        queued = {i.posting_key for i in self.review_queue}
        for item in items:
            if item.posting_key not in passed:
                raise StorageError("only stored postings that passed can be handed over")
            if item.posting_key in queued:
                raise StorageError("posting already in the review queue")
            queued.add(item.posting_key)
        self.review_queue.extend(items)

    def all_postings(self) -> list[Posting]:
        return list(self.postings)

    def role_fit_keys(self) -> set[str]:
        return {r.posting_key for r in self.role_fits}

    def all_role_fits(self) -> list[RoleFitResult]:
        return list(self.role_fits)

    def append_role_fits(self, results: Sequence[RoleFitResult]) -> None:
        check_new_role_fits(self.role_fits, results)
        self.role_fits.extend(results)

    def replace_shortlist(self, items: Sequence[ShortlistItem]) -> None:
        self.shortlist = list(items)

    def replace_in_progress(self, items: Sequence[ShortlistItem]) -> None:
        self.in_progress = list(items)

    def replace_sorted_out(self, items: Sequence[SortedOutItem]) -> None:
        self.sorted_out = list(items)

    def replace_title_triage(self, items: Sequence[TriageItem]) -> None:
        self.title_triage = list(items)

    def triage_items(self) -> list[TriageItem]:
        return list(self.title_triage)

    def title_shadows(self) -> list[TitleShadow]:
        return list(self.shadows)

    def append_title_shadows(self, rows: Sequence[TitleShadow]) -> None:
        check_new_title_shadows(self.shadows, rows)
        self.shadows.extend(rows)

    def all_work_models(self) -> list[WorkModelAssessment]:
        return list(self.work_models)

    def append_work_models(self, assessments: Sequence[WorkModelAssessment]) -> None:
        check_new_work_models(self.work_models, assessments)
        self.work_models.extend(assessments)

    def verdicts(self) -> list[PostingVerdict]:
        return list(self.stored_verdicts)

    def append_verdicts(self, verdicts: Sequence[PostingVerdict]) -> None:
        check_new_verdicts(self.stored_verdicts, verdicts)
        self.stored_verdicts.extend(verdicts)

    def role_names(self) -> list[RoleName]:
        return list(self.stored_role_names)

    def append_role_names(self, entries: Sequence[RoleName]) -> None:
        check_new_role_names(self.stored_role_names, entries)
        self.stored_role_names.extend(entries)

    def role_name_matches(self) -> list[RoleNameMatch]:
        return list(self.matches)

    def append_role_name_matches(self, matches: Sequence[RoleNameMatch]) -> None:
        check_new_role_name_matches(self.matches, matches)
        self.matches.extend(matches)

    def replace_alert_suggestions(self, suggestions: Sequence[AlertSuggestion]) -> None:
        self.alert_suggestions = list(suggestions)

    def source_status(self) -> list[SourceActivity]:
        return list(self.status_rows)

    def replace_source_status(self, rows: Sequence[SourceActivity]) -> None:
        self.status_rows = list(rows)

    def alert_ids(self) -> set[str]:
        return {a.alert_id for a in self.alerts}

    def append_alerts(self, alerts: Sequence[Alert]) -> None:
        check_new_alerts(self.alert_ids(), alerts)
        self.alerts.extend(alerts)

    def alert_finding_pairs(self) -> set[tuple[str, str]]:
        return {f.pair() for f in self.alert_findings}

    def append_alert_findings(self, findings: Sequence[AlertFinding]) -> None:
        check_new_alert_findings(self.alert_finding_pairs(), findings)
        self.alert_findings.extend(findings)

    def active_no_gos(self) -> list[NoGo]:
        return [n for n in self.no_gos if n.status is RuleStatus.ACTIVE]

    def must_have_checks(self) -> list[MustHaveCheck]:
        return list(self.checks)

    def append_must_have_checks(self, checks: Sequence[MustHaveCheck]) -> None:
        check_new_must_have_checks(self.checks, checks)
        self.checks.extend(checks)

    def alert_lookups(self) -> list[AlertLookup]:
        return list(self.lookups)

    def append_alert_lookups(self, lookups: Sequence[AlertLookup]) -> None:
        check_new_alert_lookups(self.lookups, lookups)
        self.lookups.extend(lookups)

    def drive_times(self) -> list[DriveTime]:
        return list(self.drive_time_rows)

    def append_drive_times(self, rows: Sequence[DriveTime]) -> None:
        self.drive_time_rows.extend(rows)

    def application_events(self) -> list[ApplicationEvent]:
        return list(self.events)

    def append_application_events(self, events: Sequence[ApplicationEvent]) -> None:
        check_new_application_events(self.events, events)
        self.events.extend(events)

    def replace_verdict_rejects(self, lines: Sequence[RejectedVerdictLine]) -> None:
        self.verdict_rejects = list(lines)

    def recall_places(self) -> list[RecallPlace]:
        return list(self.places)

    def recall_probes(self) -> list[RecallProbe]:
        return list(self.probes)

    def append_recall_probes(self, probes: Sequence[RecallProbe]) -> None:
        check_new_recall_probes(self.probes, probes)
        self.probes.extend(probes)

    def evaluations(self) -> list[EvaluationRow]:
        return list(self.evaluation_rows)

    def append_evaluations(self, rows: Sequence[EvaluationRow]) -> None:
        self.evaluation_rows.extend(rows)

    def run_costs(self) -> list[tuple[datetime, Decimal]]:
        return [(r.started_at, r.cost_eur) for r in self.runs]

    def append_run(self, run: Run) -> None:
        if any(r.run_id == run.run_id for r in self.runs):
            raise StorageError("run id already logged")
        self.runs.append(run)


def check_new_role_fits(stored: Sequence[RoleFitResult], new: Sequence[RoleFitResult]) -> None:
    """A posting key gets at most one valid result per day; earlier results stay as
    history. A result without a valid answer does not block another try that day."""
    days = [(r.posting_key, r.classified_on) for r in new]
    if len(set(days)) != len(days) or {
        (r.posting_key, r.classified_on) for r in stored if r.valid
    }.intersection(days):
        raise StorageError("posting already classified on that day")


def check_new_work_models(
    stored: Sequence[WorkModelAssessment], new: Sequence[WorkModelAssessment]
) -> None:
    """A posting is assessed at most once."""
    keys = [a.posting_key for a in new]
    if len(set(keys)) != len(keys) or {a.posting_key for a in stored}.intersection(keys):
        raise StorageError("posting already assessed")


def check_new_verdicts(stored: Sequence[PostingVerdict], new: Sequence[PostingVerdict]) -> None:
    """Reject a write that would store the same verdict twice.

    A verdict may come again only when another one of the same day counts in
    between: the candidate changed it and changed it back.
    """
    seen = {v.identity() for v in stored}
    counting = latest_verdicts(stored)
    for v in new:
        current = counting.get(v.posting_key)
        if v.identity() in seen and (
            current is None or current.identity() == v.identity() or current.given_on != v.given_on
        ):
            raise StorageError("verdict already stored")
        seen.add(v.identity())
        if current is None or v.given_on >= current.given_on:
            counting[v.posting_key] = v


def check_new_application_events(
    stored: Sequence[ApplicationEvent], new: Sequence[ApplicationEvent]
) -> None:
    """Reject a write that would store the same application event twice."""
    identities = [e.identity() for e in new]
    if len(set(identities)) != len(identities):
        raise StorageError("duplicate application events in one write")
    if {e.identity() for e in stored}.intersection(identities):
        raise StorageError("application event already stored")


def check_new_sources(known: set[str], new: Sequence[Source]) -> None:
    """Reject a write that would store a source identifier twice."""
    ids = [s.source_id for s in new]
    if len(set(ids)) != len(ids):
        raise StorageError("duplicate source identifiers in one write")
    if known.intersection(ids):
        raise StorageError("source already in the register")


def check_new_role_names(stored: Sequence[RoleName], new: Sequence[RoleName]) -> None:
    """Reject a write that would store the same role name entry twice."""
    identities = [e.identity() for e in new]
    if len(set(identities)) != len(identities):
        raise StorageError("duplicate role name entries in one write")
    if {e.identity() for e in stored}.intersection(identities):
        raise StorageError("role name entry already stored")


def check_new_role_name_matches(
    stored: Sequence[RoleNameMatch], new: Sequence[RoleNameMatch]
) -> None:
    """A posting is matched to a role name at most once."""
    keys = [m.posting_key for m in new]
    if len(set(keys)) != len(keys) or {m.posting_key for m in stored}.intersection(keys):
        raise StorageError("posting already matched to a role name")


def check_new_alerts(known: set[str], new: Sequence[Alert]) -> None:
    """An alert ID is stored at most once (#195)."""
    ids = [a.alert_id for a in new]
    if len(set(ids)) != len(ids) or known.intersection(ids):
        raise StorageError("alert already stored")


def check_new_alert_findings(stored: set[tuple[str, str]], new: Sequence[AlertFinding]) -> None:
    """A posting and alert pair is stored at most once (#195)."""
    pairs = [f.pair() for f in new]
    if len(set(pairs)) != len(pairs) or stored.intersection(pairs):
        raise StorageError("alert finding already stored")


def check_new_must_have_checks(
    stored: Sequence[MustHaveCheck], new: Sequence[MustHaveCheck]
) -> None:
    """A posting is checked at most once per day; earlier checks stay as history.

    One exception (#352): a check without text may be followed by one with text on
    the same day, when the text of an alert posting is found after the first check.
    """
    with_text = {(c.posting_key, c.checked_on): c.model is not None for c in stored}
    for c in new:
        day, has_text = (c.posting_key, c.checked_on), c.model is not None
        if day in with_text and (with_text[day] or not has_text):
            raise StorageError("posting already checked on that day")
        with_text[day] = has_text


def _again(lookup: AlertLookup) -> bool:
    """A ``no_board`` lookup from before further boards were added is made once more."""
    return lookup.result is LookupResult.NO_BOARD and lookup.looked_up_on < LOOK_UP_AGAIN_BEFORE


def check_new_alert_lookups(stored: Sequence[AlertLookup], new: Sequence[AlertLookup]) -> None:
    """A posting is looked up once (#216)."""
    keys = [lookup.posting_key for lookup in new]
    done = {lookup.posting_key for lookup in stored if not _again(lookup)}
    if len(set(keys)) != len(keys) or done.intersection(keys):
        raise StorageError("posting already looked up")


def check_new_title_shadows(stored: Sequence[TitleShadow], new: Sequence[TitleShadow]) -> None:
    """A title is judged in shadow mode once (#340)."""
    keys = [row.posting_key for row in new]
    if len(set(keys)) != len(keys) or {row.posting_key for row in stored}.intersection(keys):
        raise StorageError("title already judged")


def probe_identity(probe: RecallProbe) -> tuple[object, ...]:
    """What makes a recall probe line the same line: day, place and link."""
    return (probe.probed_on, probe.place_id, probe.url)


def check_new_recall_probes(stored: Sequence[RecallProbe], new: Sequence[RecallProbe]) -> None:
    """Refuse a recall probe line that is already stored or twice in one write."""
    identities = [probe_identity(p) for p in new]
    if len(set(identities)) != len(identities):
        raise StorageError("duplicate recall probe lines in one write")
    if {probe_identity(p) for p in stored}.intersection(identities):
        raise StorageError("recall probe line already stored")
