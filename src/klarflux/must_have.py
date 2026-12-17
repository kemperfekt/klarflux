"""Must-have check against the candidate's no-gos (ADR-0032, #212).

Two parts with a clear split (P4): a small model reads the posting text and
extracts the stated facts only — technical depth, mandatory platform or domain,
languages, travel, presence, contract, seniority, sales, method, salary — and
code compares these facts with the active no-gos from the tab ``no_gos``. The
result is ``conflict`` with the no-gos and a reason, ``unclear`` or ``clear``;
learnable requirements are recorded as a growth area.

Unknown never conflicts (P9): a fact the posting does not state never leads to
a conflict, and a posting without readable text is ``unclear``. The prompt is
code and holds no personal values; the no-gos are applied in code only. Posting
texts are passed to the model only, never stored or logged (P8). A conflict
leaves the posting out of the shortlist (#257, ``klarflux.exclusions``).

This module holds the extraction by the model; the comparison is in
``klarflux.must_have_facts`` and the step of the run in
``klarflux.must_have_step`` (#226).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from klarflux.ai import Model, Prices
from klarflux.batching import Call, TextFor, parse_answers, posting_blocks, run_batches
from klarflux.models import (
    CheckResult,
    MustHaveCheck,
    NoGo,
    Posting,
    PostingVerdict,
    Verdict,
)
from klarflux.must_have_facts import Facts, Nearby, compare

NOT_STATED = "not_stated"
"""Work mode of a checked text that names none (#308)."""
PROMPT_VERSION = 2
BATCH_SIZE = 10
TOKENS_PER_ANSWER = 800
"""Room for the facts of one posting: about 300 tokens as compact JSON and up to
about 600 when the model indents every field, with headroom (#212)."""
MAX_TOKENS = BATCH_SIZE * TOKENS_PER_ANSWER
"""A cut-off answer cannot be parsed and loses the whole batch, so the limit leaves
room for every posting; only the tokens written are paid."""

NO_TEXT_REASON = "No posting text could be read; not checked."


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


# Extraction by the model


def build_prompt(postings: Sequence[Posting], texts: Sequence[str]) -> str:
    return "Postings:\n" + posting_blocks(postings, texts)


def facts_of(item: object) -> Facts:
    """Facts of one answer entry; a field with an invalid value counts as not stated.

    One misread field, such as an unknown work mode or a travel share above 100,
    would otherwise lose every fact of the posting. Unknown never conflicts (P9),
    so dropping such a field cannot hide a posting. An entry without a valid
    ``id`` stays invalid.
    """
    try:
        return Facts.model_validate(item)
    except ValidationError as error:
        if not isinstance(item, dict):
            raise
        invalid = {e["loc"][0] for e in error.errors() if e["loc"]}
        if "id" in invalid:
            raise
        return Facts.model_validate({k: v for k, v in item.items() if k not in invalid})


def parse_facts(text: str, count: int) -> dict[int, Facts]:
    """Valid facts by posting number; malformed entries are left out."""
    return parse_answers(text, count, facts_of)


@dataclass
class Checking:
    """Outcome of checking a list of postings: results and technical figures only."""

    results: list[MustHaveCheck] = field(default_factory=list)
    calls: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    without_text: int = 0
    cost_eur: Decimal = Decimal(0)
    stopped_by_cap: bool = False
    max_output_tokens: int = 0


def check(
    postings: Sequence[Posting],
    no_gos: Sequence[NoGo],
    model_factory: Callable[[], Model],
    today: date,
    prices: Prices,
    max_cost_eur: Decimal,
    text_for: TextFor,
    verdicts: Mapping[str, PostingVerdict] | None = None,
    nearby: Nearby | None = None,
) -> Checking:
    """Check postings in order, within the cost cap.

    Texts are read as batches are formed; a posting without text is ``unclear``
    without a model call, and the model is created only for a batch with text.
    An answer that does not validate stores nothing, so the posting is checked
    again in a later run.
    """
    outcome = Checking()
    latest = verdicts or {}

    def verdict_of(posting: Posting) -> Verdict | None:
        given = latest.get(posting.posting_key)
        return given.verdict if given else None

    def unclear(posting: Posting) -> None:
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

    def handle(
        model: Model, batch: list[Posting], texts: list[str | None], answers: Mapping[int, Facts]
    ) -> None:
        name = model.name.replace("@", "-").replace(".", "-").lower()
        for number, posting in enumerate(batch, 1):
            facts = answers.get(number)
            if facts is None:
                continue
            found = compare(facts, no_gos, posting, nearby)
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
                    work_mode=facts.work_mode.value if facts.work_mode else NOT_STATED,
                )
            )

    call = Call(
        "must-have",
        SYSTEM,
        MAX_TOKENS,
        lambda batch, texts: build_prompt(batch, [text or "" for text in texts]),
        parse_facts,
    )
    loop = run_batches(
        call,
        postings,
        text_for,
        model_factory,
        prices,
        max_cost_eur,
        BATCH_SIZE,
        handle,
        without_text=unclear,
    )
    outcome.calls = loop.calls
    outcome.failures = loop.failures
    if loop.invalid:
        outcome.failures["must-have-invalid-answer"] += loop.invalid
    outcome.cost_eur = loop.cost_eur
    outcome.stopped_by_cap = loop.stopped_by_cap
    outcome.max_output_tokens = loop.max_output_tokens
    return outcome
