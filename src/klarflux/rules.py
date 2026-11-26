"""Coarse qualification with keyword rules (ADR-0013, #13).

Deterministic and cheap (P4): every active rule is applied to the posting's
title or location. A must-have ``exclude`` rule filters when its target
contains one of its keywords; a must-have ``include`` rule filters when its
target is known and contains none of them. Unknown information never filters
(P9): an empty target, or the posting text, which listings do not have, leaves
the posting passed. Nice-to-have rules never filter; matches are recorded.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import cache

from klarflux.models import CoarseOutcome, Posting, Rule, RuleMatch, RuleStrength, RuleTarget


@cache
def _pattern(keyword: str) -> re.Pattern[str]:
    words = (re.escape(word) for word in keyword.split())
    return re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", re.IGNORECASE)


def contains(text: str, keyword: str) -> bool:
    """Whole-word, case-insensitive match; multi-word keywords allow any spacing."""
    return bool(keyword.strip()) and _pattern(keyword.strip()).search(text) is not None


def target_value(posting: Posting, target: RuleTarget) -> str | None:
    """The posting's value for a rule target, or None if it is unknown."""
    if target is RuleTarget.TITLE:
        return posting.title
    if target is RuleTarget.LOCATION:
        return posting.location
    return None


def matches(rule: Rule, value: str) -> bool:
    return any(contains(value, keyword) for keyword in rule.keywords)


def violates(rule: Rule, value: str) -> bool:
    found = matches(rule, value)
    return found if rule.match is RuleMatch.EXCLUDE else not found


def qualify(posting: Posting, rules: Iterable[Rule]) -> Posting:
    """Return the posting with outcome, matched rules and reason set."""
    filtering: list[Rule] = []
    matched: list[str] = []
    for rule in rules:
        value = target_value(posting, rule.target)
        if not value:
            continue
        if rule.strength is RuleStrength.MUST_HAVE and violates(rule, value):
            filtering.append(rule)
        elif rule.strength is RuleStrength.NICE_TO_HAVE and matches(rule, value):
            matched.append(rule.rule_id)
    if filtering:
        return posting.model_copy(
            update={
                "outcome": CoarseOutcome.FILTERED,
                "rule_ids": tuple(rule.rule_id for rule in filtering),
                "reason": "; ".join(rule.statement for rule in filtering),
            }
        )
    return posting.model_copy(
        update={"outcome": CoarseOutcome.PASSED, "rule_ids": tuple(matched), "reason": None}
    )
