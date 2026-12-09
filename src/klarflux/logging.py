"""Content-free logging for workflow runs (P8, ADR-0011).

Workflow logs may be visible to others. They must never contain posting
texts, company names, e-mail content or any other personal data. This module
is the only way to write log output: it accepts an event name and technical
values (numbers and booleans) only.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable

EVENT_NAME = re.compile(r"^[a-z][a-z0-9_.]*$")

TechnicalValue = int | float | bool | None
OWN_MODULES = frozenset({"klarflux", "tools", "tests", "__main__"})
"""Top-level packages whose frames name the location of an error."""


def log_event(event: str, **fields: TechnicalValue) -> None:
    """Write one log line, e.g. ``source.fetched count=12 failed=False``."""
    if not EVENT_NAME.match(event):
        raise ValueError("event names must be lowercase identifiers, e.g. 'source.fetched'")
    for key, value in fields.items():
        if not isinstance(value, int | float | bool | type(None)):
            raise TypeError(f"field '{key}' must be a number, boolean or None")
    parts = [event, *(f"{key}={value}" for key, value in fields.items())]
    sys.stdout.write(" ".join(parts) + "\n")


def error_location(error: BaseException) -> str:
    """Where in Klarflux the error arose, as ``module:line``; never its message."""
    location = "unknown"
    frame = error.__traceback__
    while frame is not None:
        module = frame.tb_frame.f_globals.get("__name__", "")
        if isinstance(module, str) and module.split(".")[0] in OWN_MODULES:
            location = f"{module}:{frame.tb_lineno}"
        frame = frame.tb_next
    return location


def log_error(event: str, error: BaseException) -> None:
    """Log an unhandled error by type and code location only (spike 0009, S8).

    The exception message and the traceback are left out, because either can
    carry content, such as a posting text in a validation error (P8).
    """
    if not EVENT_NAME.match(event):
        raise ValueError("event names must be lowercase identifiers, e.g. 'run.failed'")
    kind = type(error)
    name = (
        kind.__qualname__
        if kind.__module__ == "builtins"
        else f"{kind.__module__}.{kind.__qualname__}"
    )
    sys.stdout.write(f"{event} error_type={name} location={error_location(error)}\n")


def guarded(main: Callable[[], int], event: str) -> int:
    """Run an entry point; an unhandled error is logged by type and gives exit code 1."""
    try:
        return main()
    except Exception as error:
        log_error(event, error)
        return 1
