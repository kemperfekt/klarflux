# CLAUDE.md

Guidance for Claude Code when working in this repository. Read this file completely before making changes.

## Project

Klarflux is an AI-assisted job search system. It analyses job postings against a structured experience inventory, explains its assessment, and learns from the candidate's feedback — while every decision stays with the human.

Read the documents below when the task touches them, not all of them up front. The hard rules in this file always apply.

- [`docs/README.md`](docs/README.md) — documentation map: what is documented where
- [`docs/product/vision.md`](docs/product/vision.md) — goals, MVP scope, non-goals
- [`docs/product/principles.md`](docs/product/principles.md) — principles every change is measured against
- [`docs/architecture/adr/README.md`](docs/architecture/adr/README.md) — accepted architecture decisions
- [`docs/product/glossary.md`](docs/product/glossary.md) — domain terms; use them consistently in code and docs
- [`docs/operations/runbook.md`](docs/operations/runbook.md) — daily check of the run and weekly report (see *Operation*)
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — workflow, Definition of Ready and Definition of Done

## Hard rules

These rules are never broken, regardless of the task.

1. **No real personal data in the repository.** Never write real names, CVs, cover letters, employers of the candidate, salary data, contacts or sheet IDs into code, tests, fixtures, prompts, examples, docs, issues or commit messages. Use the synthetic test candidate only. (ADR-0011)
2. **No content in CI logs.** Logs contain technical information only: counts, durations, status, error types. Never log posting texts, assessments, experience entries or company names. Write log output only through `klarflux.logging.log_event`; `print()` is banned by ruff. (P8)
3. **No external actions by the system.** Do not implement capabilities that send e-mails, applications or messages, or that change rules without human approval. (P1, ADR-0008)
4. **No secrets in code.** Configuration comes from environment variables or git-ignored local files.
5. **Procedures are code, not prompts.** Deterministic steps (fetching, pagination, deduplication, storage) are implemented in code. Prompts are used for judgement only. (P4)
6. **No tool attribution.** Do not add co-author trailers, session links or "generated with" footers to commits, pull requests, issues or files. Authorship is the owner's.
7. **No open weaknesses in public places.** This repository is public. Never write an open, unmitigated weakness with a concrete attack path (hosts, ports, users, credential handling, configuration gaps) into issues, pull requests, commits, comments or files. Track it privately in attentionmatters-dev/Attention-Matters and refer to it publicly only as "open risk, tracked privately" (Attention-Matters `docs/security/threat-modeling.md`). The hook `tools/public_write_guard.py` holds public writes with security terms for the owner's decision.

If a task seems to require breaking one of these rules, stop and ask.

## Working agreement

- **Language.** Repository content stays English (ADR-0010). Everything addressed to the owner is German: start notes, escalation questions, review verdicts and "So kannst du es erklären". Handover comments and pull request texts stay English; when the owner's decision is needed, the session asks in German in the chat.
- **Tone of voice.** Before writing text that readers see in the owner's voice (website and journal texts, README, user-facing UI texts), read the tone-of-voice guide `docs/editorial/tone-of-voice.md` in the owner's private repository attentionmatters-dev/Attention-Matters. It is available only in the owner's editorial sessions. If it cannot be read, do not write such text and say so. Do not copy or quote the guide. Code, ADRs, issues and commit messages are not covered.
- **Dictation:** the owner often dictates, so messages may contain phonetic transcription errors (e.g. "Cloud Code" for "Claude Code"). Interpret them in context; if something stays unclear, ask.
- **Roles (spec-driven).** The owner is the product owner: he sets goals and approves specs. The session is the development team: it owns plan, implementation, merge and the running workflow. Each stage (finding postings, application documents, operation) has a spec in [`docs/specs/`](docs/specs/README.md) with goal, behaviour, metrics and acceptance criteria. The owner approves specs and accepts a stage against its metrics; he does not approve single pull requests and does not review code. Owner is the development role; candidate is the role in the product (see glossary). (Spike 0010)
- **Idea intake.** A request from the owner is not built at once. It becomes an issue with the label `intake`. The session assesses whether and how it fits the specs and proposes it for the next spec round, or defers it with a reason. Only fixes for a failed or partial run are built immediately.
- **Operation.** After each daily run the session checks run status and the spec metrics and reports deviations the same day. Once a week it reports the metrics against the specs.
- **Freeze.** While a stage misses its metrics, only work from its approved spec and fixes for failed runs are built.
- **Start from the issue.** A build session starts from an issue number alone: the issue, linked docs and the last handover comment. No prompt is copied between chats. If the issue does not meet the Definition of Ready, say what is missing instead of building.
- **Start note, then build.** At the start, one short message in German: what will be built, which modules it touches, its size, and any decision coming up. Then build without waiting for approval.
- **Escalate only these**, one question at a time, as effect, risk and cost with a recommendation: changes to an approved spec (behaviour the candidate sees), deviations from an acceptance criterion, ADR-worthy choices, and raised risks. Everything else (structure, libraries within the stack, test design, refactoring within the issue) the session decides and records in the pull request.
- **No code review by the owner.** If a change needs an independent look, a separate review session checks it and reports its verdict in plain words.
- **Handover in the issue.** A session ends with a comment on its issue: state, open points, next step.
- **What's next.** When the owner asks what comes next, answer from the repository: the issue with an open handover comment first, otherwise the top ready issue on the board; name it with its number and one sentence.
- **One question at a time**, preferably multiple choice with a free-text option.
- **One step at a time** for tasks the owner does himself; check each step before giving the next.
- **No changes to ADRs, principles or project rules without agreement.** Show the proposed wording first. Other docs are kept current as part of the work.
- **Honest assessments**, no flattery.
- **Mark hypotheses.** Ideas that are plausible but not proven are recorded in [`docs/product/hypotheses.md`](docs/product/hypotheses.md) with signals for and against and a review point, referenced by ID where they are used, and tested in the owner's own use.
- **Guard the scope.** Ideas outside the current increment become coarse backlog items (label `later`), not stories. Stories are refined just in time.
- **Verify before recommending.** Establish the cause of a problem with a test before proposing a fix. After a fix, check every affected place: files, commits, issues and pull requests.
- **State lives in the repository, not in the chat.** After every merge, check that the board, issues, CHANGELOG and docs are current, so that a new session can continue from the repository alone.
- **Merging.** A pull request that implements an approved spec without deviation merges when CI is green and the evaluation passes. Specs, ADRs, changes to principles or project rules, and any deviation from a spec wait for the owner's approval. Never propose a pull request for merging without green checks. Before a stage is accepted, the session states the CI result, the evaluation result and the measured metrics against the spec, and adds "So kannst du es erklären" in a few sentences.

## Keeping sessions small

- **One session per phase.** Planning (slicing, refinement) and building happen in separate sessions. A planning session ends with a handover prompt: issue number, files to touch, acceptance criteria, open points. A fix gets its own session.
- **Read selectively.** Find code with grep and read excerpts; never read a file of more than 300 lines in full.
- **Test in stages.** While working, run only the affected test files (`uv run pytest tests/test_<module>.py`). Run the full checks once, before pushing.

## How to work

- **One story per branch and pull request.** Reference the issue in the PR description.
- **Never push to `main` directly.** Every change reaches `main` through a pull request, and a pull request is merged only when all CI checks are green and, where *Merging* requires it, the owner has approved it. (The ruleset *protect main* enforces this: squash merges only, the checks *Lint, type check and test*, *Commit hygiene* and *Secret and data scan* required, no bypass.)
- **Small increments.** Prefer the simplest solution that relieves the current constraint (D1). Structural work without direct user benefit belongs in an explicit enabler story (D2).
- **Decisions.** An ADR is written only for a decision that is hard to reverse or shapes several future increments: storage, runtime, external services, data model, security boundaries, or a change to a principle. Everything else is recorded where it happens, as a short comment on the issue or in the pull request ("Decision: … because …"). When in doubt, ask once. Never change the content of accepted ADRs; supersede them. When a referenced document moves, only its paths and links may be corrected.
- **Ask before deciding** when a product question is ambiguous or a choice falls under *Escalate only these*; otherwise decide within the frame and record the decision in the pull request.
- **Tests first-class.** Every change includes tests. Changes to prompts must pass the evaluation set.
- **Docs stay current.** Update README, glossary, CHANGELOG and affected docs in the same pull request.

## Conventions

- **Language:** English for code, docs, ADRs, issues and commits. (ADR-0010)
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/), e.g. `feat: extract requirements from posting`, `docs: add ADR-0012`.
- **Versioning:** Semantic Versioning; user-visible changes are recorded in `CHANGELOG.md`.
- **Stack:** Python 3.12 with uv, ruff, mypy (strict), pytest and Pydantic (ADR-0015).
- **Session setup:** at the start of every session, run `uv sync`, `uv run pre-commit install` and `uv run pre-commit run --all-files`, and report the result to the owner in one line, including whether the personal data denylist is present locally. Fix a failing or missing hook before the first commit; never bypass a hook (`--no-verify`, `SKIP`). Secret scanning (gitleaks) runs in CI only.
- **Before pushing, run the same checks as CI:**

  ```
  uv sync
  uv run ruff check
  uv run ruff format --check
  uv run mypy
  uv run pytest
  uv run python tools/check_commit_hygiene.py origin/main..HEAD
  uv run python tools/check_personal_data.py
  ```

- **Pull request titles** follow Conventional Commits; they become the commit on `main`.
- **Personal data denylist:** the list of personal terms is never stored in the repository and never requested in the chat. Locally it lives in the git-ignored file `.denylist`, in CI in the secret `KLARFLUX_DENYLIST`.
- **Commit identity:** `attentionmatters-dev <206081446+attentionmatters-dev@users.noreply.github.com>`. Project settings in `.claude/settings.json` disable attribution; the *Commit hygiene* CI job rejects violations (see CONTRIBUTING.md).
- **Dependencies:** add them with `uv add <package>` (or `uv add --dev <package>`). Commit `pyproject.toml` together with `uv.lock`; if `uv.lock` cannot be generated locally, the *Lock dependencies* workflow updates it on the branch.
