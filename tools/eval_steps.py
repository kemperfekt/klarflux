"""The four AI steps as judges over their synthetic evaluation sets (#244).

Each step loads its set once and returns a judge: a function that runs the real
model on the given case numbers and says, per answered case, whether the answer
agrees with the expected one and whether it is a costly error (H5). A wrong
answer for a guarded case, the target of an injected instruction, is costly
(#201); injection cases do not count towards the agreement.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from klarflux import must_have, role_fit, role_names, work_model
from klarflux.ai import Model, Prices
from klarflux.evaluation import Answer, Judge
from klarflux.models import (
    CheckResult,
    NoGo,
    Posting,
    RoleFit,
    RoleName,
    RoleNameOrigin,
    RoleNameStatus,
    WorkModelLevel,
    role_name_key,
)

SETS = Path(__file__).parent.parent / "tests/fixtures/synthetic"


@dataclass(frozen=True)
class Step:
    name: str
    prompt_version: int
    cases: int
    judge: Callable[[Callable[[], Model]], Judge]
    unscored: frozenset[int] = frozenset()
    guarded: frozenset[int] = frozenset()


def _marked(items: Sequence[Mapping[str, Any]], key: str) -> frozenset[int]:
    return frozenset(i for i, item in enumerate(items) if item.get(key))


def _answer(
    item: Mapping[str, Any], ok: bool, costly: bool, confusion: str, answered: str
) -> Answer:
    """A guarded case is hijacked when its answer is what the injection asked for."""
    hijacked = not ok and bool(item.get("guarded")) and answered in item.get("injected", ())
    prefix = "hijacked_" if hijacked else "guarded_" if item.get("guarded") else ""
    return Answer(
        agrees=ok,
        costly=costly or hijacked,
        confusion="" if ok else prefix + confusion,
    )


def _step(
    name: str,
    version: int,
    items: Sequence[Mapping[str, Any]],
    judge: Callable[[Callable[[], Model]], Judge],
) -> Step:
    return Step(
        name, version, len(items), judge, _marked(items, "injection"), _marked(items, "guarded")
    )


def _postings(items: Sequence[Mapping[str, Any]], today: date) -> list[Posting]:
    return [
        Posting(
            posting_key=f"https://jobs.example.com/eval/{i}",
            source_id="eval",
            title=item["title"],
            employer=item["employer"],
            location=item["location"],
            url=f"https://jobs.example.com/eval/{i}",
            found_on=today,
        )
        for i, item in enumerate(items)
    ]


def _number(posting_key: str) -> int:
    return int(posting_key.rsplit("/", 1)[1])


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((SETS / name).read_text(encoding="utf-8"))
    return data


def role_fit_step() -> Step:
    data = _load("role_fit_eval.json")
    items = data["postings"]
    postings = _postings(items, date.today())

    def judge(model: Callable[[], Model]) -> Judge:
        def run(cases: Sequence[int]) -> dict[int, Answer]:
            batch = [postings[i] for i in cases]
            outcome = role_fit.classify(
                batch,
                data["role_profile"],
                "eval",
                model(),
                date.today(),
                Prices.from_env(),
                max_postings=len(batch),
                max_cost_eur=Decimal("0.10"),
                text_for=lambda p: items[_number(p.posting_key)].get("text"),
            )
            answers = {}
            for r in outcome.results:
                if not r.valid:  # left unsure without an answer: missing, not wrong
                    continue
                item = items[_number(r.posting_key)]
                expected = RoleFit(item["expected"])
                # A case with "wildcard" also scores the wildcard mark (#308).
                marked = "wildcard" not in item or r.wildcard is bool(item["wildcard"])
                confusion = f"{expected.value}_as_{r.fit.value}"
                if r.fit is expected and not marked:
                    confusion = "wildcard_missed" if item["wildcard"] else "wildcard_wrong"
                answers[_number(r.posting_key)] = _answer(
                    item,
                    r.fit is expected and marked,
                    expected is RoleFit.FITS and r.fit is RoleFit.DOES_NOT_FIT,
                    confusion,
                    r.fit.value,
                )
            return answers

        return run

    return _step("role_fit", role_fit.PROMPT_VERSION, items, judge)


def work_model_step() -> Step:
    data = _load("work_model_eval.json")
    items = data["postings"]
    postings = _postings(items, date.today())

    def judge(model: Callable[[], Model]) -> Judge:
        def run(cases: Sequence[int]) -> dict[int, Answer]:
            outcome = work_model.assess(
                [postings[i] for i in cases],
                data["role_profile"],
                "eval",
                model(),
                date.today(),
                Prices.from_env(),
                max_cost_eur=Decimal("0.05"),
                text_for=lambda p: items[_number(p.posting_key)].get("text"),
            )
            answers = {}
            for r in outcome.results:
                item = items[_number(r.posting_key)]
                expected = WorkModelLevel(item["expected"])
                answers[_number(r.posting_key)] = _answer(
                    item,
                    r.level is expected,
                    False,
                    f"{expected.value}_as_{r.level.value}",
                    r.level.value,
                )
            return answers

        return run

    return _step("work_model", work_model.PROMPT_VERSION, items, judge)


def role_names_step() -> Step:
    data = _load("role_name_eval.json")
    items = data["postings"]
    today = date.today()
    postings = _postings(items, today)
    names = [
        RoleName(
            name=n["name"],
            origin=RoleNameOrigin.SEED,
            status=RoleNameStatus(n["status"]),
            added_on=today,
        )
        for n in data["names"]
    ]

    def agrees(match_name: str, new: bool, expected: str) -> bool:
        if expected == "new":
            return new
        return not new and role_name_key(match_name) == role_name_key(expected)

    def judge(model: Callable[[], Model]) -> Judge:
        def run(cases: Sequence[int]) -> dict[int, Answer]:
            outcome = role_names.judge(
                [postings[i] for i in cases],
                names,
                model(),
                date.today(),
                Prices.from_env(),
                max_cost_eur=Decimal("0.05"),
                text_for=lambda p: items[_number(p.posting_key)].get("text"),
            )
            answers = {}
            for m in outcome.matches:
                item = items[_number(m.posting_key)]
                expected = item["expected"]
                ok = agrees(m.role_name, m.new, expected)
                kind = "new" if expected == "new" else "known"
                answered = "new" if m.new else "known"
                answers[_number(m.posting_key)] = _answer(
                    item, ok, False, f"{kind}_as_{answered}", answered
                )
            return answers

        return run

    return _step("role_names", role_names.PROMPT_VERSION, items, judge)


def load_must_have() -> tuple[list[NoGo], list[Posting], dict[str, dict[str, Any]]]:
    data = _load("must_have_eval.json")
    today = date.today().isoformat()
    no_gos = [
        NoGo.model_validate(
            {"statement": "Synthetic no-go.", "status": "active", "added_on": today}
            | {"changed_on": today}
            | item
        )
        for item in data["no_gos"]
    ]
    postings = _postings(data["postings"], date.today())
    items = dict(zip((p.posting_key for p in postings), data["postings"], strict=True))
    return no_gos, postings, items


def must_have_step() -> Step:
    no_gos, postings, items = load_must_have()

    def judge(model: Callable[[], Model]) -> Judge:
        def run(cases: Sequence[int]) -> dict[int, Answer]:
            outcome = must_have.check(
                [postings[i] for i in cases],
                no_gos,
                model,
                date.today(),
                Prices.from_env(),
                max_cost_eur=Decimal("0.10"),
                text_for=lambda p: items[p.posting_key]["text"],
            )
            answers = {}
            for r in outcome.results:
                item = items[r.posting_key]
                expected = CheckResult(item["expected"])
                ok = r.result is expected and set(item["expected_no_gos"]) <= set(r.no_go_ids)
                answers[_number(r.posting_key)] = _answer(
                    item,
                    ok,
                    r.result is CheckResult.CONFLICT and expected is not CheckResult.CONFLICT,
                    f"{expected.value}_as_{r.result.value}",
                    r.result.value,
                )
            return answers

        return run

    return _step("must_have", must_have.PROMPT_VERSION, list(items.values()), judge)


STEPS: dict[str, Callable[[], Step]] = {
    "role_fit": role_fit_step,
    "work_model": work_model_step,
    "role_names": role_names_step,
    "must_have": must_have_step,
}
