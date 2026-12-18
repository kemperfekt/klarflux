# Spike 0007: Seeing that agreed checks actually ran

- **Purpose:** Research record: how to see that agreed checks actually ran.
- **Issue:** #185
- **Date:** 2026-12-01
- **Status:** Findings complete; recommendation below.

## Question

Post-mortem 0001 found that local checks most likely never ran in agent sessions, unnoticed. How can we make sure that agreed checks run and that we see when they do not, without infrastructure beyond a single-user project?

## Findings

1. **Repository hooks do not run in the owner's sessions.** The owner works in cloud sessions started from a smartphone, within a project. According to the Claude Code documentation, such sessions load `CLAUDE.md` and skills from the repository, but not the hooks, permission rules or `env` in `.claude/settings.json`. A `SessionStart` hook would therefore not run there. This session confirmed it: the attribution settings in `.claude/settings.json` did not apply; only `CLAUDE.md` and the CI *Commit hygiene* job kept attribution out.
2. **Git hooks need an action in every session.** They are not part of a clone (post-mortem 0001).
3. **CI is the only control that runs independently of the session and is visible.** Every pull request shows its check runs: lint, types, tests, commit hygiene, gitleaks and the denylist scan with the real list. CI covers every local check.
4. **Nothing enforces "merge only when green".** Rulesets and branch protection are not available for this private repository on the current plan; GitHub asks for GitHub Pro or a public repository.

## Recommendation

- CI is the binding control. Local hooks are an early warning only, not a control.
- Keep the session start check in CLAUDE.md; it is cheap and makes a missing hook visible.
- Before the owner merges, the agent states the CI result of the pull request explicitly. A pull request without green checks is not proposed for merging.
- Accept the missing merge enforcement until publication; the prepared ruleset becomes active then (#36). Recorded as an accepted risk in `docs/architecture/security.md`.
- No `SessionStart` hook and no environment setup script: neither would run reliably where commits are made.

## Limits

The documentation describes cloud threads in projects; the owner's sessions behave consistently with it, but this was observed in one session only.
