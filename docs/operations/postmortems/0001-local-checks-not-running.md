# Post-mortem 0001: Local checks did not run in agent sessions

- **Purpose:** Post-mortem: why local checks did not run in agent sessions, and the actions taken.
- **Date:** 2026-12-01
- **Issue:** #183
- **Severity:** Control failure without known impact
- **Status:** Closed record

## What happened

On 2026-12-01 an agent session installed the pre-commit hooks as CLAUDE.md requires, and the first commit failed: the gitleaks hook builds gitleaks from source and needs Go module servers that the session's network does not reach. Since the hooks were introduced on 2026-11-24 (#40), about 70 commits had reached `main` without this failure. The hooks were therefore most likely never installed in agent sessions, so gitleaks, ruff, the personal data scan and commit hygiene did not run locally. The local denylist scan would not have worked there either, because agent sessions have no `.denylist`; it passes silently without one.

## Impact

None found. Every commit on `main` came through a pull request whose CI checks, including the secret and data scan, were green. Two exceptions: the bootstrap commit, which introduced CI and whose own run was green, and #60, where a server error during the merge left the pull request unmerged and the commit on `main` without a run on `main`; its pull request checks were green.

## Causes

- **Technical:** the gitleaks hook depends on downloads the agent environment blocks; the denylist scan depends on a file that only exists on the owner's machine.
- **Setup:** the owner works from a smartphone and has no local development environment; every commit is made in an agent session. The hooks were designed for a local machine and never ran where commits are actually made.
- **Technical:** git hooks live in `.git/hooks` and are not part of a clone. Every agent session starts from a fresh clone, so the hooks exist only if the session installs them; without them, commits succeed silently. The manual checklist in CLAUDE.md ("Before every commit") lists every local check except gitleaks, so working through it looked complete.
- **Process:** the rule said "install the hooks", not "show that they run". Nobody checked, and `docs/architecture/security.md` claimed a protection that did not operate in agent sessions.

## What we cannot reconstruct

Agent sessions leave no record of the commands they ran. Why earlier sessions skipped the hook installation, and whether any session bypassed a hook, cannot be established. The causes above are the most plausible explanations, not findings.

## Actions

- gitleaks runs in CI only; the local hooks are the ones that work in every session.
- Every session runs all hooks once at the start and reports the result, including whether the denylist is present.
- The docs describe only checks that actually run, and name the missing branch protection as an accepted risk.
- Follow-up (#185): make the start check independent of the agent following a rule, for example a Claude Code `SessionStart` hook in `.claude/settings.json`, and find a way to see in a pull request that the local checks ran. Evaluate existing tools before building anything. Result in [spike 0007](../../research/spikes/0007-seeing-that-checks-ran.md): repository hooks do not run in the owner's sessions; CI is the binding and visible control, and the agent states the CI result before every merge.

## Lesson

A documented control is not an operating control, and a control that can fail silently is a design flaw. For every check we agree on, we also agree how we see that it ran.
