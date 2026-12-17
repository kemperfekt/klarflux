"""Counts-only diagnosis of invalid batch answers (P8)."""

from __future__ import annotations

import pytest

from klarflux.ai import Completion
from klarflux.invalid_batch import log_invalid_batch, shape


def test_shape_counts_text_around_the_array() -> None:
    completion = Completion('Thinking\n[{"id": 1}]\nDone', 10, 42, "end_turn")
    assert shape(completion) == {
        "output_tokens": 42,
        "text_chars": 25,
        "chars_before_array": 9,
        "chars_after_array": 5,
        "lines": 3,
    }


def test_shape_of_an_answer_without_array() -> None:
    assert shape(Completion("no list", 1, 2))["chars_before_array"] == 7
    assert shape(Completion("", 1, 0))["lines"] == 0


def test_log_line_holds_counts_only(capsys: pytest.CaptureFixture[str]) -> None:
    secret = "Example Analytics GmbH"
    log_invalid_batch(
        "role-fit", Completion(f"[{{'reason': '{secret}'", 1, 8000, "max_tokens"), 20, 7
    )
    out = capsys.readouterr().out
    assert out.startswith("role_fit.invalid_batch size=20 answered=7 max_tokens_hit=True")
    assert secret not in out
