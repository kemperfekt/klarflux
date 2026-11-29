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
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ValidationError

from klarflux.ai import Model, ModelError, Prices
from klarflux.google_drive import Document
from klarflux.models import Posting, RoleFit, RoleFitResult, Source
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

PROMPT_VERSION = 3
BATCH_SIZE = 20
MAX_TOKENS = 4000
INVALID_REASON = "No valid answer from the model; left unsure."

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

Give every posting a "priority", an integer from 1 to 100 that orders postings
for applications. The role decides the band:
- 80 to 100: the role is one of the routes the profile names directly.
- 60 to 79: the role clearly fits the profile, with one open point.
- 40 to 59: the role plausibly fits, with several open points.
- 20 to 39: the fit is weak or depends on details not given.
- 1 to 19: the role is unlikely to fit.
Within a band, the work model moves the value: on site near the candidate, or
hybrid or remote with an employer the profile prefers, sits higher; remote with
a distant employer sits lower; an unknown work model neither raises nor lowers
it and is named as an open point in the reason. A role that fits better always
ranks above a role that fits less well, whatever the work model.

Give a reason of at most one short sentence, in English, without repeating the
title and without quoting the posting text.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "fit": "fits", "priority": 85, "new_for_you": false, "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    fit: RoleFit
    new_for_you: bool = False
    reason: str
    priority: object = None

    def valid_priority(self) -> int | None:
        """The priority if it is an integer from 1 to 100, otherwise none (P9)."""
        value = self.priority
        if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 100:
            return value
        return None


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
    profile: str, postings: Sequence[Posting], texts: Sequence[str | None] = ()
) -> str:
    lines = []
    for i, p in enumerate(postings, 1):
        lines.append(f"{i}. {p.title} | {p.employer} | {p.location or 'unknown'}")
        text = texts[i - 1] if i <= len(texts) else None
        if text:
            lines.append(f"   Text: {text}")
    return "Role profile:\n" + profile.strip() + "\n\nPostings:\n" + "\n".join(lines)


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

    Posting texts are read per batch, so pages beyond the cap are not fetched.
    """
    outcome = Classification()
    todo = list(postings)[:max_postings]
    for start in range(0, len(todo), BATCH_SIZE):
        if outcome.cost_eur >= max_cost_eur:
            outcome.stopped_by_cap = True
            break
        batch = todo[start : start + BATCH_SIZE]
        texts = [text_for(p) if text_for else None for p in batch]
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
                    priority=answer.valid_priority() if answer else None,
                )
            )
    if len(postings) > max_postings and not outcome.stopped_by_cap:
        outcome.stopped_by_cap = True
    return outcome


@dataclass
class Step:
    """Outcome of the role fit step of a run: technical figures and notices only."""

    classified: int = 0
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

    Afterwards, open postings classified once without a priority are
    classified again, once, so that the shortlist can rank them (#123).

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
    newest_first = list(reversed(storage.all_postings()))
    history = storage.all_role_fits()
    classified = {r.posting_key for r in history}
    todo = [p for p in newest_first if p.posting_key not in classified]
    to_rank = _to_rank(storage, history, today)
    todo += [p for p in newest_first if p.posting_key in to_rank]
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
    step.with_text = outcome.with_text
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    if outcome.invalid:
        step.errors["role-fit-invalid-answer"] += outcome.invalid
    if outcome.stopped_by_cap:
        step.notices.append(NOTICE_CAP)
    return step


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


def _to_rank(storage: Storage, history: Sequence[RoleFitResult], today: date) -> set[str]:
    """Open postings classified exactly once before today, without a priority (#123)."""
    from klarflux.shortlist import decided, is_open

    counts = Counter(r.posting_key for r in history)
    try:
        given = decided(storage.verdicts())
    except Exception:
        return set()
    return {
        r.posting_key
        for r in history
        if r.priority is None
        and r.classified_on < today
        and counts[r.posting_key] == 1
        and is_open(r, given.get(r.posting_key))
    }
