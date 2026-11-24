# ADR-0015: Technology choice

- **Status:** Accepted
- **Date:** 2026-11-24
- **Issue:** #27

## Context

The first increment (walking skeleton) reads e-mail job alerts from Gmail, deduplicates postings, writes them to Google Sheets and runs daily in GitHub Actions (ADR-0002, ADR-0005). Later increments add source connectors, AI-based assessment via provider APIs (ADR-0007) and an evaluation set.

The stack must be simple, well supported by mature libraries for Google APIs and AI providers, cheap to run in CI, and approachable for the candidate, who has basic Python experience. Development is AI-assisted with Claude Code.

## Decision

- **Language:** Python 3.12.
- **Project and dependency management:** [uv](https://docs.astral.sh/uv/) with `pyproject.toml` and a lock file.
- **Code quality:** [ruff](https://docs.astral.sh/ruff/) for linting and formatting; [mypy](https://mypy-lang.org/) in strict mode for type checking.
- **Tests:** [pytest](https://pytest.org/).
- **Data models:** [Pydantic](https://docs.pydantic.dev/) for validated domain models (source, posting, rule, run).
- **Google APIs:** the official Google API client libraries (`google-api-python-client`, `google-auth`) for Gmail and Google Sheets.
- **Project layout:** `src/klarflux/` for the package, `tests/` for tests; one module per seam (sources, storage, qualification, run).
- **AI provider client:** not part of the first increment; chosen in a separate ADR when the first AI-based story is planned (ADR-0007).

## Alternatives considered

- **TypeScript / Node.js** — equally capable, but more tooling overhead and less familiar to the candidate.
- **Google Apps Script** — rejected in ADR-0005.
- **pip + venv, flake8, black** — workable, but uv and ruff are faster and replace several tools each.
- **gspread for Sheets** — simpler API, but a second library next to the official client that is needed for Gmail anyway.

## Consequences

- One language for connectors, qualification, AI integration and tests.
- Strict typing and Pydantic models make the data contracts explicit (P6).
- CI (#28) installs dependencies with uv and runs ruff, mypy and pytest.
- `CLAUDE.md` and `CONTRIBUTING.md` are updated with the concrete commands once this ADR is accepted.
