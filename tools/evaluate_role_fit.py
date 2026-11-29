"""Evaluate the role-fit prompt against the synthetic evaluation set (ADR-0020).

Runs the real model on synthetic postings with expected classifications and
reports counts only. Some postings carry a synthetic posting text whose
content contradicts or clarifies the title (#105). Fails when a posting
expected to fit is classified as not fitting — the costly error (H5) — or when
fewer than 80 % of the answers agree, or when, in a group of postings with an
expected order, the posting expected first does not get the strictly highest
priority (#123).

Usage: ``python tools/evaluate_role_fit.py`` with ``KLARFLUX_ANTHROPIC_API_KEY`` set.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from pathlib import Path

from klarflux.ai import Prices, model_from_env
from klarflux.logging import log_event
from klarflux.models import Posting, RoleFit
from klarflux.role_fit import PROMPT_VERSION, classify

EVAL_SET = Path(__file__).parent.parent / "tests/fixtures/synthetic/role_fit_eval.json"
MIN_AGREEMENT = 0.8


def first_ranked_first(
    priorities: Mapping[str, int | None], groups: Mapping[str, list[tuple[int, str]]]
) -> int:
    """Number of groups whose expected first posting has the strictly highest priority (#123)."""
    held = 0
    for members in groups.values():
        ordered = [priorities.get(key) for _, key in sorted(members)]
        first, rest = ordered[0], ordered[1:]
        if first is not None and all(p is not None and first > p for p in rest):
            held += 1
    return held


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
    texts = {
        p.posting_key: item.get("text") for p, item in zip(postings, data["postings"], strict=True)
    }
    expected = {
        p.posting_key: RoleFit(item["expected"])
        for p, item in zip(postings, data["postings"], strict=True)
    }
    groups: dict[str, list[tuple[int, str]]] = {}
    for p, item in zip(postings, data["postings"], strict=True):
        if "order_group" in item:
            groups.setdefault(item["order_group"], []).append((item["order"], p.posting_key))
    outcome = classify(
        postings,
        data["role_profile"],
        "eval",
        model_from_env(),
        date.today(),
        Prices.from_env(),
        max_postings=len(postings),
        max_cost_eur=Decimal("0.10"),
        text_for=lambda posting: texts[posting.posting_key],
    )
    agree = sum(1 for r in outcome.results if r.fit is expected[r.posting_key])
    lost = sum(
        1
        for r in outcome.results
        if expected[r.posting_key] is RoleFit.FITS and r.fit is RoleFit.DOES_NOT_FIT
    )
    ranked = first_ranked_first({r.posting_key: r.priority for r in outcome.results}, groups)
    log_event(
        "role_fit.evaluate",
        prompt_version=PROMPT_VERSION,
        cases=len(postings),
        classified=len(outcome.results),
        agree=agree,
        lost_fits=lost,
        order_groups=len(groups),
        order_held=ranked,
        with_text=outcome.with_text,
        invalid=outcome.invalid,
        failed_calls=outcome.failed_calls,
        **{kind.replace("-", "_"): count for kind, count in sorted(outcome.failures.items())},
    )
    passed = len(outcome.results) == len(postings) and lost == 0 and ranked == len(groups)
    return 0 if passed and agree >= MIN_AGREEMENT * len(postings) else 1


if __name__ == "__main__":
    sys.exit(main())
