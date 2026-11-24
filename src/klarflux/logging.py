"""Content-free logging for workflow runs (P8, ADR-0011).

Workflow logs may be visible to others. They must never contain posting
texts, company names, e-mail content or any other personal data. This module
is the only way to write log output: it accepts an event name and technical
values (numbers and booleans) only.
"""

from __future__ import annotations

import re
import sys

EVENT_NAME = re.compile(r"^[a-z][a-z0-9_.]*$")

TechnicalValue = int | float | bool | None


def log_event(event: str, **fields: TechnicalValue) -> None:
    """Write one log line, e.g. ``source.fetched count=12 failed=False``."""
    if not EVENT_NAME.match(event):
        raise ValueError("event names must be lowercase identifiers, e.g. 'source.fetched'")
    for key, value in fields.items():
        if not isinstance(value, int | float | bool | type(None)):
            raise TypeError(f"field '{key}' must be a number, boolean or None")
    parts = [event, *(f"{key}={value}" for key, value in fields.items())]
    sys.stdout.write(" ".join(parts) + "\n")
