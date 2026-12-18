"""D1 warning sign: no module grows beyond 300 lines unless listed (#253)."""

from pathlib import Path

ROOT = Path(__file__).parent.parent
MAX_LINES = 300

# Modules beyond the limit when the check was introduced. Each is a
# candidate for an enabler that splits it; take a module off this list
# once it is below the limit (docs/development/quality.md).
EXCEPTIONS = frozenset(
    {
        "src/klarflux/application_check.py",
        "src/klarflux/ats_board.py",
        "src/klarflux/career_sitemap.py",
        "src/klarflux/models.py",
        "src/klarflux/role_fit.py",
        "src/klarflux/role_names.py",
        "src/klarflux/run_steps.py",
        "src/klarflux/sheets.py",
        "src/klarflux/storage.py",
    }
)


def _line_counts() -> dict[str, int]:
    counts = {}
    for folder in ("src", "tools"):
        for path in (ROOT / folder).rglob("*.py"):
            lines = path.read_text(encoding="utf-8").splitlines()
            counts[path.relative_to(ROOT).as_posix()] = len(lines)
    return counts


def test_no_unlisted_module_beyond_limit() -> None:
    too_long = sorted(
        f"{name} ({count} lines)"
        for name, count in _line_counts().items()
        if count > MAX_LINES and name not in EXCEPTIONS
    )
    assert not too_long, f"modules beyond {MAX_LINES} lines: {too_long}; split them (D1)"


def test_exceptions_are_still_needed() -> None:
    counts = _line_counts()
    stale = sorted(name for name in EXCEPTIONS if counts.get(name, 0) <= MAX_LINES)
    assert not stale, f"take these off EXCEPTIONS, they are within the limit: {stale}"
