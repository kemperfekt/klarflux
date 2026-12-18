# ADR-0030: Application status in the Klarflux sheet

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

The shortlist knows the candidate's decision (`apply`, `apply_with_question`, `read_first`, `ask_first`) but nothing that happens afterwards. Since 2026-12-02 the candidate has kept the status of each application in a separate private repository, one issue per posting with the status as a label, linked to Klarflux by hand. As a result, postings already applied to or asked about stay at the top of the shortlist (spike 0009, W1), and outcomes never reach Klarflux, so hypothesis H11 and the backlog items on time to apply (#157) and learning from verdicts (#178) lack data (W2). Questions to employers and their answers are recorded nowhere (W4, #131).

## Decision

- The application status of a posting lives in the Klarflux sheet, in a new append-only tab `application_events`: one row per event with `posting_key`, `given_on`, `status`, an optional `note` and, for an employer's answer, an optional `work_model` level.
- Status values: `question_sent`, `answer_received`, `applied`, `interview`, `offer`, `rejected`, `withdrawn`. The latest event per posting is its current status.
- Events reach the sheet like verdicts: after the candidate confirms, Claude appends one JSON line to the verdict inbox, and the next run validates it in code and takes it over. The application skill records `applied` after the candidate says an application was sent; the review skill records `question_sent`, `answer_received` and the outcomes.
- The shortlist shows the current status. Postings with the status `applied`, `interview`, `offer`, `rejected` or `withdrawn` leave the shortlist; postings with `question_sent` or `answer_received` stay, ranked after postings without status.
- A `work_model` given with `answer_received` takes precedence over the model's work model assessment for that posting (#131).
- The private application repository is no longer a source of status. The candidate may keep using it for notes; Klarflux does not read it.

## Alternatives considered

- **Status in the private repository, read by the daily run** — needs an additional token with access to a private repository, and a reliable link between issue and posting key; learning data would be split across two systems.
- **Status in both, mirrored by the skill** — two sources that can drift apart, for no gain the shortlist needs.
- **New decision values in the verdicts** — mixes the candidate's decision with what happened afterwards and loses the history of events.
- **A Google Doc log, like the employer check log (ADR-0028)** — not readable by code, so the shortlist and learning could not use it.

## Consequences

The shortlist only shows postings that still need a decision or an answer, and time from finding to applying (#157), outcomes per role level and work model (H11) and outcomes per source become countable. Status changes appear only after the next run, as verdicts do today (W5). The candidate records outcomes in the chat instead of as labels. Follow-up: one lifecycle story that merges #108, #131 and #157; the definitions of the decision values (W3) and the merged review skill follow in their own story. Sheet contract, glossary, ADR index, story map and CHANGELOG are updated with the implementation.
