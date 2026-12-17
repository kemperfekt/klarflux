"""Shape of a batch answer that left postings without a valid answer (P8).

Logs counts only, never the answer text, so that the cause of invalid answers can
be established from the CI log: whether the model wrote text before or after the
JSON array, how long the array was, and how many output tokens it used.
"""

from __future__ import annotations

from klarflux.ai import Completion
from klarflux.logging import log_event


def shape(completion: Completion) -> dict[str, int]:
    text = completion.text
    start = text.find("[")
    end = text.rfind("]")
    return {
        "output_tokens": completion.output_tokens,
        "text_chars": len(text),
        "chars_before_array": start if start >= 0 else len(text),
        "chars_after_array": len(text) - end - 1 if end >= 0 else 0,
        "lines": text.count("\n") + 1 if text else 0,
    }


def log_invalid_batch(step: str, completion: Completion, size: int, answered: int) -> None:
    """One line per batch with postings left without a valid answer."""
    log_event(
        f"{step.replace('-', '_')}.invalid_batch",
        size=size,
        answered=answered,
        max_tokens_hit=completion.stop_reason == "max_tokens",
        **shape(completion),
    )
