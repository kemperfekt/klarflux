"""Work model of postings to apply to (#128).

For postings whose latest verdict carries the decision *apply* or *apply with
question*, a separate model call judges the work model — on site, hybrid with
how many days of presence, remote, and from where — against the work location
section of the candidate's role profile: *very good*, *good*, *ok* or
*unknown*, with a one-line reason. A posting whose text says dogs may come to
the office carries a note saying so (#206); how much it counts comes from the
role profile. The shortlist uses the level to rank postings to apply to.

The step runs on its own, after role fit, so that a failure here can never
affect role fit (#125). A posting is assessed once; an answer that does not
validate stores nothing, so the posting is tried again in a later run. The
prompt is code and holds no personal content; the role profile is read at run
time. Posting texts are passed to the model only, never stored or logged (P8).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ValidationError

from klarflux.ai import Model, ModelError, Prices
from klarflux.google_drive import Document
from klarflux.models import (
    APPLY_DECISIONS,
    Posting,
    Source,
    WorkModelAssessment,
    WorkModelLevel,
    latest_verdicts,
)
from klarflux.office_dog import mentions_office_dog
from klarflux.role_fit import TextFor, build_prompt
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

PROMPT_VERSION = 2
BATCH_SIZE = 10
OFFICE_DOG_NOTE = "Office dog: allowed"
MAX_TOKENS = 2000

SYSTEM = """You support a job search. You receive a candidate's role profile and a
numbered list of job postings the candidate has decided to apply to, each with
title, employer and location, and some with the posting text.

For each posting, judge only the work model: where and how the work is done —
on site, hybrid with how many days of presence, or remote, and from where it
is possible. Compare it with what the role profile says about work location
and work model. Do not judge the role itself.

Answer for every posting with one of:
- "very_good": the work model the profile names as the one it likes best.
- "good": a work model the profile names as good.
- "ok": a work model the profile allows but names as less attractive.
- "unknown": the posting does not say enough to judge the work model.
Use only what the profile says; do not apply your own preferences. Answer
"unknown" rather than guess.

A posting may carry the line "Office dog: allowed". It means the posting says
employees may bring their dog to the office. Take it into account only as far
as the role profile says something about dogs in the office.

Give a reason of at most one short sentence, in English, naming the work model
and, for "unknown", what is missing. Do not repeat the title and do not quote
the posting text.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "level": "good", "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    level: WorkModelLevel
    reason: str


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


@dataclass
class Assessment:
    results: list[WorkModelAssessment] = field(default_factory=list)
    calls: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    invalid: int = 0
    cost_eur: Decimal = Decimal(0)
    stopped_by_cap: bool = False


def assess(
    postings: Sequence[Posting],
    profile: str,
    profile_version: str,
    model: Model,
    today: date,
    prices: Prices,
    max_cost_eur: Decimal,
    text_for: TextFor | None = None,
) -> Assessment:
    """Assess the work model of the given postings in batches, within the cost cap."""
    outcome = Assessment()
    todo = list(postings)
    for start in range(0, len(todo), BATCH_SIZE):
        if outcome.cost_eur >= max_cost_eur:
            outcome.stopped_by_cap = True
            break
        batch = todo[start : start + BATCH_SIZE]
        texts = [text_for(p) if text_for else None for p in batch]
        notes = [OFFICE_DOG_NOTE if mentions_office_dog(t) else None for t in texts]
        prompt = build_prompt(profile, batch, texts, notes)
        try:
            completion = model.complete(SYSTEM, prompt, MAX_TOKENS)
        except ModelError as error:
            outcome.failures[error.kind] += 1
            continue
        outcome.calls += 1
        outcome.cost_eur += prices.cost(completion)
        answers = parse_answers(completion.text, len(batch))
        for number, posting in enumerate(batch, 1):
            answer = answers.get(number)
            if answer is None:
                outcome.invalid += 1
                continue
            outcome.results.append(
                WorkModelAssessment(
                    posting_key=posting.posting_key,
                    assessed_on=today,
                    level=answer.level,
                    reason=clean_text(answer.reason),
                    model=model.name.replace("@", "-").replace(".", "-").lower(),
                    profile_version=profile_version,
                )
            )
    return outcome


def to_assess(storage: Storage) -> list[Posting]:
    """Postings to apply to without a work model assessment, newest first."""
    decided = latest_verdicts(storage.verdicts())
    assessed = {a.posting_key for a in storage.all_work_models()}
    return [
        p
        for p in reversed(storage.all_postings())
        if p.posting_key not in assessed
        and p.posting_key in decided
        and decided[p.posting_key].decision in APPLY_DECISIONS
    ]


@dataclass
class WorkModelStep:
    """Outcome of the work model step: technical figures and notices only."""

    assessed: int = 0
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


NOTICE_CAP = "Work model limit reached; remaining postings follow in the next runs."


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> WorkModelStep:
    """Assess the work model of postings to apply to; never fails the run."""
    step = WorkModelStep()
    try:
        todo = to_assess(storage)
    except Exception:
        step.errors["work-model-unreadable"] += 1
        return step
    document_id = env.get("KLARFLUX_ROLE_PROFILE_ID", "")
    if not todo or not document_id:
        return step
    try:
        document = reader(document_id)
        model = model_factory()
    except Exception:
        step.errors["work-model-unavailable"] += 1
        return step
    if not document.text.strip():
        return step
    text_for = _text_for(storage, text_reader) if text_reader else None
    outcome = assess(
        todo,
        document.text,
        document.version,
        model,
        today,
        Prices.from_env(),
        max_cost_eur=Decimal(env.get("KLARFLUX_WORK_MODEL_MAX_COST_EUR", "0.10")),
        text_for=text_for,
    )
    try:
        storage.append_work_models(outcome.results)
    except Exception:
        step.errors["work-model-unwritable"] += 1
        return step
    step.assessed = len(outcome.results)
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    if outcome.invalid:
        step.errors["work-model-invalid-answer"] += outcome.invalid
    if outcome.stopped_by_cap:
        step.notices.append(NOTICE_CAP)
    return step


def _text_for(storage: Storage, reader: Callable[[Source, str], str | None]) -> TextFor | None:
    try:
        sources = {s.source_id: s for s in storage.active_sources()}
    except Exception:
        return None

    def text_for(posting: Posting) -> str | None:
        source = sources.get(posting.source_id)
        return reader(source, posting.url) if source else None

    return text_for
