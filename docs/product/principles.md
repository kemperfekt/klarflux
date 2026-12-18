# Principles

- **Purpose:** Principles every product, architecture and delivery decision is measured against.
- **Status:** Current
- **Date:** 2026-12-17 (last change)

These principles guide every product, architecture and delivery decision. A change that conflicts with a principle requires an ADR explaining why.

# Product and architecture principles

## P1 — Human decides, AI assists

AI works autonomously where it adds real value: analysis, assessment, suggestions. Every decision with steering or external effect requires explicit human approval — in particular new or changed rules, applications, contacting anyone, and exceeding the budget.

This is enforced technically, not only by instruction: the agent receives only the permissions it needs (least privilege). It cannot send e-mails and can write only to defined sheet tabs.

## P2 — Simple, secure, fast, verifiable

Prefer the simplest solution that works. One program, one scheduled job, no distributed system until there is a proven need. Every run must be verifiable by the candidate without reading code.

## P3 — Use existing components instead of building

Use available tools and services (e.g. Google Sheets, Google Forms, GitHub Actions) rather than building custom components that later need maintenance. Build only what differentiates the product.

## P4 — Deterministic where possible, AI where valuable

Tasks with a defined procedure (fetching, pagination, deduplication, storage) are implemented as code. AI is used for tasks that require judgement (interpreting requirements, mapping evidence, explaining fit). Procedures are never written as prose instructions for a model.

## P5 — Transparency by default

Every run produces a record of what was processed, which rules were applied, what was found, why something was rated or excluded, and what it cost. Failures and partial results are reported as such — never as "nothing found".

## P6 — Flexibility at the seams only

The architecture stays flexible at a few deliberate seams and is otherwise kept simple:

- **AI model and provider** are configuration, not code.
- **Sources** are pluggable modules.
- **Data models** (profile, posting, assessment, source, rule) are defined carefully, as everything else builds on them.
- **User interface** is replaceable.

Decisions are taken as late as responsible; interfaces are kept clean from the start.

## P7 — Pay per use, with a cap

AI usage is billed per API call, not through a fixed subscription. A budget cap is enforced both at the provider and within the system, which stops and notifies when the cap is reached. Expensive models are used only where cheaper ones are insufficient.

## P8 — Personal data stays out of the repository

Code and personal data are strictly separated. The repository contains code, documentation and an example profile only. Run logs in CI contain technical information only; content-related logs are written to the candidate's sheet.

## P9 — Learning without narrowing

The system improves through feedback, but must not filter itself into silence. A posting the system is sure does not fit, because it names a conflict with the search profile, the abilities or a no-go, is sorted out and not shown; it stays visible with its reason in the list of sorted-out postings. Borderline cases are shown. A weekly sample of sorted-out postings and the recall probe keep the search open; a wrongly sorted-out posting is traced to its cause.

# Delivery principles

These principles guide how the backlog is prioritised and how stories are cut.

## D1 — Focus on the constraint

Following the Theory of Constraints (Goldratt), we always ask: *What currently stands most in the way of productive use?* The story that relieves this constraint has priority. Everything else waits until the constraint has moved.

In practice:

- Prove the vision early with the simplest solution that works, then improve where real use shows the next constraint.
- Re-evaluate the constraint after each increment, based on actual use and feedback rather than on the original plan.
- Do not optimise parts of the system that are not the constraint.
- Count development cost as a possible constraint. Signals that it has become one: the same logic exists in a third place, a module grows beyond 300 lines, or one change has to touch more than two modules. When a signal appears, the enabler that removes it comes before the next story that touches the affected code.

## D2 — Deliberate enablers

AI-assisted development makes structural work cheap. Therefore we may implement work without immediate user benefit when it is architecturally sound — for example, a clean seam, a data model refinement or test infrastructure — under three conditions:

- It is an explicit **enabler story** in the backlog, not hidden inside a user story.
- It states which future constraint or principle it serves.
- It does not delay relieving the current constraint (D1), unless it relieves that constraint itself.

Significant enablers are recorded as an ADR.
