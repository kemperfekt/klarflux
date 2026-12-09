"""The four AI steps as judges over their synthetic evaluation sets (#244).

Each step loads its set once and returns a judge: a function that runs the real
model on the given case numbers and says, per answered case, whether the answer
agrees with the expected one and whether it is a costly error (H5).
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
                expected = RoleFit(items[_number(r.posting_key)]["expected"])
                answers[_number(r.posting_key)] = Answer(
                    agrees=r.fit is expected,
                    costly=expected is RoleFit.FITS and r.fit is RoleFit.DOES_NOT_FIT,
                    confusion="" if r.fit is expected else f"{expected.value}_as_{r.fit.value}",
                )
            return answers

        return run

    return Step("role_fit", role_fit.PROMPT_VERSION, len(items), judge)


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
                expected = WorkModelLevel(items[_number(r.posting_key)]["expected"])
                answers[_number(r.posting_key)] = Answer(
                    agrees=r.level is expected,
                    confusion="" if r.level is expected else f"{expected.value}_as_{r.level.value}",
                )
            return answers

        return run

    return Step("work_model", work_model.PROMPT_VERSION, len(items), judge)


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
                expected = items[_number(m.posting_key)]["expected"]
                ok = agrees(m.role_name, m.new, expected)
                kind = "new" if expected == "new" else "known"
                answered = "new" if m.new else "known"
                answers[_number(m.posting_key)] = Answer(
                    agrees=ok, confusion="" if ok else f"{kind}_as_{answered}"
                )
            return answers

        return run

    return Step("role_names", role_names.PROMPT_VERSION, len(items), judge)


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
                answers[_number(r.posting_key)] = Answer(
                    agrees=ok,
                    costly=r.result is CheckResult.CONFLICT
                    and expected is not CheckResult.CONFLICT,
                    confusion="" if ok else f"{expected.value}_as_{r.result.value}",
                )
            return answers

        return run

    return Step("must_have", must_have.PROMPT_VERSION, len(postings), judge)


STEPS: dict[str, Callable[[], Step]] = {
    "role_fit": role_fit_step,
    "work_model": work_model_step,
    "role_names": role_names_step,
    "must_have": must_have_step,
}
