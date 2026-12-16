"""Role names: learn new roles at the apply decision (#143, H12).

The candidate keeps a list of role names in the tab ``role_names``. He confirms
or rejects names in the chat; Claude appends them to the role name inbox, a
Google Doc in the candidate's Klarflux folder, one entry per line as JSON::

    {"name": "Solutions Engineer", "origin": "seed", "status": "approved",
     "added_on": "2026-11-30"}

Each run

1. takes over new, valid entries from the inbox (validated in code, P4);
2. judges every posting the candidate decided to apply to and that has no
   match yet: a model call compares the posting with every name in the list,
   rejected ones included, and answers either *same role* — a variant in
   language, gender or seniority, or a synonym — or *new role* with a common
   name. A new role is appended as ``discovered`` and ``proposed``; the
   candidate approves or rejects it (P1). Role fit and verdicts other than an
   apply decision never add names;
3. rebuilds the alert suggestions: every approved name at every location in
   ``KLARFLUX_ALERT_LOCATIONS``. Klarflux creates no alerts (P1, ADR-0008).

Without any name in the list, nothing is judged: the seed defines what the
candidate already knows. The prompt is code and holds no personal content.
Posting texts and names go to the model only, never to logs (P8). The step
never fails the run.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ValidationError, model_validator

from klarflux import settings
from klarflux.ai import Model, Prices
from klarflux.batching import Call, TextFor, posting_blocks, run_batches, text_reader_for
from klarflux.batching import parse_answers as parse_entries
from klarflux.google_drive import Document
from klarflux.models import (
    APPLY_DECISIONS,
    AlertSuggestion,
    Posting,
    RoleName,
    RoleNameMatch,
    RoleNameOrigin,
    RoleNameStatus,
    Source,
    latest_role_names,
    latest_verdicts,
    role_name_key,
)
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

PROMPT_VERSION = 3
BATCH_SIZE = 10
MAX_TOKENS = 2000
FIELDS = {"name", "origin", "status", "example_posting_key", "reason", "added_on"}

SYSTEM = """You support a job search. You receive the list of role names a
candidate already knows, each with a code such as R1 and its status, and a
numbered list of job postings the candidate has decided to apply to, each with
title, employer and location, and some with the posting text.

For each posting, decide whether its role is one of the listed roles or a role
that is not in the list yet. Judge the role by its title and its core task,
not by the employer or the location.

- The same role: a variant of a listed name in language (German or English),
  gender form, seniority (junior, senior, lead, head of) or wording, or a
  common synonym with the same core task. Answer with the code of the listed
  role, rejected roles included.
- A new role: a role whose core task differs from every listed role. Answer
  with a short, common name for the role, without seniority, gender markers or
  employer, in English.

Give a reason of at most one short sentence, in English, naming the core task.
Do not quote the posting text.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "same_as": "R3", "reason": "..."},
 {"id": 2, "new_name": "Common name", "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    same_as: str | None = None
    new_name: str | None = None
    reason: str

    @model_validator(mode="after")
    def _one_of(self) -> Answer:
        if (self.same_as is None) == (self.new_name is None):
            raise ValueError("exactly one of same_as and new_name")
        return self


def build_prompt(
    names: Sequence[RoleName], postings: Sequence[Posting], texts: Sequence[str | None] = ()
) -> str:
    known = [f"- {code(i)}: {n.name} [{n.status.value}]" for i, n in enumerate(names, 1)]
    return (
        "Known role names:\n"
        + "\n".join(known)
        + "\n\nPostings:\n"
        + posting_blocks(postings, texts)
    )


def code(number: int) -> str:
    """The code a listed role name is answered with, such as ``R3``."""
    return f"R{number}"


def listed_name(answer: str, names: Sequence[RoleName]) -> str | None:
    """The listed name a ``same_as`` answer refers to, or None.

    The prompt asks for the code, so a name with a qualifier such as
    ``Implementation Manager (SaaS)`` cannot be answered in a slightly other
    wording (#291). The name itself, exactly or followed by its status as
    listed, is still taken; any other answer is invalid.
    """
    wanted = role_name_key(clean_text(answer))
    for number, n in enumerate(names, 1):
        accepted = (
            code(number),
            n.name,
            f"{n.name} [{n.status.value}]",
            f"{n.name} ({n.status.value})",
        )
        if wanted in {role_name_key(a) for a in accepted}:
            return n.name
    return None


def _valid(answer: Answer) -> bool:
    name = answer.same_as or answer.new_name or ""
    return bool(clean_text(name) and clean_text(answer.reason))


def parse_answers(text: str, count: int) -> dict[int, Answer]:
    """Valid answers by posting number; anything malformed is left out."""
    return parse_entries(text, count, Answer.model_validate, _valid)


@dataclass
class Judgement:
    matches: list[RoleNameMatch] = field(default_factory=list)
    proposed: list[RoleName] = field(default_factory=list)
    calls: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    invalid: int = 0
    cost_eur: Decimal = Decimal(0)
    stopped_by_cap: bool = False


def judge(
    postings: Sequence[Posting],
    names: Sequence[RoleName],
    model: Model,
    today: date,
    prices: Prices,
    max_cost_eur: Decimal,
    text_for: TextFor | None = None,
) -> Judgement:
    """Match postings to known role names or propose new ones, within the cost cap."""
    outcome = Judgement()
    known = {n.key(): n.name for n in names}
    model_name = model.name.replace("@", "-").replace(".", "-").lower()

    def handle(
        _: Model, batch: list[Posting], texts: list[str | None], answers: Mapping[int, Answer]
    ) -> None:
        for number, posting in enumerate(batch, 1):
            answer = answers.get(number)
            if answer is None:
                continue
            if answer.same_as is not None:
                listed = listed_name(answer.same_as, names)
                if listed is None:
                    outcome.invalid += 1
                    continue
                name = listed
            else:
                name = clean_text(answer.new_name or "")
            key = role_name_key(name)
            new = key not in known
            if new:
                known[key] = name
                outcome.proposed.append(
                    RoleName(
                        name=name,
                        origin=RoleNameOrigin.DISCOVERED,
                        status=RoleNameStatus.PROPOSED,
                        example_posting_key=posting.posting_key,
                        reason=clean_text(answer.reason),
                        added_on=today,
                    )
                )
            outcome.matches.append(
                RoleNameMatch(
                    posting_key=posting.posting_key,
                    judged_on=today,
                    role_name=known[key],
                    new=new,
                    reason=clean_text(answer.reason),
                    model=model_name,
                )
            )

    call = Call(
        "role-names",
        SYSTEM,
        MAX_TOKENS,
        lambda batch, texts: build_prompt(names, batch, texts),
        parse_answers,
    )
    loop = run_batches(
        call, postings, text_for, lambda: model, prices, max_cost_eur, BATCH_SIZE, handle
    )
    outcome.calls = loop.calls
    outcome.failures = loop.failures
    outcome.invalid += loop.invalid
    outcome.cost_eur = loop.cost_eur
    outcome.stopped_by_cap = loop.stopped_by_cap
    return outcome


def parse_inbox(text: str, known_keys: set[str], today: date) -> tuple[list[RoleName], int]:
    """Validate every line; a line is either taken over whole or counted as invalid."""
    entries: list[RoleName] = []
    invalid = 0
    for raw in text.lstrip("﻿").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            data = json.loads(line)
            if not isinstance(data, dict) or not set(data) <= FIELDS:
                raise ValueError("unexpected shape")
            entry = RoleName.model_validate(data)
        except (ValueError, ValidationError):
            invalid += 1
            continue
        example = entry.example_posting_key
        if entry.added_on > today or (example is not None and example not in known_keys):
            invalid += 1
            continue
        entries.append(entry)
    return entries, invalid


def to_judge(storage: Storage) -> list[Posting]:
    """Postings the candidate decided to apply to, without a role name match."""
    decided = latest_verdicts(storage.verdicts())
    matched = {m.posting_key for m in storage.role_name_matches()}
    return [
        p
        for p in storage.all_postings()
        if p.posting_key not in matched
        and p.posting_key in decided
        and decided[p.posting_key].decision in APPLY_DECISIONS
    ]


def alert_suggestions(names: Sequence[RoleName], locations: str) -> list[AlertSuggestion]:
    """Every approved role name at every configured location."""
    places = [clean_text(p) for p in locations.split(";") if clean_text(p)]
    approved = [n for n in latest_role_names(names).values() if n.status is RoleNameStatus.APPROVED]
    return [AlertSuggestion(role_name=n.name, location=place) for n in approved for place in places]


@dataclass
class RoleNameStep:
    """Outcome of the role name step: technical figures and notices only."""

    taken_over: int = 0
    invalid: int = 0
    judged: int = 0
    proposed: int = 0
    suggestions: int = 0
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


NOTICE_INVALID_LINES = "Some lines of the role name inbox are invalid and were not taken over."
NOTICE_NO_SEED = "No role names yet: confirm the known role names in the chat first."
NOTICE_PROPOSED = "New role names proposed: approve or reject them in the chat."
NOTICE_CAP = "Role name limit reached; remaining postings follow in the next runs."


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> RoleNameStep:
    """Take over, judge and suggest; never fails the run."""
    step = RoleNameStep()
    try:
        _take_over(storage, today, env, reader, step)
        names = list(latest_role_names(storage.role_names()).values())
        todo = to_judge(storage)
    except Exception:
        step.errors["role-names-unreadable"] += 1
        return step
    if todo and not names:
        step.notices.append(NOTICE_NO_SEED)
    elif todo:
        _judge(storage, today, env, model_factory, text_reader, names, todo, step)
    try:
        suggestions = alert_suggestions(
            storage.role_names(), env.get("KLARFLUX_ALERT_LOCATIONS", "")
        )
        storage.replace_alert_suggestions(suggestions)
        step.suggestions = len(suggestions)
    except Exception:
        step.errors["alert-suggestions-unwritable"] += 1
    return step


def _take_over(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    step: RoleNameStep,
) -> None:
    document_id = env.get("KLARFLUX_ROLE_NAME_INBOX_ID", "")
    if not document_id:
        return
    try:
        document = reader(document_id)
    except Exception:
        step.errors["role-name-inbox-unreadable"] += 1
        return
    entries, invalid = parse_inbox(document.text, storage.known_posting_keys(), today)
    stored = {e.identity() for e in storage.role_names()}
    new: list[RoleName] = []
    for entry in entries:
        if entry.identity() not in stored:
            stored.add(entry.identity())
            new.append(entry)
    storage.append_role_names(new)
    step.taken_over = len(new)
    step.invalid = invalid
    if invalid:
        step.notices.append(NOTICE_INVALID_LINES)


def _judge(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None,
    names: Sequence[RoleName],
    todo: Sequence[Posting],
    step: RoleNameStep,
) -> None:
    try:
        model = model_factory()
    except Exception:
        step.errors["role-names-model-unavailable"] += 1
        return
    text_for = text_reader_for(storage, text_reader) if text_reader else None
    outcome = judge(
        todo,
        names,
        model,
        today,
        Prices.from_env(),
        max_cost_eur=settings.value(env, settings.ROLE_NAME_MAX_COST_EUR),
        text_for=text_for,
    )
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    try:
        storage.append_role_names(outcome.proposed)
        storage.append_role_name_matches(outcome.matches)
    except Exception:
        step.errors["role-names-unwritable"] += 1
        return
    step.judged = len(outcome.matches)
    step.proposed = len(outcome.proposed)
    if outcome.invalid:
        step.errors["role-names-invalid-answer"] += outcome.invalid
    if outcome.proposed:
        step.notices.append(NOTICE_PROPOSED)
    if outcome.stopped_by_cap:
        step.notices.append(NOTICE_CAP)
