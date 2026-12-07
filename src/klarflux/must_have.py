"""Must-have check against the candidate's no-gos, in shadow mode (ADR-0032, #212).

Two parts with a clear split (P4): a small model reads the posting text and
extracts the stated facts only — technical depth, mandatory platform or domain,
languages, travel, presence, contract, seniority, sales, method, salary — and
code compares these facts with the active no-gos from the tab ``no_gos``. The
result is ``conflict`` with the no-gos and a reason, ``unclear`` or ``clear``;
learnable requirements are recorded as a growth area.

Unknown never conflicts (P9): a fact the posting does not state never leads to
a conflict, and a posting without readable text is ``unclear``. The prompt is
code and holds no personal values; the no-gos are applied in code only. Posting
texts are passed to the model only, never stored or logged (P8). In shadow mode
the result has no effect on role fit or the shortlist.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from klarflux.ai import Model, ModelError, Prices
from klarflux.models import (
    CheckResult,
    CoarseOutcome,
    ContractForm,
    MustHaveCheck,
    NoGo,
    NoGoType,
    Posting,
    PostingVerdict,
    Source,
    Verdict,
    latest_verdicts,
)
from klarflux.rules import contains
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

PROMPT_VERSION = 1
BATCH_SIZE = 10
MAX_BATCH_TEXT = 16_000
"""Characters of posting text per batch, as for role fit (#176)."""
MAX_TOKENS = 4000
MAX_GROWTH_ITEMS = 5
DEFAULT_EXCEPTION_DAYS = 1

NO_TEXT_REASON = "No posting text could be read; not checked."

TextFor = Callable[[Posting], str | None]

SYSTEM = """You support a job search. You receive a numbered list of job postings,
each with title, employer, location and the posting text.

For each posting, extract only facts the posting states as requirements or
conditions. Do not judge whether the posting suits anyone. Use null when the
posting does not state a fact; never guess. Answer in English.

Fields:
- "technical_core": true if hands-on software development, model training or
  running infrastructure is the core of the role; false if it is not.
- "technical_experience_must": true if multi-year professional experience in
  such hands-on technical work is stated as a must.
- "technologies": technologies, tools or methods stated as required (at most 5 names).
- "platform_core_must": true if deep expertise in one specific platform or
  domain is the core must, e.g. certified consultant for a named platform or
  several years in a named regulated industry.
- "platforms": platforms or domains stated as required (at most 5 names).
- "languages_required": languages required as a must, as English language
  names, e.g. ["German", "English"]; leave out languages that are only a plus.
- "travel_share": stated travel share in percent (0-100).
- "travel_overnight": true if travel involves overnight stays, false if the
  posting says day trips only.
- "travel_scope": "regional", "national" or "international".
- "travel_area": the destinations or area of travel as stated, in a few words.
- "work_mode": "on_site", "hybrid" or "remote".
- "office_days": office days per week stated for hybrid work (0-7).
- "workplace": the place of presence as stated, in a few words.
- "residence_abroad_required": true if remote work requires living outside Germany.
- "contract": "employment" or "freelance".
- "part_time": true if the role is part-time only.
- "seniority": "working_student", "junior", "mid", "senior" or "lead".
- "sales_core": true if revenue or quota responsibility is the core of the role.
- "method_core": "classic_project_management" if classic project management
  (PMP, waterfall) is the core of the role, "process_modelling" if process
  reengineering or process modelling is the core, otherwise null.
- "salary_max": upper end of a stated annual salary range in EUR (whole number).

Do not quote the posting text beyond short names and places.

Reply with a JSON array only, one object per posting, in the given order,
with "id" and every field:
[{"id": 1, "technical_core": false, "technical_experience_must": null, "technologies": [], ...}]"""


def _short(value: object) -> object:
    return clean_text(value, 120) if isinstance(value, str) else value


ShortText = Annotated[str, BeforeValidator(_short), Field(min_length=1, max_length=120)]


class WorkMode(StrEnum):
    ON_SITE = "on_site"
    HYBRID = "hybrid"
    REMOTE = "remote"


class TravelScope(StrEnum):
    REGIONAL = "regional"
    NATIONAL = "national"
    INTERNATIONAL = "international"


class Contract(StrEnum):
    EMPLOYMENT = "employment"
    FREELANCE = "freelance"


class Seniority(StrEnum):
    WORKING_STUDENT = "working_student"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"


class MethodCore(StrEnum):
    CLASSIC_PROJECT_MANAGEMENT = "classic_project_management"
    PROCESS_MODELLING = "process_modelling"


class Facts(BaseModel):
    """The facts the model extracted from one posting; ``None`` means not stated."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: int
    technical_core: bool | None = None
    technical_experience_must: bool | None = None
    technologies: list[ShortText] = Field(default_factory=list, max_length=10)
    platform_core_must: bool | None = None
    platforms: list[ShortText] = Field(default_factory=list, max_length=10)
    languages_required: list[ShortText] = Field(default_factory=list, max_length=10)
    travel_share: Annotated[int, Field(ge=0, le=100)] | None = None
    travel_overnight: bool | None = None
    travel_scope: TravelScope | None = None
    travel_area: ShortText | None = None
    work_mode: WorkMode | None = None
    office_days: Annotated[int, Field(ge=0, le=7)] | None = None
    workplace: ShortText | None = None
    residence_abroad_required: bool | None = None
    contract: Contract | None = None
    part_time: bool | None = None
    seniority: Seniority | None = None
    sales_core: bool | None = None
    method_core: MethodCore | None = None
    salary_max: Annotated[int, Field(ge=0)] | None = None


# Comparison in code


@dataclass(frozen=True)
class Finding:
    """What one no-go says about one posting."""

    result: CheckResult
    reason: str | None = None


CLEAR = Finding(CheckResult.CLEAR)


def _in(text: str | None, places: Iterable[str]) -> bool:
    return bool(text) and any(contains(text or "", place) for place in places)


def _technical_depth(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.technical_core and facts.technical_experience_must:
        return Finding(
            CheckResult.CONFLICT,
            "Hands-on technical work is the core and multi-year experience in it is a must.",
        )
    return CLEAR


def _platform_or_domain(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.platform_core_must:
        return Finding(
            CheckResult.CONFLICT,
            "Deep expertise in a specific platform or domain is the core must.",
        )
    return CLEAR


def _travel(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    share, limit = facts.travel_share, no_go.limit or 0
    if share is None or share <= limit:
        return CLEAR
    if facts.travel_overnight:
        return Finding(CheckResult.CONFLICT, f"Travel share of {share} % with overnight stays.")
    if facts.travel_scope in (TravelScope.NATIONAL, TravelScope.INTERNATIONAL):
        return Finding(
            CheckResult.CONFLICT, f"Travel share of {share} %, {facts.travel_scope.value}."
        )
    if facts.travel_overnight is False and _in(facts.travel_area, no_go.values):
        return CLEAR
    return Finding(
        CheckResult.UNCLEAR,
        f"Travel share of {share} %; destinations or overnight stays not stated.",
    )


def _presence(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.residence_abroad_required:
        return Finding(CheckResult.CONFLICT, "Remote work requires residence abroad.")
    if facts.work_mode not in (WorkMode.ON_SITE, WorkMode.HYBRID):
        return CLEAR
    place = facts.workplace or posting.location
    if not place:
        return Finding(CheckResult.UNCLEAR, "Place of presence not stated.")
    if _in(place, no_go.values):
        return CLEAR
    if no_go.exception and _in(place, (no_go.exception,)):
        allowed = no_go.limit if no_go.limit is not None else DEFAULT_EXCEPTION_DAYS
        if facts.work_mode is WorkMode.HYBRID and facts.office_days is None:
            return Finding(CheckResult.UNCLEAR, "Office days per week not stated.")
        days = facts.office_days if facts.work_mode is WorkMode.HYBRID else 5
        if days is not None and days <= allowed:
            return CLEAR
        return Finding(CheckResult.CONFLICT, f"{days} office days per week at the nearby place.")
    return Finding(
        CheckResult.CONFLICT, f"{facts.work_mode.value.replace('_', '-')} outside the home region."
    )


def _region(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if _in(facts.workplace, no_go.values) or _in(posting.location, no_go.values):
        return Finding(CheckResult.CONFLICT, "Workplace in an excluded region.")
    return CLEAR


def _sales(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.sales_core:
        return Finding(CheckResult.CONFLICT, "Revenue or quota responsibility is the core.")
    return CLEAR


def _language(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    accepted = {v.casefold() for v in no_go.values}
    other = [lang for lang in facts.languages_required if lang.casefold() not in accepted]
    if other:
        return Finding(CheckResult.CONFLICT, f"Requires {', '.join(other)} as a must.")
    return CLEAR


def _contract(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    ruled_out = {ContractForm(v) for v in no_go.values}
    found = []
    if ContractForm.FREELANCE in ruled_out and facts.contract is Contract.FREELANCE:
        found.append("freelance")
    if ContractForm.PART_TIME in ruled_out and facts.part_time:
        found.append("part-time")
    if ContractForm.WORKING_STUDENT in ruled_out and facts.seniority is Seniority.WORKING_STUDENT:
        found.append("working student")
    if ContractForm.JUNIOR in ruled_out and facts.seniority is Seniority.JUNIOR:
        found.append("junior")
    if found:
        return Finding(CheckResult.CONFLICT, f"Contract form: {', '.join(found)}.")
    return CLEAR


def _method(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.method_core is MethodCore.CLASSIC_PROJECT_MANAGEMENT:
        return Finding(CheckResult.CONFLICT, "Classic project management is the core.")
    if facts.method_core is MethodCore.PROCESS_MODELLING:
        return Finding(CheckResult.CONFLICT, "Process reengineering or modelling is the core.")
    return CLEAR


def _salary(facts: Facts, no_go: NoGo, posting: Posting) -> Finding:
    if facts.salary_max is not None and no_go.limit is not None and facts.salary_max < no_go.limit:
        return Finding(CheckResult.CONFLICT, "Stated salary range below the floor.")
    return CLEAR


JUDGES: dict[NoGoType, Callable[[Facts, NoGo, Posting], Finding]] = {
    NoGoType.TECHNICAL_DEPTH: _technical_depth,
    NoGoType.PLATFORM_OR_DOMAIN: _platform_or_domain,
    NoGoType.TRAVEL: _travel,
    NoGoType.PRESENCE: _presence,
    NoGoType.REGION: _region,
    NoGoType.SALES: _sales,
    NoGoType.LANGUAGE: _language,
    NoGoType.CONTRACT: _contract,
    NoGoType.METHOD: _method,
    NoGoType.SALARY: _salary,
}


@dataclass(frozen=True)
class Comparison:
    result: CheckResult
    no_go_ids: tuple[str, ...] = ()
    reason: str | None = None
    growth_area: str | None = None


def compare(facts: Facts, no_gos: Sequence[NoGo], posting: Posting) -> Comparison:
    """Compare extracted facts with the no-gos: any conflict wins, then any unclear."""
    findings = [(n, JUDGES[n.type](facts, n, posting)) for n in no_gos]
    for result in (CheckResult.CONFLICT, CheckResult.UNCLEAR):
        hits = [(n, f) for n, f in findings if f.result is result]
        if hits:
            return Comparison(
                result,
                tuple(n.no_go_id for n, _ in hits),
                " ".join(f.reason for _, f in hits if f.reason),
                growth_area(facts, findings),
            )
    return Comparison(CheckResult.CLEAR, growth_area=growth_area(facts, findings))


def growth_area(facts: Facts, findings: Sequence[tuple[NoGo, Finding]]) -> str | None:
    """Required technologies, platforms or domains that are no conflict: learnable."""
    conflicting = {n.type for n, f in findings if f.result is CheckResult.CONFLICT}
    names: list[str] = []
    if NoGoType.TECHNICAL_DEPTH not in conflicting:
        names += facts.technologies
    if NoGoType.PLATFORM_OR_DOMAIN not in conflicting:
        names += facts.platforms
    unique = list(dict.fromkeys(names))[:MAX_GROWTH_ITEMS]
    return "; ".join(unique) or None


# Extraction by the model


def build_prompt(postings: Sequence[Posting], texts: Sequence[str]) -> str:
    lines = []
    for i, (p, text) in enumerate(zip(postings, texts, strict=True), 1):
        lines.append(f"{i}. {p.title} | {p.employer} | {p.location or 'unknown'}")
        lines.append(f"   Text: {text}")
    return "Postings:\n" + "\n".join(lines)


def parse_facts(text: str, count: int) -> dict[int, Facts]:
    """Valid facts by posting number; anything malformed is left out."""
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return {}
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    facts: dict[int, Facts] = {}
    if not isinstance(items, list):
        return facts
    for item in items:
        try:
            answer = Facts.model_validate(item)
        except ValidationError:
            continue
        if 1 <= answer.id <= count and answer.id not in facts:
            facts[answer.id] = answer
    return facts


@dataclass
class Checking:
    """Outcome of checking a list of postings: results and technical figures only."""

    results: list[MustHaveCheck] = field(default_factory=list)
    calls: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    without_text: int = 0
    cost_eur: Decimal = Decimal(0)
    stopped_by_cap: bool = False


def check(
    postings: Sequence[Posting],
    no_gos: Sequence[NoGo],
    model_factory: Callable[[], Model],
    today: date,
    prices: Prices,
    max_cost_eur: Decimal,
    text_for: TextFor,
    verdicts: Mapping[str, PostingVerdict] | None = None,
) -> Checking:
    """Check postings in order, within the cost cap.

    Texts are read one by one; a posting without text is ``unclear`` without a
    model call. An answer that does not validate stores nothing, so the posting
    is checked again in a later run.
    """
    outcome = Checking()
    latest = verdicts or {}
    model: Model | None = None
    batch: list[Posting] = []
    texts: list[str] = []

    def verdict_of(posting: Posting) -> Verdict | None:
        given = latest.get(posting.posting_key)
        return given.verdict if given else None

    def flush() -> None:
        nonlocal model
        if not batch:
            return
        if model is None:
            model = model_factory()
        try:
            completion = model.complete(SYSTEM, build_prompt(batch, texts), MAX_TOKENS)
        except ModelError as error:
            outcome.failures[error.kind] += 1
            return
        outcome.calls += 1
        outcome.cost_eur += prices.cost(completion)
        answers = parse_facts(completion.text, len(batch))
        if len(answers) < len(batch):
            outcome.failures["must-have-invalid-answer"] += len(batch) - len(answers)
        name = model.name.replace("@", "-").replace(".", "-").lower()
        for number, posting in enumerate(batch, 1):
            facts = answers.get(number)
            if facts is None:
                continue
            found = compare(facts, no_gos, posting)
            outcome.results.append(
                MustHaveCheck(
                    posting_key=posting.posting_key,
                    checked_on=today,
                    result=found.result,
                    no_go_ids=found.no_go_ids,
                    reason=found.reason,
                    growth_area=found.growth_area,
                    verdict=verdict_of(posting),
                    model=name,
                    prompt_version=PROMPT_VERSION,
                )
            )

    size = 0
    for posting in postings:
        if outcome.cost_eur >= max_cost_eur:
            outcome.stopped_by_cap = True
            break
        text = text_for(posting)
        if not text or not text.strip():
            outcome.without_text += 1
            outcome.results.append(
                MustHaveCheck(
                    posting_key=posting.posting_key,
                    checked_on=today,
                    result=CheckResult.UNCLEAR,
                    reason=NO_TEXT_REASON,
                    verdict=verdict_of(posting),
                    prompt_version=PROMPT_VERSION,
                )
            )
            continue
        if batch and (len(batch) >= BATCH_SIZE or size + len(text) > MAX_BATCH_TEXT):
            flush()
            batch, texts, size = [], [], 0
        batch.append(posting)
        texts.append(text)
        size += len(text)
    if not outcome.stopped_by_cap:
        flush()
    return outcome


# Validation against past verdicts


@dataclass(frozen=True)
class Validation:
    """How the checks agree with the candidate's latest verdicts (#212)."""

    kept_conflict: int = 0
    dismissed_checked: int = 0
    dismissed_conflict: int = 0


def validate(checks: Sequence[MustHaveCheck], verdicts: Sequence[PostingVerdict]) -> Validation:
    """Latest check per posting against the latest verdict; checks without text do not count."""
    latest_check: dict[str, MustHaveCheck] = {}
    for c in checks:
        latest_check[c.posting_key] = c
    latest = latest_verdicts(verdicts)
    kept_conflict = dismissed_checked = dismissed_conflict = 0
    for key, c in latest_check.items():
        given = latest.get(key)
        if given is None or c.model is None:
            continue
        conflict = c.result is CheckResult.CONFLICT
        if given.verdict is Verdict.KEEP and conflict:
            kept_conflict += 1
        elif given.verdict is Verdict.DISMISS:
            dismissed_checked += 1
            dismissed_conflict += conflict
    return Validation(kept_conflict, dismissed_checked, dismissed_conflict)


# Step of the daily run


@dataclass
class MustHaveStep:
    """Outcome of the must-have step of a run: technical figures and notices only."""

    checked: int = 0
    conflicts: int = 0
    without_text: int = 0
    cost_eur: Decimal = Decimal(0)
    validation: Validation = field(default_factory=Validation)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


NOTICE_NOT_STARTED = (
    "Must-have check not started: set KLARFLUX_MUST_HAVE_SINCE to the first day to check."
)
NOTICE_NO_GOS = "Must-have check skipped: the tab no_gos has no active no-gos."
NOTICE_NO_MODEL = "Must-have check: AI model not configured; postings with text follow later."
NOTICE_CAP = "Must-have check limit reached; remaining postings follow in the next runs."
NOTICE_KEPT_CONFLICT = (
    "Must-have check marks kept postings as conflict; see validation_kept_conflict."
)


def to_check(
    postings: Sequence[Posting],
    checks: Sequence[MustHaveCheck],
    verdicts: Mapping[str, PostingVerdict],
    since: date,
) -> list[Posting]:
    """New postings found since the start date, newest first, then postings with a verdict.

    Postings filtered by a keyword rule and postings already checked are left out.
    """
    checked = {c.posting_key for c in checks}
    candidates = [
        p
        for p in reversed(postings)
        if p.outcome is not CoarseOutcome.FILTERED and p.posting_key not in checked
    ]
    new = [p for p in candidates if p.found_on >= since]
    taken = {p.posting_key for p in new}
    judged = [p for p in candidates if p.posting_key in verdicts and p.posting_key not in taken]
    return new + judged


def _number(env: Mapping[str, str], name: str, default: int) -> int:
    """A whole number from the environment; empty or invalid gives the default."""
    try:
        return int(env.get(name) or default)
    except ValueError:
        return default


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> MustHaveStep:
    """Check new postings and postings with a verdict; never fails the run."""
    step = MustHaveStep()
    try:
        since = date.fromisoformat(env.get("KLARFLUX_MUST_HAVE_SINCE", "").strip())
    except ValueError:
        step.notices.append(NOTICE_NOT_STARTED)
        return step
    try:
        no_gos = storage.active_no_gos()
        verdicts = storage.verdicts()
        checks = storage.must_have_checks()
        todo = to_check(storage.all_postings(), checks, latest_verdicts(verdicts), since)
        sources = {s.source_id: s for s in storage.active_sources()}
    except Exception:
        step.errors["must-have-unreadable"] += 1
        return step
    if not no_gos:
        step.notices.append(NOTICE_NO_GOS)
        return step

    def text_for(posting: Posting) -> str | None:
        source = sources.get(posting.source_id)
        if source is None or text_reader is None:
            return None
        try:
            return text_reader(source, posting.url)
        except Exception:
            return None

    limit = _number(env, "KLARFLUX_MUST_HAVE_MAX_POSTINGS", 100)
    try:
        outcome = check(
            todo[:limit],
            no_gos,
            model_factory,
            today,
            Prices.from_env(),
            max_cost_eur=Decimal(env.get("KLARFLUX_MUST_HAVE_MAX_COST_EUR") or "0.20"),
            text_for=text_for,
            verdicts=latest_verdicts(verdicts),
        )
    except ModelError:
        step.notices.append(NOTICE_NO_MODEL)
        return step
    try:
        storage.append_must_have_checks(outcome.results)
    except Exception:
        step.errors["must-have-unwritable"] += 1
        return step
    step.checked = len(outcome.results)
    step.conflicts = sum(1 for r in outcome.results if r.result is CheckResult.CONFLICT)
    step.without_text = outcome.without_text
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    if outcome.stopped_by_cap or len(todo) > limit:
        step.notices.append(NOTICE_CAP)
    step.validation = validate([*checks, *outcome.results], verdicts)
    if step.validation.kept_conflict:
        step.notices.append(NOTICE_KEPT_CONFLICT)
    return step
