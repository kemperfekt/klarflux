import json
from pathlib import Path

import pytest

from tools.evaluate_role_fit import EVAL_SET, first_ranked_first

GROUP = {"rank": [(2, "b"), (1, "a"), (3, "c")]}


@pytest.mark.parametrize(
    ("priorities", "held"),
    [
        ({"a": 90, "b": 60, "c": 30}, 1),
        ({"a": 90, "b": 30, "c": 60}, 1),
        ({"a": 60, "b": 60, "c": 30}, 0),
        ({"a": None, "b": 10, "c": 5}, 0),
        ({"a": 90, "b": None, "c": 5}, 0),
    ],
)
def test_expected_first_needs_the_strictly_highest_priority(
    priorities: dict[str, int | None], held: int
) -> None:
    assert first_ranked_first(priorities, GROUP) == held


def test_evaluation_set_has_a_ranked_group() -> None:
    data = json.loads(Path(EVAL_SET).read_text(encoding="utf-8"))
    ranked = [p for p in data["postings"] if p.get("order_group") == "rank"]
    assert sorted(p["order"] for p in ranked) == [1, 2, 3]
