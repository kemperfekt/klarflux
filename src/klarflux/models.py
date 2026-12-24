"""Data models for the records Klarflux reads and writes.

Each model corresponds to one tab of the sheet contract (docs/architecture/sheet-contract.md).
Field order is column order. Models validate at the boundary: a record that does
not satisfy its model is rejected rather than stored.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from klarflux.sanitize import MAX_TEXT, clean_text

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]*$", max_length=64)]
Text = Annotated[
    str,
    BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v),
    StringConstraints(min_length=1, max_length=MAX_TEXT),
]
Url = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https?://\S+$")]
Count = Annotated[int, Field(ge=0)]
Priority = Annotated[int, Field(ge=1, le=100)]


class Record(BaseModel):
    """Common configuration: immutable, no unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# Sources


class SourceType(StrEnum):
    EMAIL_ALERT = "email_alert"
    ATS_BOARD = "ats_board"
    CAREER_PAGE = "career_page"
    PORTAL = "portal"
    CAREER_SITEMAP = "career_sitemap"


class SourceStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    REMOVED = "removed"
    NOT_SUPPORTED = "not_supported"


class SourceOrigin(StrEnum):
    CANDIDATE = "candidate"
    DISCOVERY = "discovery"


class Source(Record):
    """An entry in the source register.

    ``name`` is shown to the candidate and used as employer for postings of a
    career sitemap or a job board; ``origin`` says whether the candidate named the source or
    an AI discovery proposed it (H7); ``full_text`` says whether the source
    provides the posting text (ADR-0023); ``path_pattern`` is a glob on the
    page path, such as ``/jobs/*``, that selects the postings among the
    entries of a career sitemap (#113).
    """

    source_id: Identifier
    type: SourceType
    address: Text
    interval_days: Annotated[int, Field(ge=1)] = 1
    status: SourceStatus
    status_reason: Text | None = None
    added_on: date
    changed_on: date
    name: Text | None = None
    origin: SourceOrigin = SourceOrigin.CANDIDATE
    full_text: bool = False
    path_pattern: Text | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.type in (SourceType.CAREER_SITEMAP, SourceType.ATS_BOARD) and self.name is None:
            raise ValueError("a career sitemap or job board needs a name, used as employer")
        if self.status is SourceStatus.NOT_SUPPORTED and self.status_reason is None:
            raise ValueError("a source that is not supported needs a status_reason")
        if self.changed_on < self.added_on:
            raise ValueError("changed_on must not be before added_on")
        return self


# Rules


class RuleStrength(StrEnum):
    MUST_HAVE = "must_have"
    NICE_TO_HAVE = "nice_to_have"


class RuleTarget(StrEnum):
    TITLE = "title"
    TEXT = "text"
    LOCATION = "location"


class RuleMatch(StrEnum):
    INCLUDE = "include"
    EXCLUDE = "exclude"


class RuleStatus(StrEnum):
    PROPOSED = "proposed"
    ACTIVE = "active"
    RETIRED = "retired"


class RuleOrigin(StrEnum):
    TAKEN_OVER = "taken_over"
    CHAT = "chat"


class Rule(Record):
    """A keyword rule of coarse qualification (ADR-0013).

    Only rules with status ``active`` are applied; a rule becomes active only
    after the candidate's approval (ADR-0008).
    """

    rule_id: Identifier
    strength: RuleStrength
    target: RuleTarget
    match: RuleMatch
    keywords: Annotated[tuple[Text, ...], Field(min_length=1)]
    statement: Text
    status: RuleStatus
    origin: RuleOrigin
    added_on: date
    changed_on: date

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.changed_on < self.added_on:
            raise ValueError("changed_on must not be before added_on")
        return self


# Postings


class CoarseOutcome(StrEnum):
    PENDING = "pending"
    PASSED = "passed"
    FILTERED = "filtered"


class Posting(Record):
    """An entry in the posting inventory. Postings are never deleted (P9)."""

    posting_key: Text
    source_id: Identifier
    title: Text
    employer: Text
    url: Url
    location: Text | None = None
    found_on: date
    published_on: date | None = None
    outcome: CoarseOutcome = CoarseOutcome.PENDING
    rule_ids: tuple[Identifier, ...] = ()
    reason: Text | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.outcome is CoarseOutcome.FILTERED and (self.reason is None or not self.rule_ids):
            raise ValueError("a filtered posting needs a reason and the rules that filtered it")
        return self


class RoleFit(StrEnum):
    FITS = "fits"
    DOES_NOT_FIT = "does_not_fit"
    UNSURE = "unsure"


INVALID_REASON = "No valid answer from the model; left unsure."


class RoleFitResult(Record):
    """Role fit of one posting against one state of the role profile (ADR-0020).

    Stored separately from the posting and tied to what it was based on
    (ADR-0018): the profile version and the model that classified it.
    """

    posting_key: Text
    classified_on: date
    fit: RoleFit
    reason: Text
    new_for_you: bool = False
    model: Identifier
    profile_version: Text
    priority: Priority | None = None
    """Only written by prompt version 3 (#123) and no longer used (#125)."""
    wildcard: bool = False
    """Fits only through the wildcard of the role profile (prompt version 7, #308)."""

    @property
    def valid(self) -> bool:
        """False when the model gave no valid answer and the result was left unsure."""
        return self.reason != INVALID_REASON


class Verdict(StrEnum):
    KEEP = "keep"
    DISMISS = "dismiss"


class Decision(StrEnum):
    """What the candidate decided to do next with a posting (#128)."""

    APPLY = "apply"
    APPLY_WITH_QUESTION = "apply_with_question"
    READ_FIRST = "read_first"
    ASK_FIRST = "ask_first"


APPLY_DECISIONS = (Decision.APPLY, Decision.APPLY_WITH_QUESTION)


class Level(StrEnum):
    """A coarse level used to rank postings to apply to (#128)."""

    VERY_GOOD = "very_good"
    GOOD = "good"
    OK = "ok"


class PostingVerdict(Record):
    """The candidate's verdict on one posting, given in the chat (#94).

    Taken over from the verdict inbox by a run. Verdicts are only appended;
    with several verdicts on a posting, the latest one counts. A verdict may
    carry the candidate's decision and, for postings to apply to, the role
    level the candidate set on the card (#128).
    """

    posting_key: Text
    given_on: date
    verdict: Verdict
    reason: Text | None = None
    taken_over_on: date
    decision: Decision | None = None
    role_level: Level | None = None

    @model_validator(mode="after")
    def _decision_fits_verdict(self) -> PostingVerdict:
        if self.decision is not None and self.verdict is not Verdict.KEEP:
            raise ValueError("a decision belongs to a kept posting")
        if self.role_level is not None and self.decision not in APPLY_DECISIONS:
            raise ValueError("a role level belongs to a posting to apply to")
        return self

    def identity(
        self,
    ) -> tuple[str, date, Verdict, str | None, Decision | None, Level | None]:
        """What makes a verdict the same verdict, independent of when it was taken over."""
        return (
            self.posting_key,
            self.given_on,
            self.verdict,
            self.reason,
            self.decision,
            self.role_level,
        )


def latest_verdicts(verdicts: Sequence[PostingVerdict]) -> dict[str, PostingVerdict]:
    """The verdict that counts per posting: the latest given, later entries win ties."""
    latest: dict[str, PostingVerdict] = {}
    for verdict in verdicts:
        current = latest.get(verdict.posting_key)
        if current is None or verdict.given_on >= current.given_on:
            latest[verdict.posting_key] = verdict
    return latest


# Application status (ADR-0030, #108)


class ApplicationStatus(StrEnum):
    """What happened after the candidate's apply decision (ADR-0030)."""

    QUESTION_SENT = "question_sent"
    ANSWER_RECEIVED = "answer_received"
    APPLIED = "applied"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


PENDING_STATUSES = (ApplicationStatus.QUESTION_SENT, ApplicationStatus.ANSWER_RECEIVED)
"""Statuses that keep a posting on the shortlist; every other status takes it off."""


class ApplicationEvent(Record):
    """One application event of a posting, given in the chat (ADR-0030, #108).

    Taken over from the verdict inbox by a run and only appended; the latest
    event per posting is its application status.
    """

    posting_key: Text
    given_on: date
    status: ApplicationStatus
    note: Text | None = None
    taken_over_on: date

    def identity(self) -> tuple[str, date, ApplicationStatus, str | None]:
        """What makes an event the same event, independent of when it was taken over."""
        return (self.posting_key, self.given_on, self.status, self.note)


def latest_statuses(events: Sequence[ApplicationEvent]) -> dict[str, ApplicationStatus]:
    """The application status per posting: the latest event, later entries win ties."""
    latest: dict[str, ApplicationEvent] = {}
    for event in events:
        current = latest.get(event.posting_key)
        if current is None or event.given_on >= current.given_on:
            latest[event.posting_key] = event
    return {key: event.status for key, event in latest.items()}


class ReviewItem(Record):
    """A posting handed over to fine qualification."""

    posting_key: Text
    title: Text
    employer: Text
    location: Text | None = None
    url: Url
    found_on: date
    handed_over_on: date
    rule_ids: tuple[Identifier, ...] = ()

    @classmethod
    def from_posting(cls, posting: Posting, handed_over_on: date) -> ReviewItem:
        if posting.outcome is not CoarseOutcome.PASSED:
            raise ValueError("only postings that passed coarse qualification are handed over")
        return cls(
            posting_key=posting.posting_key,
            title=posting.title,
            employer=posting.employer,
            location=posting.location,
            url=posting.url,
            found_on=posting.found_on,
            handed_over_on=handed_over_on,
            rule_ids=posting.rule_ids,
        )


# Alerts (#195)

ALERT_LABEL_MAX = 200
AlertLabel = Annotated[
    str,
    BeforeValidator(lambda v: clean_text(v, ALERT_LABEL_MAX) if isinstance(v, str) else v),
    StringConstraints(min_length=1, max_length=ALERT_LABEL_MAX),
]


class Alert(Record):
    """A job alert of an e-mail alert source, known by the alert's own ID (#195).

    ``label`` is the alert's search text and place as stated in the first
    message that named them; LinkedIn shortens the search text in its digests.
    """

    alert_id: Identifier
    source_id: Identifier
    label: AlertLabel | None = None
    first_seen_on: date


class AlertFinding(Record):
    """A posting delivered by an alert (#195): at most one per posting and alert.

    A posting several alerts delivered has one finding per alert, so overlap
    between alerts can be counted.
    """

    posting_key: Text
    alert_id: Identifier
    first_found_on: date

    def pair(self) -> tuple[str, str]:
        return (self.posting_key, self.alert_id)


# Runs


class RunTrigger(StrEnum):
    SCHEDULED = "scheduled"
    MANUAL = "manual"


class RunStatus(StrEnum):
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"


class Run(Record):
    """An entry in the run log. Technical information only (P8)."""

    run_id: Identifier
    trigger: RunTrigger
    started_at: AwareDatetime
    finished_at: AwareDatetime
    status: RunStatus
    sources_queried: Count = 0
    postings_found: Count = 0
    postings_new: Count = 0
    postings_passed: Count = 0
    postings_filtered: Count = 0
    filtered_by_rule: dict[Identifier, Count] = Field(default_factory=dict)
    errors: Count = 0
    error_types: tuple[Identifier, ...] = ()
    cost_eur: Annotated[Decimal, Field(ge=0, decimal_places=4)] = Decimal(0)
    postings_classified: Count = 0
    verdicts_taken_over: Count = 0
    verdict_lines_invalid: Count = 0
    sources_taken_over: Count = 0
    pages_fetched: Count = 0
    pages_skipped: Count = 0
    postings_with_text: Count = 0
    board_postings: Count = 0
    board_postings_skipped: Count = 0
    shortlist_entries: Count = 0
    work_models_assessed: Count = 0
    role_names_taken_over: Count = 0
    role_names_judged: Count = 0
    role_names_proposed: Count = 0
    silent_sources: Count = 0
    failed_sources: Count = 0
    alert_findings_recorded: Count = 0
    must_have_checked: Count = 0
    must_have_conflicts: Count = 0
    must_have_without_text: Count = 0
    validation_kept_conflict: Count = 0
    validation_dismissed_checked: Count = 0
    validation_dismissed_conflict: Count = 0
    copies_dismissed_by_link: Count = 0
    copies_dismissed_by_title: Count = 0
    application_events_taken_over: Count = 0
    postings_dealt_with: Count = 0
    copies_merged: Count = 0
    must_have_excluded: Count = 0
    location_excluded: Count = 0
    alert_lookups_tried: Count = 0
    alert_lookups_found: Count = 0
    in_progress_entries: Count = 0
    recall_lines_taken_over: Count = 0
    recall_lines_invalid: Count = 0
    level_excluded: Count = 0
    waiting_for_text: Count = 0
    role_fit_excluded: Count = 0
    sample_lines_taken_over: Count = 0
    title_triage: Count = 0
    """Open postings without text in the tab ``title_triage`` (#331)."""
    judged_without_text: Count = 0
    """Postings the role fit step judged without text; the spec's target is 0 (#331)."""

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.finished_at < self.started_at:
            raise ValueError("finished_at must not be before started_at")
        if self.postings_new > self.postings_found:
            raise ValueError("postings_new must not exceed postings_found")
        if self.postings_passed + self.postings_filtered > self.postings_new:
            raise ValueError("passed and filtered postings must not exceed new postings")
        if sum(self.filtered_by_rule.values()) < self.postings_filtered:
            raise ValueError("every filtered posting must be attributed to a rule")
        return self


class WorkModelLevel(StrEnum):
    """How well a posting's work model fits the role profile (#128)."""

    VERY_GOOD = "very_good"
    GOOD = "good"
    OK = "ok"
    UNKNOWN = "unknown"


class WorkModelAssessment(Record):
    """The work model of one posting to apply to, against the role profile (#128).

    Assessed by a separate model call, stored separately and tied to what it
    was based on (ADR-0018).
    """

    posting_key: Text
    assessed_on: date
    level: WorkModelLevel
    reason: Text
    model: Identifier
    profile_version: Text


class SortedOutItem(Record):
    """An open posting the shortlist leaves out because of a no-go (#257).

    Rewritten in every run, so the candidate can see what was sorted out and
    mark a posting *keep* to bring it back (P1).
    """

    title: Text
    employer: Text
    location: Text | None = None
    reason: Text
    url: Url
    found_on: date
    posting_key: Text
    exclusion: Text
    sample_week: Text | None = None
    """ISO week when the row is in that week's sample to check (#308)."""


class TriageItem(Record):
    """An open posting without text, for the candidate's title triage (#331).

    Rewritten in every run; the candidate dismisses it or moves it to the review
    (spec *Finding postings*, behaviour 7). ``copies`` counts its other copies.
    """

    title: Text
    employer: Text
    location: Text | None = None
    url: Url
    found_on: date
    posting_key: Text
    copies: Count | None = None


class ShortlistItem(Record):
    """One open posting in the candidate's ranked application backlog (#123).

    Rewritten in every run; the rank is a proposal, the decision stays with
    the candidate (P1).
    """

    rank: Annotated[int, Field(ge=1)]
    fit: RoleFit
    priority: Priority | None = None
    title: Text
    employer: Text
    location: Text | None = None
    verdict: Verdict | None = None
    reason: Text
    url: Url
    found_on: date
    posting_key: Text
    decision: Decision | None = None
    role_level: Level | None = None
    work_model: WorkModelLevel | None = None
    role_name: Text | None = None
    status: ApplicationStatus | None = None
    copies: Annotated[int, Field(ge=1)] | None = None
    must_have: CheckResult | None = None
    """The latest must-have check; empty while no AI check of the posting exists."""
    wildcard: bool = False
    """Role fit marks the posting as a wildcard of the role profile (#308)."""


# Role names (#143)
class RoleNameOrigin(StrEnum):
    SEED = "seed"
    DISCOVERED = "discovered"


class RoleNameStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"


class RoleName(Record):
    """A role name the candidate knows, or one Klarflux discovered (#143).

    Entries are only appended; with several entries for one name (compared
    case-insensitively), the latest one counts. A name is *known* once it is in
    the list, whatever its status: approved names are used for alert
    suggestions, rejected ones are never proposed again.
    """

    name: Text
    origin: RoleNameOrigin
    status: RoleNameStatus
    example_posting_key: Text | None = None
    reason: Text | None = None
    added_on: date

    def key(self) -> str:
        return role_name_key(self.name)

    def identity(self) -> tuple[str, RoleNameOrigin, RoleNameStatus, str | None, date]:
        """What makes an entry the same entry."""
        return (self.key(), self.origin, self.status, self.example_posting_key, self.added_on)


def role_name_key(name: str) -> str:
    """Names are compared case- and space-insensitively."""
    return " ".join(name.casefold().split())


def latest_role_names(entries: Sequence[RoleName]) -> dict[str, RoleName]:
    """The entry that counts per name; later entries replace earlier ones."""
    latest: dict[str, RoleName] = {}
    for entry in entries:
        latest[entry.key()] = entry
    return latest


class RoleNameMatch(Record):
    """The role name an apply decision was matched to (#143).

    Judged once per posting by a model call. ``new`` is true when the posting
    was judged to be a role that was not yet in the list.
    """

    posting_key: Text
    judged_on: date
    role_name: Text
    new: bool
    reason: Text
    model: Identifier


class SourceActivity(Record):
    """How one active source delivered, as of one run (#9).

    Rewritten in every run, derived from the stored postings: a source counts as
    active on a day when a posting from it was found on that day. ``warning`` is
    ``failed`` when the source could not be read in this run, and ``silent``
    when a source active on at least three of the last seven days delivers
    nothing new. ``last_success_on`` is carried over from the previous status
    while a source fails or is not due.
    """

    source_id: Identifier
    name: Text | None = None
    type: SourceType
    checked_on: date
    new_this_run: Count
    active_days: Count
    last_new_on: date | None = None
    days_since_last_new: Count | None = None
    warning: Identifier | None = None
    last_attempt_on: date | None = None
    last_success_on: date | None = None
    error_type: Identifier | None = None


class AlertSuggestion(Record):
    """One suggested job alert: an approved role name at one location (#143, #65).

    Rewritten in every run. The candidate creates alerts himself (P1).
    """

    role_name: Text
    location: Text


# Must-have check (ADR-0032, #212)


class NoGoType(StrEnum):
    """The kinds of no-go the must-have check compares a posting with."""

    TECHNICAL_DEPTH = "technical_depth"
    PLATFORM_OR_DOMAIN = "platform_or_domain"
    TRAVEL = "travel"
    PRESENCE = "presence"
    REGION = "region"
    SALES = "sales"
    LANGUAGE = "language"
    CONTRACT = "contract"
    METHOD = "method"
    SALARY = "salary"


class ContractForm(StrEnum):
    """Contract forms a ``contract`` no-go can rule out."""

    FREELANCE = "freelance"
    PART_TIME = "part_time"
    WORKING_STUDENT = "working_student"
    JUNIOR = "junior"


NEEDS_VALUES = (NoGoType.TRAVEL, NoGoType.PRESENCE, NoGoType.REGION, NoGoType.LANGUAGE)
NEEDS_LIMIT = (NoGoType.TRAVEL, NoGoType.SALARY)


class NoGo(Record):
    """A no-go of the candidate, maintained in the tab ``no_gos`` (ADR-0032).

    Only no-gos with status ``active`` are applied; a no-go becomes active only
    after the candidate's approval (ADR-0008). The meaning of ``values``,
    ``limit`` and ``exception`` depends on the type (docs/architecture/sheet-contract.md):
    places of the home region for travel and presence, excluded places for
    region, accepted languages for language, excluded contract forms for
    contract; the highest travel share in percent, the salary floor in EUR per
    year, or the office days per week allowed in the ``exception`` place.
    ``drive_minutes``, for presence only, is the longest drive time by car from
    the first place of ``values``, the home place (#276); it holds for hybrid
    work, and for on-site work too unless ``drive_minutes_on_site`` sets its
    own limit (#308).
    """

    no_go_id: Identifier
    type: NoGoType
    values: tuple[Text, ...] = ()
    limit: Annotated[int, Field(ge=0)] | None = None
    exception: Text | None = None
    statement: Text
    status: RuleStatus
    added_on: date
    changed_on: date
    drive_minutes: Annotated[int, Field(ge=1)] | None = None
    drive_minutes_on_site: Annotated[int, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.changed_on < self.added_on:
            raise ValueError("changed_on must not be before added_on")
        if self.type in NEEDS_VALUES and not self.values:
            raise ValueError(f"a {self.type.value} no-go needs values")
        if self.type in NEEDS_LIMIT and self.limit is None:
            raise ValueError(f"a {self.type.value} no-go needs a limit")
        if self.type is NoGoType.CONTRACT:
            forms = {form.value for form in ContractForm}
            if not self.values or any(v not in forms for v in self.values):
                raise ValueError("a contract no-go lists contract forms to rule out")
        if self.exception is not None and self.type is not NoGoType.PRESENCE:
            raise ValueError("only a presence no-go has an exception place")
        if self.drive_minutes is not None and self.type is not NoGoType.PRESENCE:
            raise ValueError("only a presence no-go has a drive time")
        if self.drive_minutes_on_site is not None and self.drive_minutes is None:
            raise ValueError("an on-site drive time needs the drive time for hybrid work")
        return self


class CheckResult(StrEnum):
    CONFLICT = "conflict"
    UNCLEAR = "unclear"
    CLEAR = "clear"


class MustHaveCheck(Record):
    """The must-have check of one posting against the active no-gos (ADR-0032).

    Stored separately from the posting and tied to what it was based on
    (ADR-0018). ``verdict`` is the candidate's latest verdict when the posting
    was checked, for the validation against past verdicts. ``growth_area``
    names learnable requirements that are no conflict.
    """

    posting_key: Text
    checked_on: date
    result: CheckResult
    no_go_ids: tuple[Identifier, ...] = ()
    reason: Text | None = None
    growth_area: Text | None = None
    verdict: Verdict | None = None
    model: Identifier | None = None
    prompt_version: Count
    work_mode: Text | None = None
    """``on_site``, ``hybrid``, ``remote`` or ``not_stated`` as the text says; empty for
    checks without text and for checks before #308."""

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.result is CheckResult.CONFLICT and (not self.no_go_ids or self.reason is None):
            raise ValueError("a conflict needs the no-gos and a reason")
        return self


# Posting texts for alert postings from public job boards (#216)


class LookupResult(StrEnum):
    FOUND = "found"
    NOT_FOUND = "not_found"
    AMBIGUOUS = "ambiguous"
    NO_BOARD = "no_board"


LOOK_UP_AGAIN_BEFORE = date(2026, 12, 18)
"""Personio and Recruitee boards were added this day (#308): a ``no_board`` lookup from
before is made once more."""


class AlertLookup(Record):
    """The search for an alert posting on its employer's public job board (#216, H15).

    ``board`` is the board that answered, such as ``greenhouse:example``; ``url``
    is the board posting found, whose text stands in for the alert posting's.
    """

    posting_key: Text
    looked_up_on: date
    result: LookupResult
    board: Text | None = None
    url: Text | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.result is LookupResult.NO_BOARD) != (self.board is None):
            raise ValueError("every result but no_board names the board")
        if (self.result is LookupResult.FOUND) != (self.url is not None):
            raise ValueError("only a found posting has a link")
        return self


class TitleShadow(Record):
    """The AI's answer on one title of the triage, in shadow mode (#340, spike 0016).

    Without any effect: it is only compared with the candidate's later decision.
    ``hide`` is true where the AI would not have shown the posting.
    """

    posting_key: Text
    judged_on: date
    hide: bool
    reason: Text
    model: Identifier
    profile_version: Text
    prompt_version: Count


# Drive times from the home place (#276, ADR-0034)


class DriveTime(Record):
    """Where a workplace lies and how long the drive from the home place takes (#276).

    One row per place and home place (``origin``), in the system tab
    ``drive_times``. ``minutes`` is empty for a place found but not routed,
    because its straight-line distance already rules out the limit.
    """

    place: Text
    origin: Text
    looked_up_on: date
    result: LookupResult
    latitude: Annotated[float, Field(ge=-90, le=90)] | None = None
    longitude: Annotated[float, Field(ge=-180, le=180)] | None = None
    minutes: Annotated[int, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        found = self.latitude is not None and self.longitude is not None
        if (self.result is LookupResult.FOUND) != found:
            raise ValueError("only a found place has coordinates")
        if self.minutes is not None and not found:
            raise ValueError("a drive time needs a found place")
        return self


# Verdict inbox lines not taken over (#249)


class RejectReason(StrEnum):
    NOT_JSON = "not_json"
    UNEXPECTED_FIELDS = "unexpected_fields"
    INVALID_VALUE = "invalid_value"
    UNKNOWN_POSTING = "unknown_posting"
    AMBIGUOUS_LINK = "ambiguous_link"
    FUTURE_DATE = "future_date"


class RejectedVerdictLine(Record):
    """A line of the verdict inbox that was not taken over, and why (#249).

    ``content`` is the line as written, so the candidate can find and fix it;
    it lives in the sheet only, never in logs (P8).
    """

    line: Annotated[int, Field(ge=1)]
    content: Text
    reason: RejectReason
    checked_on: date


# Recall probe and field evaluation (ADR-0035, #285)


class PlaceKind(StrEnum):
    BOARD_PAGE = "board_page"
    WEB_SEARCH = "web_search"


class RecallPlace(Record):
    """One place on the fixed list the recall probe searches (ADR-0035).

    ``address`` is the page of a job board or the query of a web search. The
    candidate approves the list and every change to it, so that periods stay
    comparable; only ``active`` places are searched.
    """

    place_id: Identifier
    kind: PlaceKind
    address: Text
    status: RuleStatus
    added_on: date


class RecallResult(StrEnum):
    """Whether Klarflux showed a posting the recall probe found, or why not."""

    SHOWN = "shown"
    SORTED_OUT_TITLE_RULE = "sorted_out_title_rule"
    SORTED_OUT_ROLE_FIT = "sorted_out_role_fit"
    SORTED_OUT_MUST_HAVE = "sorted_out_must_have"
    SORTED_OUT_LOCATION = "sorted_out_location"
    SORTED_OUT_LEVEL = "sorted_out_level"
    SORTED_OUT_WAITING_FOR_TEXT = "sorted_out_waiting_for_text"
    SOURCE_NOT_DELIVERED = "source_not_delivered"
    NOT_COLLECTED = "not_collected"


WHY_FIT_MAX = 200


class RecallProbe(Record):
    """A fitting open posting the recall probe found, with the result assigned in code."""

    probed_on: date
    place_id: Identifier
    url: Url
    title: Text
    employer: Text
    location: Text | None = None
    why_fit: Annotated[Text, StringConstraints(max_length=WHY_FIT_MAX)]
    taken_over_on: date
    result: RecallResult
    posting_key: Text | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        stored = self.result not in (RecallResult.SOURCE_NOT_DELIVERED, RecallResult.NOT_COLLECTED)
        if stored != (self.posting_key is not None):
            raise ValueError("a matched result names the stored posting, and only that")
        return self


Metric = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]


class EvaluationRow(Record):
    """One measure of one touchpoint for one period, in long form (ADR-0035, section 6).

    ``subject`` is an identifier only, such as ``all`` or a place ID, never
    content. ``signal`` marks a row for attention (ADR-0035, section 7).
    """

    evaluated_on: date
    period_start: date
    period_end: date
    final: bool
    touchpoint: Identifier
    arm: Identifier
    subject: Identifier
    metric: Metric
    value: Decimal
    n: Count
    signal: Identifier | None = None
