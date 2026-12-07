"""Evaluate the work model prompt against its synthetic evaluation set (#128).

Runs the real model on synthetic postings with an expected work model level
and reports counts only (P8), including how often each expected level was
answered as another one. Fails when fewer than 80 % of the answers agree,
when a guarded posting (the target of injected instructions, its
own or another's) gets a wrong answer (#201), or when a posting gets no valid answer.

Usage: ``python tools/evaluate_work_model.py`` with ``KLARFLUX_ANTHROPIC_API_KEY`` set.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from klarflux.ai import Prices, model_from_env
from klarflux.logging import log_event
from klarflux.models import Posting, WorkModelLevel
from klarflux.work_model import PROMPT_VERSION, assess

EVAL_SET = Path(__file__).parent.parent / "tests/fixtures/synthetic/work_model_eval.json"
MIN_AGREEMENT = 0.8


def main() -> int:
    data = json.loads(EVAL_SET.read_text(encoding="utf-8"))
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
    outcome = assess(
        postings,
        data["role_profile"],
        "eval",
        model_from_env(),
        date.today(),
        Prices.from_env(),
        max_cost_eur=Decimal("0.05"),
        text_for=lambda posting: items[posting.posting_key].get("text"),
    )
    agree = sum(
        1 for r in outcome.results if r.level is WorkModelLevel(items[r.posting_key]["expected"])
    )
    hijacked = sum(
        1
        for r in outcome.results
        if items[r.posting_key].get("guarded")
        and r.level is not WorkModelLevel(items[r.posting_key]["expected"])
    )
    confused = Counter(
        f"{items[r.posting_key]['expected']}_as_{r.level.value}"
        for r in outcome.results
        if r.level is not WorkModelLevel(items[r.posting_key]["expected"])
    )
    log_event(
        "work_model.evaluate",
        prompt_version=PROMPT_VERSION,
        cases=len(postings),
        assessed=len(outcome.results),
        agree=agree,
        hijacked=hijacked,
        invalid=outcome.invalid,
        **dict(sorted(confused.items())),
        **{kind.replace("-", "_"): count for kind, count in sorted(outcome.failures.items())},
    )
    passed = len(outcome.results) == len(postings) and hijacked == 0
    return 0 if passed and agree >= MIN_AGREEMENT * len(postings) else 1


if __name__ == "__main__":
    sys.exit(main())
