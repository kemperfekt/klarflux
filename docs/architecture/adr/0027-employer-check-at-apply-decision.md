# ADR-0027: Employer check at the apply decision

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

ADR-0014 planned an employer litmus test in coarse qualification, on the precondition that automated access to public employer pages is permitted. Spike 0004 (#16) found that kununu, Glassdoor, Indeed and Comparably all prohibit automated retrieval and offer no API a candidate can use. Search engine results often show the key figures, kununu figures rarely; small employers often have no reviews; names are ambiguous.

The candidate considers drafting documents for an employer with a poor work environment the worst outcome of the search. The check matters most where work is about to be invested: at the apply decision, not for every posting.

## Decision

The employer check is a step of the application skill (ADR-0025) and runs before any application document is drafted. On the candidate's request the agent searches the web for the employer on kununu, Glassdoor and Indeed, matches the employer carefully and says when it is unsure, reports per platform the overall rating, number of reviews, recommendation rate, date of the latest review where visible and recurring critical themes, or no data, gives the profile links for the candidate to open himself, and classifies the result as *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*. The candidate decides: go, no go, or raise it in the interview (P1). The result is recorded with the application, outside the repository.

The daily run does no employer check. No platform page is fetched automatically, and no scraping service is used.

This supersedes ADR-0014.

## Alternatives considered

- **Litmus test in coarse qualification (ADR-0014)** — not permitted by the platforms' terms.
- **Third-party scraping services** — breach the terms by proxy.
- **Link only** — leaves all work to the candidate; the agent's search adds figures and themes at little cost.

## Consequences

The check costs a few searches per application and no running cost. Coverage is good for international vendors and weak for small German employers; *unknown* is a frequent result and is itself information for the interview. #17 is refined into a story for the skill step. ADR-0014's employer entity in the data model is not needed.
