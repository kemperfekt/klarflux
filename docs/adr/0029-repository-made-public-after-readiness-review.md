# ADR-0029: Repository made public after readiness review

- **Status:** Accepted
- **Date:** 2026-12-02

## Context

ADR-0006 kept the repository private until a review confirmed that no personal data is contained in code, history, configuration or logs, and required a license to be chosen before going public. Klarflux is meant to be a public reference project that others can read and reuse.

## Decision

The public-readiness review was held on 2026-12-02. It confirmed that:

- the current state of the repository contains no personal data;
- the commit history contains no personal data;
- CI logs contain technical information only and no content (P8).

The repository is public from 2026-12-02. It is licensed under the MIT License, with "kemperfekt" as copyright holder. MIT fits a reference project: anyone may read, reuse and adapt the code with little friction, while the copyright notice and the disclaimer of warranty are kept.

This record supersedes ADR-0006.

## Alternatives considered

- **Apache License 2.0** — adds an explicit patent grant and more conditions; more than a small reference project needs.
- **GPL-3.0** — requires derived work to stay open source, which hinders reuse in other projects.
- **No license** — all rights reserved by default, so others could read but not legally reuse the code.

## Consequences

Anyone can see the code, the history, issues and CI logs. The hard rules on personal data (ADR-0011) and content-free logs (P8) now protect public material, so every pull request is checked against them before merging. Follow-up work for publication, such as an enforced branch ruleset and a `SECURITY.md`, is tracked separately (#36).
