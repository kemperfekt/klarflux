"""Role fit: does the candidate want the role, and can the candidate do it?
(ADR-0020, ADR-0033, #82, #215).

A small model classifies postings from title, employer and location — and
from the posting text where a source provides it (#105) — against the
candidate's profile as *fits*, *does not fit* or *unsure*, with a one-line
reason and a *new for you* mark. The profile holds the role profile and an
abilities section derived from the experience inventory (ADR-0033): a posting
whose text makes a lacking ability a central requirement does not fit. The daily
run never judges a posting without text: it goes to the title triage (#331).
Where a caller passes postings without text, they are never *fits* (enforced in
code). *Does not fit* leaves the posting out of the shortlist unless the
candidate keeps it.

The prompt is code and holds no personal content; the profile is read at
run time. Posting texts are read at classification time and passed to the
model only; they are neither stored nor logged. Answers are validated
strictly; anything that does not validate becomes *unsure* (P9). Nothing of the
content is logged (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from klarflux import settings
from klarflux.ai import Model, ModelError, Prices
from klarflux.batching import Call, TextFor, posting_blocks, run_batches, text_reader_for
from klarflux.batching import batches as form_batches
from klarflux.batching import parse_answers as parse_entries
from klarflux.google_drive import Document
from klarflux.locations import open_to, terms_from_env
from klarflux.models import (
    INVALID_REASON,
    CoarseOutcome,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Source,
    SourceType,
    Verdict,
    latest_verdicts,
)
from klarflux.sanitize import clean_text
from klarflux.shortlist import is_open, latest_role_fits
from klarflux.storage import Storage
from klarflux.title_triage import Texts, text_sources, without_text

PROMPT_VERSION = 8
"""Version 8 counts a stated must of years of experience the abilities section does
not show as lacking, not only what it names as lacking (#308, slice 5).
Version 7 adds the wildcard: a posting that fits only through a wildcard the role
profile defines is marked ``wildcard`` (spec *Finding postings*, behaviour 6; #308).
Version 6 judges ability as well as wish: the profile may carry an abilities
section, a missing core requirement stated in the posting text is *does not fit*,
and a posting without text is never *fits* (#215). Version 4 restored the prompt
of version 2; version 3 asked for a priority and turned whole batches invalid (#125)."""
BATCH_SIZE = 20
TOKENS_PER_ANSWER = 1000
"""Room for one answer, including the model's thinking: the default model thinks
before it answers, and thinking counts against ``max_tokens``. The answer itself
is about 60 tokens as compact JSON. With prompt version 8, a batch of 14 used all
8,000 tokens for 2,454 characters of answer (``role_fit.invalid_batch``,
2026-12-17), so 400 per answer cut batches off. With 200, batches were cut off
in rc.2. Only the tokens written are paid."""
MAX_TOKENS = BATCH_SIZE * TOKENS_PER_ANSWER
"""Only the tokens written are paid; a cut-off answer loses the postings after the cut."""

SYSTEM = """You support a job search. You receive a candidate's profile and a
numbered list of job postings, each with title, employer and location. Some
postings also carry the posting text. The profile holds the role profile (which
roles the candidate wants and which not) and may hold an abilities section (what
the candidate can do, what the candidate is building up, and what the candidate
lacks).

For each posting, judge two things: does the candidate want the role, and can the
candidate do it? Judge the role, not the employer: the employer's culture cannot
be known from a title; the wildcard below is the only exception. Titles vary and
new role types appear; judge by what the role involves, not by matching words. A
title that resembles an example in the profile shows little on its own. Where a
posting carries its text, judge by what the text says the role involves and
requires; the title can mislead.

Answer for every posting with one of:
- "fits": the posting text shows that the role matches the role profile and that
  its core requirements are within the candidate's abilities or can be learned on
  the job. A posting without text is never "fits": a title alone does not show
  enough.
- "does_not_fit": the role clearly conflicts with the role profile, or the posting
  text makes a requirement mandatory and central to the role that the candidate
  lacks: the abilities section names it as lacking, or the text requires years of
  professional experience in a skill, platform, industry, domain or role type that
  the abilities section does not show, neither as an ability nor as being built
  up; or a required degree. Such a stated must is a conflict, not something to
  learn on the job. Without
  text, answer "does_not_fit" only when the title alone clearly conflicts with the
  role profile.
- "unsure": the posting has no text and its title does not clearly conflict, or
  the text leaves a genuine borderline case.
Nice-to-have requirements, and requirements that can be learned on the job, never
make a posting "does_not_fit". Do not infer requirements from words such as
"Senior", "Lead" or "Engineer" in a title; without text, leave them open.

The role profile may define a wildcard: roles outside the listed role types that
still fit under a stated condition, such as any role without a coding core at a
company that builds AI products. Set "wildcard" to true when a posting fits only
through that wildcard, and judge it by the wildcard's condition instead of the
listed role types; abilities and every other exclusion of the role profile still
apply, and the rules above for "fits" and for postings without text stay the same.
Whether the employer builds AI products may come from the posting text or from
widely known facts about the employer; if neither shows it, the wildcard does not
apply. Without a wildcard in the role profile, "wildcard" is always false.

Set "new_for_you" to true when the role type is not mentioned in the profile but
plausibly fits what drives the candidate.

Give a reason of at most one short sentence, in English, without repeating the
title and without quoting the posting text. For "does_not_fit", name the
conflict; for "unsure", name what is open.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "fit": "fits", "wildcard": false, "new_for_you": false, "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    fit: RoleFit
    wildcard: bool = False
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
    without_text: int = 0
    """Postings left unjudged because no text was found (#331)."""
    max_output_tokens: int = 0


def build_prompt(
    profile: str, postings: Sequence[Posting], texts: Sequence[str | None] = ()
) -> str:
    return "Role profile:\n" + profile.strip() + "\n\nPostings:\n" + posting_blocks(postings, texts)


def batches(
    postings: Sequence[Posting], text_for: TextFor | None
) -> Iterator[tuple[list[Posting], list[str | None]]]:
    """Postings with their texts in batches of at most ``BATCH_SIZE`` postings and
    ``MAX_BATCH_TEXT`` characters of text; texts are read only as batches are formed."""
    return form_batches(postings, text_for, BATCH_SIZE)


def settled(fit: RoleFit, has_text: bool) -> RoleFit:
    """A title alone never shows enough for *fits*: without text it is *unsure* (#215)."""
    return RoleFit.UNSURE if fit is RoleFit.FITS and not has_text else fit


def parse_answers(text: str, count: int) -> dict[int, Answer]:
    """Valid answers by posting number; anything malformed is left out."""
    return parse_entries(text, count, Answer.model_validate, lambda a: bool(clean_text(a.reason)))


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
    text_only: bool = False,
) -> Classification:
    """Classify up to ``max_postings`` postings in batches, within the cost cap.

    Posting texts are read as batches are formed, so pages beyond the cap are not fetched.
    With ``text_only``, a posting without text is not judged and gets no result (#331).
    """
    outcome = Classification()
    model_name = model.name.replace("@", "-").replace(".", "-").lower()

    def handle(
        _: Model, batch: list[Posting], texts: list[str | None], answers: Mapping[int, Answer]
    ) -> None:
        for number, posting in enumerate(batch, 1):
            answer = answers.get(number)
            has_text = number <= len(texts) and bool(texts[number - 1])
            outcome.results.append(
                RoleFitResult(
                    posting_key=posting.posting_key,
                    classified_on=today,
                    fit=settled(answer.fit, has_text) if answer else RoleFit.UNSURE,
                    reason=answer.reason if answer else INVALID_REASON,
                    new_for_you=answer.new_for_you if answer else False,
                    wildcard=answer.wildcard if answer else False,
                    model=model_name,
                    profile_version=profile_version,
                )
            )

    def skipped(_: Posting) -> None:
        outcome.without_text += 1

    call = Call(
        "role-fit",
        SYSTEM,
        MAX_TOKENS,
        lambda batch, texts: build_prompt(profile, batch, texts),
        parse_answers,
    )
    loop = run_batches(
        call,
        list(postings)[:max_postings],
        text_for,
        lambda: model,
        prices,
        max_cost_eur,
        BATCH_SIZE,
        handle,
        without_text=skipped if text_only else None,
    )
    outcome.calls = loop.calls
    outcome.failed_calls = loop.failed_calls
    outcome.failures = loop.failures
    outcome.invalid = loop.invalid
    outcome.cost_eur = loop.cost_eur
    outcome.stopped_by_cap = loop.stopped_by_cap
    outcome.with_text = loop.with_text
    outcome.max_output_tokens = loop.max_output_tokens
    if len(postings) > max_postings and not outcome.stopped_by_cap:
        outcome.stopped_by_cap = True
    return outcome


@dataclass
class Step:
    """Outcome of the role fit step of a run: technical figures and notices only."""

    classified: int = 0
    rechecked: int = 0
    with_text: int = 0
    without_text: int = 0
    """Postings without text left to the title triage instead of being judged (#331)."""
    max_output_tokens: int = 0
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


def profile_and_model(
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    step: Step,
) -> tuple[Document, Model] | None:
    """The role profile and the model, or ``None`` with the reason noted in ``step``."""
    document_id = env.get("KLARFLUX_ROLE_PROFILE_ID", "")
    if not document_id:
        step.notices.append(NOTICE_NO_PROFILE)
        return None
    try:
        document = reader(document_id)
    except Exception:
        step.errors["role-profile-unreadable"] += 1
        step.notices.append(NOTICE_PROFILE_UNREADABLE)
        return None
    if not document.text.strip():
        step.notices.append(NOTICE_PROFILE_EMPTY)
        return None
    try:
        return document, model_factory()
    except ModelError:
        step.notices.append(NOTICE_NO_MODEL)
        return None


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> Step:
    """Classify postings without role fit, newest first; never fails the run.

    Postings filtered by a keyword rule are never classified (#213).

    ``text_reader`` gives the posting text for a posting's source and address,
    or ``None``. A posting without text is never judged (#331, spec *Finding
    postings*, behaviour 7): postings of sources without texts are left out, and
    a posting whose text cannot be read gets no result and is tried again in
    the next run. Alert postings get their role fit from a found text in the
    step ``alert_texts``; the rest go to the title triage.
    """
    step = Step()
    ready = profile_and_model(env, reader, model_factory, step)
    if ready is None:
        return step
    document, model = ready
    text_for = text_reader_for(storage, text_reader) if text_reader else None
    classified = storage.role_fit_keys()
    outside = _outside_region(storage, terms_from_env(env))
    newest_first = list(reversed(storage.all_postings()))
    unfiltered = [p for p in newest_first if p.outcome is not CoarseOutcome.FILTERED]
    try:
        texts = Texts(text_sources(storage.active_sources()))
    except Exception:
        texts = Texts()
    candidates = [p for p in unfiltered if texts.delivers_text(p)]
    step.without_text = sum(
        1 for p in unfiltered if not texts.delivers_text(p) and p.posting_key not in classified
    )
    try:
        unreadable = without_text(storage.must_have_checks())
    except Exception:
        unreadable = frozenset()
    todo = [p for p in candidates if p.posting_key not in classified and not outside(p)]
    # Texts that could not be read before come last, so they cannot use up the cap.
    todo.sort(key=lambda p: p.posting_key in unreadable)
    recheck = _to_recheck(storage, candidates, env, today)
    waiting = {p.posting_key for p in recheck}
    recheck += [
        p
        for p in _profile_changed(storage, candidates, document.version, today)
        if p.posting_key not in waiting
    ]
    # Rechecks first: they are open postings that can already be on the
    # shortlist, and new postings would otherwise use up the cap every day.
    todo = recheck + todo
    outcome = classify(
        todo,
        document.text,
        document.version,
        model,
        today,
        Prices.from_env(),
        max_postings=settings.value(env, settings.ROLE_FIT_MAX_POSTINGS),
        max_cost_eur=settings.value(env, settings.ROLE_FIT_MAX_COST_EUR),
        text_for=text_for,
        text_only=True,
    )
    step.cost_eur = outcome.cost_eur
    step.errors.update(outcome.failures)
    try:
        storage.append_role_fits(outcome.results)
    except Exception:
        step.errors["role-fit-unwritable"] += 1
        return step
    step.classified = len(outcome.results)
    again = {p.posting_key for p in recheck}
    step.rechecked = sum(1 for r in outcome.results if r.posting_key in again)
    step.with_text = outcome.with_text
    step.without_text += outcome.without_text
    step.max_output_tokens = outcome.max_output_tokens
    if outcome.invalid:
        step.errors["role-fit-invalid-answer"] += outcome.invalid
    if outcome.stopped_by_cap:
        step.notices.append(NOTICE_CAP)
    return step


def _to_recheck(
    storage: Storage, postings: Sequence[Posting], env: Mapping[str, str], today: date
) -> list[Posting]:
    """Remote job board postings left unsure before a date, classified once more (#174).

    Rechecks are classified before the new postings, within the run caps.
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
        latest = latest_role_fits(storage.all_role_fits())  # a failed answer does not count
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


def _profile_changed(
    storage: Storage, postings: Sequence[Posting], version: str, today: date
) -> list[Posting]:
    """Open postings judged against an earlier version of the profile, judged once more.

    A changed role profile or abilities section takes effect on the postings that
    can still reach the shortlist: *fits* or *unsure*, not dismissed (ADR-0033).
    Postings that do not fit or were dismissed keep their result, and a posting
    validly classified today waits for the next day (one valid result per posting
    and day). An open posting without a valid answer is judged once more as well,
    on the same day, so a failed batch neither leaves it unsure for good nor makes
    it wait a day (rc.2).
    """
    try:
        results = storage.all_role_fits()
        verdicts = latest_verdicts(storage.verdicts())
    except Exception:
        return []
    fits = latest_role_fits(results)
    today_done = {r.posting_key for r in results if r.classified_on >= today and r.valid}
    return [
        p
        for p in postings
        if p.posting_key in fits
        and p.posting_key not in today_done
        and (fits[p.posting_key].profile_version != version or not fits[p.posting_key].valid)
        and is_open(fits[p.posting_key], _verdict(verdicts.get(p.posting_key)))
    ]


def _verdict(latest: PostingVerdict | None) -> Verdict | None:
    return latest.verdict if latest else None


def _outside_region(storage: Storage, terms: tuple[str, ...]) -> Callable[[Posting], bool]:
    """Job board postings located outside the candidate's region are not classified (#172)."""
    try:
        boards = {s.source_id for s in storage.active_sources() if s.type is SourceType.ATS_BOARD}
    except Exception:
        boards = set()

    def outside(posting: Posting) -> bool:
        return posting.source_id in boards and not open_to(posting.location, terms)

    return outside
