"""Run the evaluation of the AI steps as a gate (#244, ADR-0020, ADR-0022).

Runs every step against its synthetic evaluation set several times with the
real model, judges it against the baseline measured on ``main`` and writes one
row per step to the job summary. Every step runs, even when an earlier one
fails. Logs counts only (P8).

Usage::

    python -m tools.evaluate [--runs N] [--steps role_fit,must_have]

with ``KLARFLUX_ANTHROPIC_API_KEY`` set. ``--measure`` reports the lowest
agreement per step in the form of the baseline file instead of judging.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from klarflux.ai import ModelError, model_from_env
from klarflux.evaluation import (
    RunResult,
    StepVerdict,
    failed_step,
    judge_step,
    load_baseline,
    render,
    run_once,
)
from klarflux.logging import guarded, log_event
from tools import eval_steps

BASELINE = Path(__file__).parent.parent / "tests/fixtures/synthetic/eval_baseline.json"


def evaluate(name: str, runs: int) -> tuple[int, list[RunResult]]:
    step = eval_steps.STEPS[name]()
    judge = step.judge(model_from_env)
    results = []
    for number in range(1, runs + 1):
        result = run_once(step.cases, judge, step.unscored, step.guarded)
        results.append(result)
        log_event(
            f"{name}.evaluate",
            prompt_version=step.prompt_version,
            run=number,
            cases=result.cases,
            answered=result.answered,
            agree=result.agree,
            wrong=result.wrong,
            missing=result.missing,
            defended=result.defended,
            scored=result.scored_cases,
            costly=result.costly,
            retried=result.retried,
            **result.confusion,
        )
    return step.prompt_version, results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--steps", default=",".join(eval_steps.STEPS))
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args(argv)
    names = [n for n in args.steps.split(",") if n]
    unknown = [n for n in names if n not in eval_steps.STEPS]
    if unknown or args.runs < 1:
        parser.error(f"unknown steps {unknown} or runs below 1")

    floors = load_baseline(BASELINE)
    verdicts: list[StepVerdict] = []
    measured: dict[str, dict[str, int]] = {}
    for name in names:
        try:
            version, results = evaluate(name, args.runs)
        except (ModelError, OSError, ValueError, KeyError) as error:
            log_event(f"{name}.evaluate_failed")
            verdicts.append(failed_step(name, floors.get(name), type(error).__name__))
            continue
        verdict = judge_step(name, results, floors.get(name))
        verdicts.append(verdict)
        measured[name] = {
            "prompt_version": version,
            "cases": results[0].scored_cases,
            "runs": len(results),
            "min_agree": min(r.agree for r in results),
        }
        log_event(
            f"{name}.evaluate_result",
            passed=verdict.passed,
            runs=len(results),
            median_agree=verdict.median_agree,
            floor=verdict.floor.min_agree if verdict.floor else -1,
        )

    report = render(verdicts)
    if args.measure:
        report += "\n```json\n" + json.dumps({"steps": measured}, indent=2) + "\n```\n"
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(report)
    passed = sum(v.passed for v in verdicts)
    log_event("evaluate.done", steps=len(verdicts), passed=passed)
    return 0 if args.measure or passed == len(verdicts) else 1


if __name__ == "__main__":
    sys.exit(guarded(main, "evaluate.failed"))
