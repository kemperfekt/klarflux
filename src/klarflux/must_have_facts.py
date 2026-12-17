"""Facts a posting states and their comparison with the no-gos, in code (ADR-0032, #212).

The model extracts the facts (``klarflux.must_have``); this module compares
them with the active no-gos. Unknown never conflicts (P9): a fact the posting
does not state never leads to a conflict. Learnable requirements are recorded
as a growth area. The no-gos are applied in code only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Protocol

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from klarflux.models import CheckResult, ContractForm, NoGo, NoGoType, Posting
from klarflux.rules import contains
from klarflux.sanitize import clean_text

MAX_GROWTH_ITEMS = 5
DEFAULT_EXCEPTION_DAYS = 1


class Nearby(Protocol):
    """Whether a place lies within the drive time of the ``presence`` no-go (#276).

    ``minutes`` is the limit to compare with, by default the hybrid limit (#308).
    ``None`` means not known (not looked up yet, not found, or not routable).
    """

    def __call__(self, place: str, minutes: int | None = None, /) -> bool | None: ...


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


def _presence(facts: Facts, no_go: NoGo, posting: Posting, nearby: Nearby | None = None) -> Finding:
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
    mode = facts.work_mode.value.replace("_", "-")
    if nearby is not None and no_go.drive_minutes is not None:
        minutes = no_go.drive_minutes
        if facts.work_mode is WorkMode.ON_SITE and no_go.drive_minutes_on_site is not None:
            minutes = no_go.drive_minutes_on_site
        near = nearby(place, minutes)
        if near is None and posting.location and place != posting.location:
            near = nearby(posting.location, minutes)
        if near is None:
            return Finding(CheckResult.UNCLEAR, "Drive time to the place of presence not known.")
        if near:
            return CLEAR
        return Finding(
            CheckResult.CONFLICT,
            f"{mode} more than {minutes} minutes by car from home.",
        )
    return Finding(CheckResult.CONFLICT, f"{mode} outside the home region.")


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


def compare(
    facts: Facts, no_gos: Sequence[NoGo], posting: Posting, nearby: Nearby | None = None
) -> Comparison:
    """Compare extracted facts with the no-gos: any conflict wins, then any unclear.

    ``nearby`` answers from stored drive times for the ``presence`` no-go (#276).
    """

    def judge(no_go: NoGo) -> Finding:
        if no_go.type is NoGoType.PRESENCE:
            return _presence(facts, no_go, posting, nearby)
        return JUDGES[no_go.type](facts, no_go, posting)

    findings = [(n, judge(n)) for n in no_gos]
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
