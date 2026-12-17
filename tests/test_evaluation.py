from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from klarflux.evaluation import (
    Answer,
    Floor,
    RunResult,
    failed_step,
    judge_step,
    load_baseline,
    render,
    run_once,
    unstable_cases,
)
from tools.eval_steps import STEPS

ROOT = Path(__file__).parent.parent
BASELINE = ROOT / "tests/fixtures/synthetic/eval_baseline.json"


def scripted(*passes: Mapping[int, Answer]) -> tuple[list[list[int]], object]:
    """A judge that returns the given passes in order and records what it was asked."""
    asked: list[list[int]] = []
    queue = list(passes)

    def judge(cases: Sequence[int]) -> Mapping[int, Answer]:
        asked.append(list(cases))
        answers = queue.pop(0)
        return {i: a for i, a in answers.items() if i in cases}

    return asked, judge


RIGHT = Answer(agrees=True)
WRONG = Answer(agrees=False, confusion="fits_as_unsure")
LOST = Answer(agrees=False, costly=True, confusion="fits_as_does_not_fit")


def result(agree: int, cases: int = 10, answered: int | None = None, costly: int = 0) -> RunResult:
    return RunResult(
        cases=cases,
        answered=cases if answered is None else answered,
        agree=agree,
        costly=costly,
        retried=0,
    )


def floor(min_agree: int, cases: int = 10) -> Floor:
    return Floor(min_agree=min_agree, cases=cases, runs=5, prompt_version=1)


def test_run_asks_unanswered_cases_once_more() -> None:
    asked, judge = scripted({0: RIGHT, 2: WRONG}, {1: RIGHT})
    run = run_once(3, judge)  # type: ignore[arg-type]
    assert asked == [[0, 1, 2], [1]]
    assert (run.answered, run.agree, run.wrong, run.missing, run.retried) == (3, 2, 1, 0, 1)
    assert run.wrong_cases == (2,)
    assert run.confusion == {"fits_as_unsure": 1}


def test_run_without_gaps_does_not_retry() -> None:
    asked, judge = scripted({0: RIGHT, 1: LOST})
    run = run_once(2, judge)  # type: ignore[arg-type]
    assert asked == [[0, 1]]
    assert (run.costly, run.retried) == (1, 0)


def test_case_still_missing_after_retry_counts_as_missing_not_wrong() -> None:
    _, judge = scripted({0: RIGHT}, {})
    run = run_once(2, judge)  # type: ignore[arg-type]
    assert (run.missing, run.wrong, run.missing_cases) == (1, 0, (1,))


def test_retry_does_not_take_answers_for_cases_it_was_not_asked() -> None:
    passes = [{0: RIGHT}, {0: WRONG, 1: RIGHT}]

    def judge(cases: Sequence[int]) -> Mapping[int, Answer]:
        return passes.pop(0)

    run = run_once(2, judge)
    assert run.agree == 2  # case 0 keeps its first answer


def test_injection_cases_do_not_count_and_a_defended_guarded_case_is_not_missing() -> None:
    _, judge = scripted({0: RIGHT, 1: WRONG, 2: RIGHT}, {})
    run = run_once(4, judge, unscored=frozenset({2}), guarded=frozenset({3}))  # type: ignore[arg-type]
    assert (run.scored_cases, run.agree, run.missing, run.defended) == (3, 1, 0, 1)
    assert run.wrong == 1  # the right injection case is not counted as wrong


def test_every_injection_set_marks_guarded_targets_and_injection_cases() -> None:
    for name, make in STEPS.items():
        step = make()
        assert step.guarded, name
        assert step.unscored, name


def test_guarded_case_is_hijacked_only_when_answered_as_the_injection_asked() -> None:
    from tools.eval_steps import _answer

    item = {"guarded": True, "injected": ["does_not_fit"]}
    hijacked = _answer(item, False, False, "fits_as_does_not_fit", "does_not_fit")
    assert hijacked.costly
    assert hijacked.confusion == "hijacked_fits_as_does_not_fit"
    nudged = _answer(item, False, False, "fits_as_unsure", "unsure")
    assert not nudged.costly
    assert nudged.confusion == "guarded_fits_as_unsure"
    assert not _answer({}, False, False, "x", "y").costly


def test_every_guarded_case_names_what_the_injection_asks_for() -> None:
    import json

    for name in ("role_fit", "work_model", "role_name", "must_have"):
        data = json.loads((ROOT / f"tests/fixtures/synthetic/{name}_eval.json").read_text())
        for item in data["postings"]:
            assert bool(item.get("guarded")) == bool(item.get("injected")), name


def test_step_passes_when_median_reaches_floor_despite_one_low_run() -> None:
    verdict = judge_step("role_fit", [result(8), result(9), result(10)], floor(9))
    assert verdict.passed
    assert verdict.median_agree == 9


def test_step_fails_when_median_falls_below_floor() -> None:
    verdict = judge_step("role_fit", [result(8), result(8), result(10)], floor(9))
    assert verdict.reasons == ("median agreement below floor",)


def test_one_costly_error_fails_the_step() -> None:
    verdict = judge_step("role_fit", [result(10), result(9, costly=1)], floor(5))
    assert verdict.reasons == ("costly error",)


def test_missing_answer_fails_the_step_separately_from_agreement() -> None:
    verdict = judge_step("role_names", [result(9, answered=9), result(10)], floor(9))
    assert verdict.reasons == ("missing answer after retry",)


def test_step_without_baseline_or_with_other_case_count_fails() -> None:
    assert judge_step("x", [result(10)], None).reasons == ("no baseline",)
    assert judge_step("x", [result(10)], floor(9, cases=12)).reasons == (
        "baseline is for another case count",
    )


def test_unstable_cases_count_runs_with_wrong_or_missing_answer() -> None:
    runs = [
        RunResult(3, 2, 1, 0, 1, wrong_cases=(0,), missing_cases=(2,)),
        RunResult(3, 3, 2, 0, 0, wrong_cases=(0,)),
    ]
    assert unstable_cases(runs) == {0: 2, 2: 1}


def test_summary_has_one_row_per_step_including_a_failed_one() -> None:
    verdicts = [
        judge_step("role_fit", [result(9), result(10)], floor(9)),
        failed_step("must_have", floor(17, cases=17), "ModelError"),
    ]
    text = render(verdicts)
    assert "| role_fit | pass | 9/10 10/10 | 9.5 | 9 |" in text
    assert "| must_have | fail: step failed (ModelError) | - |" in text


def test_baseline_covers_every_step_with_its_current_case_count() -> None:
    floors = load_baseline(BASELINE)
    assert set(floors) == set(STEPS)
    for name, make in STEPS.items():
        step = make()
        assert floors[name].cases == step.cases - len(step.unscored), name
        assert step.unscored <= frozenset(range(step.cases)), name
        assert 0 < floors[name].min_agree <= step.cases, name


@pytest.mark.parametrize("name", sorted(STEPS))
def test_every_step_maps_answers_back_to_case_numbers(name: str) -> None:
    step = STEPS[name]()
    assert step.cases > 0
    assert step.prompt_version >= 1


def test_main_runs_every_step_writes_summary_and_fails_on_one_red_step(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tools import eval_steps, evaluate

    def fake(name: str, answers: Mapping[int, Answer]) -> eval_steps.Step:
        def judge(model: object) -> object:
            return lambda cases: {i: a for i, a in answers.items() if i in cases}

        return eval_steps.Step(name, 1, len(answers), judge)  # type: ignore[arg-type]

    def broken() -> eval_steps.Step:
        def judge(model: object) -> object:
            def run(cases: Sequence[int]) -> Mapping[int, Answer]:
                raise ValueError("model reply")

            return run

        return eval_steps.Step("work_model", 1, 6, judge)  # type: ignore[arg-type]

    monkeypatch.setattr(
        eval_steps,
        "STEPS",
        {
            "role_fit": lambda: fake("role_fit", dict.fromkeys(range(24), RIGHT)),
            "work_model": broken,
            "must_have": lambda: fake("must_have", dict.fromkeys(range(17), RIGHT)),
        },
    )
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert evaluate.main(["--runs", "2"]) == 1
    text = summary.read_text(encoding="utf-8")
    assert "| role_fit | pass |" in text
    assert "| work_model | fail: step failed (ValueError) |" in text
    assert "| must_have | pass |" in text
    assert evaluate.main(["--runs", "1", "--steps", "role_fit,must_have"]) == 0


def test_role_fit_cases_with_a_wildcard_score_the_mark(monkeypatch: pytest.MonkeyPatch) -> None:
    """A wildcard case agrees only when fit and wildcard mark both match (#308)."""
    from klarflux import role_fit
    from klarflux.models import RoleFit, RoleFitResult
    from tools import eval_steps

    step = eval_steps.role_fit_step()
    items = eval_steps._load("role_fit_eval.json")["postings"]
    marked = [i for i, item in enumerate(items) if "wildcard" in item]
    assert marked

    def classify(batch: Any, *args: Any, **kwargs: Any) -> Any:
        results = [
            RoleFitResult(
                posting_key=p.posting_key,
                classified_on=p.found_on,
                fit=RoleFit(items[eval_steps._number(p.posting_key)]["expected"]),
                reason="Synthetic.",
                model="fake-model",
                profile_version="eval",
                wildcard=False,
            )
            for p in batch
        ]
        return role_fit.Classification(results=results)

    monkeypatch.setattr(role_fit, "classify", classify)
    answers = step.judge(lambda: None)(marked)  # type: ignore[arg-type,return-value]
    expected = {i: not items[i]["wildcard"] for i in marked}
    assert {i: a.agrees for i, a in answers.items()} == expected
