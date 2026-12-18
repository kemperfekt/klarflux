# Security policy

## Supported versions

Only the current state of `main` is supported. There are no maintained release branches.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability. Report it privately through GitHub's private vulnerability reporting: on the repository's **Security** tab, choose **Report a vulnerability**.

Include what is affected (file, workflow or setting), how to reproduce it and the possible impact. Do not include personal data, credentials or real job postings; synthetic examples are enough.

Klarflux is maintained by one person. Reports are acknowledged within seven days where possible; fixes are made through a normal pull request, and the advisory is published once the fix is on `main`.

## Open risks found by the maintainer

The same rule applies to the maintainer and to the tools working for the owner: an open, unmitigated weakness with a concrete attack path is never written into a public issue, pull request, commit, comment or file. It is tracked privately, and the public threat model names it only as "open risk, tracked privately". The hook `tools/public_write_guard.py` holds public writes with security terms for a human decision.

## Scope

In scope: the code, workflows and configuration in this repository. Out of scope: services Klarflux reads from (job boards, e-mail alerts, Google services) and the candidate's own data stores.
