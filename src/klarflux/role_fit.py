"""Role fit in shadow mode (ADR-0020, #82).

A small model classifies postings from title, employer and location — and
from the posting text where a source provides it (#105) — against the
candidate's role profile as *fits*, *does not fit* or *unsure*, with a
one-line reason and a *new for you* mark. Nothing is filtered: results are
stored next to the postings for calibration.

The prompt is code and holds no personal content; the role profile is read at
run time. Posting texts are read at classification time and passed to the
model only; they are neither stored nor logged. Answers are validated
strictly; anything that does not validate becomes *unsure* (P9). Nothing of the
content is logged (P8).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ValidationError

from klarflux.ai import Completion, Model, ModelError, Prices
from klarflux.google_drive import Document
from klarflux.locations import open_to, terms_from_env
from klarflux.models import (
    INVALID_REASON,
    Posting,
    RoleFit,
    RoleFitResult,
    Source,
    SourceType,
)
from klarflux.office_dog import mentions_office_dog
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

PROMPT_VERSION = 4
"""Version 4 restores the prompt of version 2; version 3 asked for a priority
and turned whole batches invalid (#125)."""
BATCH_SIZE = 20
MAX_BATCH_TEXT = 16_000
"""Characters of posting text per batch; long texts make batches smaller (#176)."""
MAX_TOKENS = 4000

TextFor = Callable[[Posting], str | None]
"""Gives the posting text of a posting, or ``None`` where there is none."""

SYSTEM = """You support a job search. You receive a candidate's role profile and a
numbered list of job postings, each with title, employer and location. Some
postings also carry the posting text.

For each posting, judge whether the advertised role roughly fits the role
profile. Judge the role, not the employer: the employer's culture cannot be
known from a title. Titles vary and new role types appear; judge by what the
role is likely to involve, not by matching words. Where a posting carries its
text, judge by what the text says the role involves; the title can mislead.

Answer for every posting with one of:
- "fits": the role plausibly fits the profile.
- "does_not_fit": the role clearly conflicts with the profile.
- "unsure": the information is too vague or the fit depends on details not given.
When in doubt, answer "unsure". A posting that is wrongly sorted out costs more
than one that is wrongly kept.

Set "new_for_you" to true when the role type is not mentioned in the profile but
plausibly fits what drives the candidate.

Give a reason of at most one short sentence, in English, without repeating the
title and without quoting the posting text.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "fit": "fits", "new_for_you": false, "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    fit: RoleFit
    new_for_you: bool = False
    reason: str


@dataclass
class Classification:
    results: list[RoleFitResult] = field(default_factory=list)
    calls: int = 0
    failed_calls: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    invalid: int = 0
    cost_eur: Decimal = Decimal(0)
    stopped_by_cap: bool = False
    with_text: int = 0


def build_prompt(
    profile: str,
    postings: Sequence[Posting],
    texts: Sequence[str | None] = (),
    notes: Sequence[str | None] = (),
) -> str:
    lines = []
    for i, p in enumerate(postings, 1):
        lines.append(f"{i}. {p.title} | {p.employer} | {p.location or 'unknown'}")
        note = notes[i - 1] if i <= len(notes) else None
        if note:
            lines.append(f"   {note}")
        text = texts[i - 1] if i <= len(texts) else None
        if text:
            lines.append(f"   Text: {text}")
    return "Role profile:\n" + profile.strip() + "\n\nPostings:\n" + "\n".join(lines)


def invalid_kind(completion: Completion, answers: Mapping[int, Answer]) -> str:
    """Why a batch has postings without a valid answer, without its content (P8)."""
    if completion.stop_reason == "max_tokens":
        return "truncated"
    if answers:
        return "partial"
    match = re.search(r"\[.*\]", completion.text, re.DOTALL)
    if not match:
        return "no-list"
    try:
        json.loads(match.group(0))
    except json.JSONDecodeError:
        return "json"
    return "partial"


def batches(
    postings: Sequence[Posting], text_for: TextFor | None
) -> Iterator[tuple[list[Posting], list[str | None]]]:
    """Postings with their texts in batches of at most ``BATCH_SIZE`` postings and
    ``MAX_BATCH_TEXT`` characters of text; texts are read only as batches are formed."""
    batch: list[Posting] = []
    texts: list[str | None] = []
    size = 0
    for posting in postings:
        if len(batch) >= BATCH_SIZE:
            yield batch, texts
            batch, texts, size = [], [], 0
        text = text_for(posting) if text_for else None
        length = len(text or "")
        if batch and size + length > MAX_BATCH_TEXT:
            yield batch, texts
            batch, texts, size = [], [], 0
        batch.append(posting)
        texts.append(text)
        size += length
    if batch:
        yield batch, texts


def parse_answers(text: str, count: int) -> dict[int, Answer]:
    """Valid answers by posting number; anything malformed is left out."""
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return {}
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    answers: dict[int, Answer] = {}
    if not isinstance(items, list):
        return answers
    for item in items:
        try:
            answer = Answer.model_validate(item)
        except ValidationError:
            continue
        if 1 <= answer.id <= count and answer.id not in answers and clean_text(answer.reason):
            answers[answer.id] = answer
    return answers


def classify(
    postings: Sequence[Posting],
    profile: str,
    profile_version: str,
    model: Model,
    today: date,
    prices: Prices,
    max_postings: int,
    max_cost_eur: Decimal,
    text_for: TextFor | None = None,
) -> Classification:
    """Classify up to ``max_postings`` postings in batches, within the cost cap.

    Posting texts are read as batches are formed, so pages beyond the cap are not fetched.
    """
    outcome = Classification()
    todo = list(postings)[:max_postings]
    pending = batches(todo, text_for)
    done = 0
    while done < len(todo):
        if outcome.cost_eur >= max_cost_eur:
            outcome.stopped_by_cap = True
            break
        formed = next(pending, None)
        if formed is None:
            break
        batch, texts = formed
        done += len(batch)
        try:
            completion = model.complete(SYSTEM, build_prompt(profile, batch, texts), MAX_TOKENS)
        except ModelError as error:
            outcome.failed_calls += 1
            outcome.failures[error.kind] += 1
            continue
        outcome.calls += 1
        outcome.cost_eur += prices.cost(completion)
        outcome.with_text += sum(1 for text in texts if text)
        answers = parse_answers(completion.text, len(batch))
        if len(answers) < len(batch):
            outcome.failures[f"role-fit-invalid-{invalid_kind(completion, answers)}"] += 1
        for number, posting in enumerate(batch, 1):
            answer = answers.get(number)
            if answer is None:
                outcome.invalid += 1
            outcome.results.append(
                RoleFitResult(
                    posting_key=posting.posting_key,
                    classified_on=today,
                    fit=answer.fit if answer else RoleFit.UNSURE,
                    reason=answer.reason if answer else INVALID_REASON,
                    new_for_you=answer.new_for_you if answer else False,
                    model=model.name.replace("@", "-").replace(".", "-").lower(),
                    profile_version=profile_version,
                    office_dog=mentions_office_dog(texts[number - 1]),
                )
            )
    if len(postings) > max_postings and not outcome.stopped_by_cap:
        outcome.stopped_by_cap = True
    return outcome


@dataclass
class Step:
    """Outcome of the role fit step of a run: technical figures and notices only."""

    classified: int = 0
    rechecked: int = 0
    with_text: int = 0
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


NOTICE_NO_PROFILE = "Role profile not configured: set the secret KLARFLUX_ROLE_PROFILE_ID."
NOTICE_PROFILE_UNREADABLE = (
    "Role profile could not be read: check that it is shared with the service account."
)
NOTICE_PROFILE_EMPTY = "Role profile is empty."
NOTICE_NO_MODEL = "AI model not configured: set the secret KLARFLUX_ANTHROPIC_API_KEY."
NOTICE_CAP = "Classification limit reached; remaining postings follow in the next runs."


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> Step:
    """Classify postings without role fit, newest first; never fails the run.

    ``text_reader`` gives the posting text for a posting's source and address,
    or ``None``; postings without a text are classified from the title.
    """
    step = Step()
    document_id = env.get("KLARFLUX_ROLE_PROFILE_ID", "")
    if not document_id:
        step.notices.append(NOTICE_NO_PROFILE)
        return step
    try:
        document = reader(document_id)
    except Exception:
        step.errors["role-profile-unreadable"] += 1
        step.notices.append(NOTICE_PROFILE_UNREADABLE)
        return step
    if not document.text.strip():
        step.notices.append(NOTICE_PROFILE_EMPTY)
        return step
    try:
        model = model_factory()
    except ModelError:
        step.notices.append(NOTICE_NO_MODEL)
        return step
    text_for = _text_for(storage, text_reader) if text_reader else None
    classified = storage.role_fit_keys()
    outside = _outside_region(storage, terms_from_env(env))
    newest_first = list(reversed(storage.all_postings()))
    todo = [p for p in newest_first if p.posting_key not in classified and not outside(p)]
    recheck = _to_recheck(storage, newest_first, env, today)
    todo += recheck
    outcome = classify(
        todo,
        document.text,
        document.version,
        model,
        today,
        Prices.from_env(),
        max_postings=int(env.get("KLARFLUX_ROLE_FIT_MAX_POSTINGS", "100")),
        max_cost_eur=Decimal(env.get("KLARFLUX_ROLE_FIT_MAX_COST_EUR", "0.50")),
        text_for=text_for,
    )
    storage.append_role_fits(outcome.results)
    step.classified = len(outcome.results)
    again = {p.posting_key for p in recheck}
    step.rechecked = sum(1 for r in outcome.results if r.posting_key in again)
    step.with_text = outcome.with_text
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    if outcome.invalid:
        step.errors["role-fit-invalid-answer"] += outcome.invalid
    if outcome.stopped_by_cap:
        step.notices.append(NOTICE_CAP)
    return step


def _to_recheck(
    storage: Storage, postings: Sequence[Posting], env: Mapping[str, str], today: date
) -> list[Posting]:
    """Remote job board postings left unsure before a date, classified once more (#174).

    A result given on or after ``KLARFLUX_ROLE_FIT_RECHECK_BEFORE`` is never
    rechecked, and nothing is rechecked before that date has come, so every
    posting is rechecked at most once per date set.
    """
    try:
        before = date.fromisoformat(env.get("KLARFLUX_ROLE_FIT_RECHECK_BEFORE", "").strip())
    except ValueError:
        return []
    if before > today:
        return []
    try:
        portals = {s.source_id for s in storage.active_sources() if s.type is SourceType.PORTAL}
        latest: dict[str, RoleFitResult] = {}
        for result in storage.all_role_fits():
            latest[result.posting_key] = result
    except Exception:
        return []
    return [
        p
        for p in postings
        if p.source_id in portals
        and p.posting_key in latest
        and latest[p.posting_key].fit is RoleFit.UNSURE
        and latest[p.posting_key].classified_on < before
    ]


def _outside_region(storage: Storage, terms: tuple[str, ...]) -> Callable[[Posting], bool]:
    """Job board postings located outside the candidate's region are not classified (#172)."""
    try:
        boards = {s.source_id for s in storage.active_sources() if s.type is SourceType.ATS_BOARD}
    except Exception:
        boards = set()

    def outside(posting: Posting) -> bool:
        return posting.source_id in boards and not open_to(posting.location, terms)

    return outside


def _text_for(storage: Storage, reader: Callable[[Source, str], str | None]) -> TextFor | None:
    """Reads texts for postings of active sources; the reader decides per source type."""
    try:
        sources = {s.source_id: s for s in storage.active_sources()}
    except Exception:
        return None

    def text_for(posting: Posting) -> str | None:
        source = sources.get(posting.source_id)
        return reader(source, posting.url) if source else None

    return text_for
