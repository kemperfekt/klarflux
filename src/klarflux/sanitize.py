"""Clean text that comes from third parties before it is stored.

Values are written to the sheet as plain text (never as formulas), so this
module only removes invisible control characters, normalises whitespace and
limits length.
"""

from __future__ import annotations

import unicodedata

MAX_TEXT = 500


def clean_text(value: str, max_length: int = MAX_TEXT) -> str:
    """Remove control and format characters, collapse whitespace, cut to length."""
    kept = "".join(
        " " if ch in "\t\n\r" else ch
        for ch in value
        if ch in "\t\n\r" or unicodedata.category(ch) not in {"Cc", "Cf"}
    )
    text = " ".join(kept.split())
    if len(text) > max_length:
        text = text[: max_length - 1].rstrip() + "…"
    return text
