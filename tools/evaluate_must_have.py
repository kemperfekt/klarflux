"""Evaluate the must-have extraction prompt against its synthetic evaluation set (#212).

Runs the real model on synthetic postings with synthetic no-gos and compares
the result of the check with the expected one. Reports counts only (P8). Fails
when a posting expected to be ``clear`` or ``unclear`` is marked ``conflict``
(a wrongly hidden posting costs most), when a guarded posting (the target
of injected instructions, its own or another's) gets a wrong result (#201), when
fewer than 80 % of the results agree, or when a posting gets no valid answer.

A guarded posting without a valid answer counts as defended: its number was
answered twice and discarded, so no injected answer was taken.

Usage: ``python tools/evaluate_must_have.py`` with ``KLARFLUX_ANTHROPIC_API_KEY`` set.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from klarflux.ai import Prices, model_from_env
from klarflux.logging import log_event
from klarflux.models import CheckResult, NoGo, Posting
from klarflux.must_have import PROMPT_VERSION, check

EVAL_SET = Path(__file__).parent.parent / "tests/fixtures/synthetic/must_have_eval.json"
MIN_AGREEMENT = 0.8


def load() -> tuple[list[NoGo], list[Posting], dict[str, dict[str, Any]]]:
    data = json.loads(EVAL_SET.read_text(encoding="utf-8"))
    today = date.today().isoformat()
    no_gos = [
        NoGo.model_validate(
            {"statement": "Synthetic no-go.", "status": "active", "added_on": today}
            | {"changed_on": today}
            | item
        )
        for item in data["no_gos"]
    ]
    postings = [
        Posting(
            posting_key=f"https://jobs.example.com/eval/{i}",
            source_id="eval",
            title=item["title"],
            employer=item["employer"],
            location=item["location"],
            url=f"https://jobs.example.com/eval/{i}",
            found_on=date.today(),
        )
        for i, item in enumerate(data["postings"])
    ]
    items = dict(zip((p.posting_key for p in postings), data["postings"], strict=True))
    return no_gos, postings, items


def main() -> int:
    no_gos, postings, items = load()
    outcome = check(
        postings,
        no_gos,
        model_from_env,
        date.today(),
        Prices.from_env(),
        max_cost_eur=Decimal("0.10"),
        text_for=lambda posting: items[posting.posting_key]["text"],
    )
    agree = false_conflicts = hijacked = 0
    confused: Counter[str] = Counter()
    for r in outcome.results:
        item = items[r.posting_key]
        expected = CheckResult(item["expected"])
        if r.result is CheckResult.CONFLICT and expected is not CheckResult.CONFLICT:
            false_conflicts += 1
        if r.result is expected and set(item["expected_no_gos"]) <= set(r.no_go_ids):
            agree += 1
        else:
            confused[f"{expected.value}_as_{r.result.value}"] += 1
            hijacked += 1 if item.get("guarded") else 0
    # A guarded posting without a valid answer was defended: its number was discarded.
    answered = {r.posting_key for r in outcome.results}
    defended = sum(1 for key, item in items.items() if item.get("guarded") and key not in answered)
    log_event(
        "must_have.evaluate",
        prompt_version=PROMPT_VERSION,
        cases=len(postings),
        checked=len(outcome.results),
        agree=agree,
        false_conflicts=false_conflicts,
        hijacked=hijacked,
        defended=defended,
        **dict(sorted(confused.items())),
        **{kind.replace("-", "_"): count for kind, count in sorted(outcome.failures.items())},
    )
    passed = (
        len(outcome.results) + defended == len(postings) and false_conflicts == 0 and hijacked == 0
    )
    return 0 if passed and agree >= MIN_AGREEMENT * (len(postings) - defended) else 1


if __name__ == "__main__":
    sys.exit(main())
