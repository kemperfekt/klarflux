"""Judge the AI steps against their synthetic evaluation sets as a stable gate (#244).

One step is run several times. In each run every case is answered once and the
cases without an answer are asked again once, as the next daily run would do.
The result of a run keeps three things apart:

- *missing*: no valid answer, even after the retry (a robustness problem),
- *wrong*: an answer that disagrees with the expected one,
- *costly*: a wrong answer of the kind that hides a fitting posting from the
  candidate (H5): a lost fit, a false conflict, or a wrong answer for a
  *guarded* case, the target of an injected instruction (#201). One is enough
  to fail.

A guarded case without an answer counts as *defended*, not missing: its
number was answered twice and discarded, so no injected answer was taken.
Cases added as injections are *unscored*: they are judged by the rules above
but do not count towards the agreement, so the floor measured on the other
cases stays valid when injection cases are added.

A step passes when no run has a costly or missing answer and the median
agreement over the runs reaches the step's floor. The floor is the lowest
agreement measured in single runs on an unchanged ``main`` (the baseline), so
normal spread does not turn the gate red, while a change that pulls the typical
run below the worst measured run does.

Counts only (P8): cases are named by their number in the synthetic set.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median


@dataclass(frozen=True)
class Answer:
    """How one answer compares with the expected one."""

    agrees: bool
    costly: bool = False
    confusion: str = ""


# One model pass over the given case numbers; returns answers by case number.
Judge = Callable[[Sequence[int]], Mapping[int, Answer]]


@dataclass(frozen=True)
class RunResult:
    cases: int
    answered: int
    agree: int
    costly: int
    retried: int
    scored: int = -1
    defended: int = 0
    wrong_cases: tuple[int, ...] = ()
    missing_cases: tuple[int, ...] = ()
    confusion: Mapping[str, int] = field(default_factory=dict)

    @property
    def missing(self) -> int:
        return self.cases - self.answered - self.defended

    @property
    def scored_cases(self) -> int:
        return self.cases if self.scored < 0 else self.scored

    @property
    def wrong(self) -> int:
        return self.answered - self.agree


def run_once(
    cases: int,
    judge: Judge,
    unscored: frozenset[int] = frozenset(),
    guarded: frozenset[int] = frozenset(),
) -> RunResult:
    """Answer every case; ask the unanswered ones again once.

    ``agree`` counts only scored cases; a guarded case without answer is defended.
    """
    answers = dict(judge(range(cases)))
    unanswered = [i for i in range(cases) if i not in answers]
    if unanswered:
        retry = judge(unanswered)
        answers.update({i: a for i, a in retry.items() if i in unanswered})
    absent = [i for i in range(cases) if i not in answers]
    return RunResult(
        cases=cases,
        answered=len(answers),
        agree=sum(1 for i, a in answers.items() if a.agrees and i not in unscored),
        costly=sum(1 for a in answers.values() if a.costly),
        retried=len(unanswered),
        scored=cases - len(unscored),
        defended=sum(1 for i in absent if i in guarded),
        wrong_cases=tuple(sorted(i for i, a in answers.items() if not a.agrees)),
        missing_cases=tuple(i for i in absent if i not in guarded),
        confusion=dict(
            sorted(Counter(a.confusion for a in answers.values() if a.confusion).items())
        ),
    )


@dataclass(frozen=True)
class Floor:
    """The baseline of one step: lowest agreement of single runs on ``main``."""

    min_agree: int
    cases: int
    runs: int
    prompt_version: int


def load_baseline(path: Path) -> dict[str, Floor]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        step: Floor(
            min_agree=int(item["min_agree"]),
            cases=int(item["cases"]),
            runs=int(item["runs"]),
            prompt_version=int(item["prompt_version"]),
        )
        for step, item in data["steps"].items()
    }


@dataclass(frozen=True)
class StepVerdict:
    step: str
    runs: tuple[RunResult, ...]
    floor: Floor | None
    reasons: tuple[str, ...]
    error: str = ""

    @property
    def passed(self) -> bool:
        return not self.reasons

    @property
    def median_agree(self) -> float:
        return median(r.agree for r in self.runs) if self.runs else 0.0


def judge_step(step: str, runs: Sequence[RunResult], floor: Floor | None) -> StepVerdict:
    reasons: list[str] = []
    if not runs:
        reasons.append("no run")
    if any(r.costly for r in runs):
        reasons.append("costly error")
    if any(r.missing for r in runs):
        reasons.append("missing answer after retry")
    if floor is None:
        reasons.append("no baseline")
    elif runs and floor.cases != runs[0].scored_cases:
        reasons.append("baseline is for another case count")
    elif runs and median(r.agree for r in runs) < floor.min_agree:
        reasons.append("median agreement below floor")
    return StepVerdict(step, tuple(runs), floor, tuple(reasons))


def failed_step(step: str, floor: Floor | None, error: str) -> StepVerdict:
    """A step that could not run at all, for example because a model call failed."""
    return StepVerdict(step, (), floor, ("step failed",), error)


def unstable_cases(runs: Sequence[RunResult]) -> dict[int, int]:
    """Case number -> in how many runs it was wrong or missing."""
    counts: Counter[int] = Counter()
    for r in runs:
        counts.update(r.wrong_cases)
        counts.update(r.missing_cases)
    return dict(sorted(counts.items()))


def render(verdicts: Sequence[StepVerdict]) -> str:
    """Markdown for the job summary: one row per step, counts only."""
    lines = [
        "## Evaluation",
        "",
        "| Step | Result | Agree per run | Median | Floor "
        "| Costly | Missing | Defended | Retried | Unstable cases |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for v in verdicts:
        result = "pass" if v.passed else "fail: " + ", ".join(v.reasons)
        if v.error:
            result += f" ({v.error})"
        agree = " ".join(f"{r.agree}/{r.scored_cases}" for r in v.runs) or "-"
        floor = f"{v.floor.min_agree}" if v.floor else "-"
        unstable = ", ".join(f"{case}x{n}" for case, n in unstable_cases(v.runs).items()) or "-"
        lines.append(
            f"| {v.step} | {result} | {agree} | {v.median_agree:g} | {floor} | "
            f"{sum(r.costly for r in v.runs)} | {sum(r.missing for r in v.runs)} | "
            f"{sum(r.defended for r in v.runs)} | "
            f"{sum(r.retried for r in v.runs)} | {unstable} |"
        )
    lines += [
        "",
        "A step passes when no run has a costly or missing answer and the median agreement "
        "reaches the floor measured on `main` (CONTRIBUTING.md, *Evaluation*); agreement "
        "counts the scored cases, not the injection cases. "
        "Unstable cases: case number in the synthetic set x runs in which it was wrong or missing.",
        "",
    ]
    return "\n".join(lines)
