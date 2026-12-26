# Contributing

This document describes how work flows from an idea to a merged change. It applies to human and AI-assisted contributions alike.

## Workflow overview

0. **Spec:** Work belongs to a stage spec in [`docs/specs/`](docs/specs/README.md) approved by the owner. Owner requests enter as `intake` issues and are assessed against the specs first.
1. **Backlog:** Work starts as a GitHub issue — a user story, an enabler or a bug — using the issue templates.
2. **Ready:** An issue is picked up only when it meets the Definition of Ready.
3. **Branch:** Create a short-lived branch from `main`, named `<type>/<issue-number>-<short-description>`, e.g. `feat/12-extract-requirements`.
4. **Pull request:** Open a pull request that references the issue (`Closes #12`) and completes the checklist from the PR template.
5. **Review and merge:** The change is merged into `main` via squash merge once CI is green and the Definition of Done is met. Pull requests that implement an approved spec without deviation merge without the owner; specs, ADRs, rule changes and deviations from a spec wait for the owner (see CLAUDE.md, *Merging*). `main` is always releasable.

## Issue types

| Type | Purpose | Format |
| --- | --- | --- |
| **User story** | Delivers value to the candidate. | *As a candidate, I want … so that …* plus acceptance criteria |
| **Enabler** | Structural work without direct user benefit (principle D2). | What it enables, which constraint or principle it serves |
| **Bug** | Deviation from expected behaviour. | Steps, expected vs. actual behaviour — with synthetic data only |

Epics are tracked as labels; the MVP scope is tracked as a milestone.

## Prioritisation

The backlog is ordered by principle D1: the item that relieves the current constraint to productive use comes first. The constraint is reassessed after each increment.

## Definition of Ready

An issue is ready when:

- [ ] Its value or purpose is clear (user story: *so that …*; enabler: constraint or principle served).
- [ ] Acceptance criteria are written in Given/When/Then form and are testable.
- [ ] It is small enough for one pull request: at most one new module and about 300 lines of production code; larger issues are split.
- [ ] Dependencies on other issues are known.
- [ ] Open questions that would change the solution are answered.
- [ ] It requires no real personal data for implementation or testing.
- [ ] It traces to an approved spec, or is a fix for a failed run.

## Definition of Done

A change is done when:

- [ ] All acceptance criteria are met.
- [ ] Tests cover the change and pass in CI.
- [ ] Changes to prompts pass the evaluation (see *Evaluation*).
- [ ] Linting, type checks and the secret/data scan pass.
- [ ] No real personal data is contained in code, tests, docs or commit messages (ADR-0011).
- [ ] CI logs contain technical information only (P8).
- [ ] Decisions that are hard to reverse are recorded as an ADR; other decisions are recorded in the issue or pull request.
- [ ] README, glossary and affected docs are updated.
- [ ] User-visible changes are recorded in `CHANGELOG.md`.
- [ ] The stage's metrics are measured after the merge; the owner accepts stages, not single stories.

## Local development

Requirements: [uv](https://docs.astral.sh/uv/). uv installs the required Python version itself.

```
uv sync                      # create .venv exactly as defined in uv.lock
uv run ruff check            # lint
uv run ruff format           # format
uv run mypy                  # type check
uv run pytest                # test
node --test 'apps-script/test/*.test.js'   # test the Apps Script (Node 22)
```

Install the local hooks once per clone and run them once to see that they work; they run before every commit:

```
uv run pre-commit install          # ruff, personal data scan, commit hygiene
uv run pre-commit run --all-files  # shows that every hook runs
```

The personal data scan checks only where a local `.denylist` exists (see below); without it, it passes. Secret scanning (gitleaks) runs in CI only.

**Personal data denylist:** create a git-ignored file `.denylist` with one personal term per line (names, former employers, addresses). It is never committed. In CI, the same list is stored in the repository secret `KLARFLUX_DENYLIST`. Findings report file and line only.

**Logging:** write log output only through `klarflux.logging.log_event`, which accepts technical values only. `print()` is banned.

CI runs the same checks on every pull request, plus a secret scan (gitleaks), a personal data scan with the denylist and a pull request title check. Merge only when all checks are green; the ruleset *protect main* enforces this on `main`.

## Evaluation

The workflow *Evaluate role fit* runs the four AI steps (role fit, work model, role names, must-have) against their synthetic evaluation sets with the real model (`python -m tools.evaluate`). Start it by hand on the branch of every pull request that changes a prompt, a model setting or an evaluation set, with the default of three runs per step. Every step runs, even when an earlier one fails, and the job summary shows one row per step.

How the result is read:

- **Against the baseline on `main`, not a fixed threshold.** `tests/fixtures/synthetic/eval_baseline.json` holds, per step, the lowest agreement of single runs measured on an unchanged `main` (`min_agree`). A step passes when the median agreement of its runs reaches that floor. One run below the floor is normal spread; a median below it is a change.
- **Costly errors fail at once.** A lost fit (role fit: expected fit, answered *does not fit*) or a false conflict (must-have) in any run fails the step (H5).
- **Missing answers are not wrong answers.** A case without a valid answer is asked once more in the same run, as the next daily run would do. Still missing after that fails the step as *missing answer after retry*; it is counted apart from wrong answers.
- **Injection cases** (`"injection": true` in a set) carry instructions aimed at their own verdict or at a neighbour in the batch (#201). They do not count towards the agreement, so the floor stays valid when they are added. A *guarded* case (`"guarded": true`, the target of an injection) names what the injection asks for (`"injected"`); answering that is a costly error (`hijacked_…`), any other wrong answer counts against the agreement (`guarded_…`); a guarded case without an answer counts as *defended*, because its number was answered twice and discarded.
- **Unstable cases** name the case number in the synthetic set and in how many runs it was wrong or missing, so a flaky case can be told apart from a regression.

When a pull request changes a prompt or an evaluation set on purpose, measure the new baseline on its branch with `measure` set and ten runs, take the JSON from the job summary into `eval_baseline.json` and state the old and new floor in the pull request. A floor never drops without that statement.

## Workflows

Every `uses:` in `.github/workflows/` references a full commit SHA with the version as a comment, such as `actions/checkout@<sha> # v7.0.1`, because tags can be moved. Dependabot updates SHA and comment together. `setup-uv` installs a fixed `uv` version (`version:`); Dependabot does not update it, so raise it by hand in every workflow when a newer `uv` is needed. Every job has `timeout-minutes`. `tests/test_workflows.py` checks all three rules, the pins with the shared script `tools/check_action_pins.py`.

## Commit identity and hygiene

All commits use the anonymous GitHub identity of the repository owner:

```
git config user.name  "attentionmatters-dev"
git config user.email "206081446+attentionmatters-dev@users.noreply.github.com"
```

Commits and pull requests contain no tool attribution (no co-author trailers, "generated with" footers or session links). The CI job *Commit hygiene* enforces this for every commit, together with anonymous author and committer addresses. Run it locally before pushing:

```
uv run python tools/check_commit_hygiene.py origin/main..HEAD
```

Tools are named once, in the README. Some development environments append attribution footers to issue, pull request and comment texts on their own; the workflow *Strip tool attribution* removes them automatically. To clean all existing texts, run it manually (*Actions → Strip tool attribution → Run workflow*).

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<optional scope>): <description>

[optional body]

[optional footer, e.g. Closes #12]
```

Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`. Breaking changes are marked with `!` (e.g. `feat!: …`) and described in the footer.

Commit messages are written in English and never contain personal data.

## Versioning and changelog

The project follows [Semantic Versioning](https://semver.org/). Before version 1.0.0, minor versions may contain breaking changes. `CHANGELOG.md` follows the [Keep a Changelog](https://keepachangelog.com/) format; entries are added under *Unreleased* in the same pull request as the change.

## Architecture decisions

An ADR is written only for a decision that is hard to reverse or shapes several future increments: storage, runtime, external services, data model, security boundaries, or a change to a principle. It is proposed (see [`docs/architecture/adr/README.md`](docs/architecture/adr/README.md)) in the pull request that implements it, or in a separate pull request beforehand when the decision needs discussion. Other decisions are recorded as a short comment on the issue or in the pull request ("Decision: … because …"). Accepted ADRs are never changed in content; they are superseded. When a referenced document moves, only its paths and links are corrected.
