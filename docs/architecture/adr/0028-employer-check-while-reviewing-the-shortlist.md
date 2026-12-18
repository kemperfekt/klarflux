# ADR-0028: Employer check while reviewing the shortlist

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

ADR-0027 placed the employer check in the application skill, before documents are drafted. In use, the candidate decides whether to apply while going through the shortlist and records that decision as a verdict with the decision `apply` or `apply_with_question` (#128). The employer's reputation is part of that decision. At the documents it comes too late: the candidate has already decided, the work model and role name steps have already run, and a no-go reverses a decision.

The check is also described twice, in the repository skill `draft-application` (step 2) and in the candidate's own application skill outside the repository, with slightly different content. Several postings often share one employer, so checking per posting repeats the same searches. Spike 0004 still applies: no review platform may be queried automatically.

## Decision

- A new agent skill, `review-shortlist`, goes through the shortlist one posting at a time, in rank order, for postings without a decision. For each posting it shows the role, the role fit reason and the employer check. The candidate decides: `apply`, `apply_with_question`, `read_first`, `ask_first` or dismiss, with a reason. After the candidate confirms, Claude appends the verdict to the verdict inbox (#94).
- The employer check runs **once per employer**, the first time the employer comes up in the review. The method is that of ADR-0027: search results only, no platform page fetched, no scraping service; careful matching (legal name, location, division), saying so when unsure; per platform the overall rating, number of reviews, recommendation rate and date of the latest review where visible, or *no data*; profile links for the candidate to open himself. Added: the trend over the last twelve months and recurring warning signs (leadership, turnover, pressure or quotas, travel), both where visible. The classification stays: *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*.
- The result is recorded in the **employer check log**, a Google Doc in the candidate's Klarflux folder, one entry per employer: employer, matched entity, date, classification, figures per platform, themes, links and the candidate's note. It is reused for later postings of the same employer and repeated when older than 90 days or when the candidate asks. Only Claude reads and writes the log; the daily run does not read it, and no code is involved.
- The classification is information, not a filter (P1, P9); no posting is dismissed because of it.
- `draft-application` no longer checks the employer itself: step 2 reads the log, and if there is no entry or it is stale (for example, the apply decision was made outside the review), it runs the check as described in `review-shortlist` before drafting. The candidate's own application skill outside the repository is changed the same way, after his approval.
- This supersedes ADR-0027.

## Alternatives considered

- **Check at the apply decision (ADR-0027)** — comes after the decision and is described twice.
- **Check in the daily run** — not permitted by the platforms' terms (spike 0004).
- **Result in a sheet tab through an inbox** — needs a model, a contract and validation in code, with no benefit while only Claude reads the result; possible later if the shortlist should show the classification.
- **Check per posting without reuse** — repeats searches for the same employer.

## Consequences

A few searches per new employer during the review, no running cost. More employers are checked than before, including some whose postings are later dismissed; this is accepted because searches are cheap and reuse limits them. Coverage of small German employers stays weak; *unknown* stays frequent. Glossary (employer check, employer check log), ADR index, vision, story map, MVP review, hypothesis H3 and CHANGELOG are updated in the same pull request. The skill lives in the repository, like `draft-application`.
