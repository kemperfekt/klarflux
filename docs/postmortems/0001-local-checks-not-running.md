# Post-mortem 0001: Local checks did not run in agent sessions

- **Date:** 2026-12-01
- **Issue:** #183
- **Severity:** Control failure without known impact

## What happened

On 2026-12-01 an agent session installed the pre-commit hooks as CLAUDE.md requires, and the first commit failed: the gitleaks hook builds gitleaks from source and needs Go module servers that the session's network does not reach. Since the hooks were introduced on 2026-11-24 (#40), about 70 commits had reached `main` without this failure. The hooks were therefore most likely never installed in agent sessions, so gitleaks, ruff, the personal data scan and commit hygiene did not run locally. The local denylist scan would not have worked there either, because agent sessions have no `.denylist`; it passes silently without one.

## Impact

None found. Every commit on `main` came through a pull request whose CI checks, including the secret and data scan, were green. Two exceptions: the bootstrap commit, which introduced CI and whose own run was green, and #60, where a server error during the merge left the pull request unmerged and the commit on `main` without a run on `main`; its pull request checks were green.

## Causes

- **Technical:** the gitleaks hook depends on downloads the agent environment blocks; the denylist scan depends on a file that only exists on the owner's machine.
- **Process:** the rule said "install the hooks", not "show that they run". Nobody checked, and `docs/security.md` claimed a protection that did not operate in agent sessions.

## Actions

- gitleaks runs in CI only; the local hooks are the ones that work in every session.
- Every session runs all hooks once at the start and reports the result, including whether the denylist is present.
- The docs describe only checks that actually run, and name the missing branch protection as an accepted risk.

## Lesson

A documented control is not an operating control. For every check we agree on, we also agree how we see that it ran.
