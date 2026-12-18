# ADR-0009: GitHub Issues and Projects as backlog

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

The project follows a professional development process with epics, user stories and acceptance criteria. Traceability from story to code is important for a reference project.

## Decision

The backlog lives in GitHub Issues with a GitHub Projects board. Epics are tracked via labels or milestones. User stories carry acceptance criteria in Given/When/Then form. Each story is implemented in a pull request that references its issue.

## Alternatives considered

- **Markdown files in the repository** — no board, weaker linking to pull requests.
- **External tool (e.g. Jira)** — additional tool, separated from the code.

## Consequences

Traceability from story to commit comes for free. Issue templates for stories and bugs are part of the repository setup.
