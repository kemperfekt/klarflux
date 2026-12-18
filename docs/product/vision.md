# Vision

- **Purpose:** Problem, goals, scope and non-goals of Klarflux.
- **Status:** Current
- **Date:** 2026-12-11 (last change)

## Problem

A job search consists of three demanding activities:

1. **Finding** relevant openings across many sources (large portals, niche and regional portals, e-mail alerts, employer career pages).
2. **Assessing and applying:** matching each posting against one's own experience and producing tailored application documents.
3. **Preparing** for interviews and navigating the process.

Done manually, this is time-consuming, repetitive and frustrating. Done with general-purpose chat assistants, it becomes opaque: it is unclear which sources were actually searched, why a posting was rated the way it was, and the work is constrained by subscription usage limits.

## Vision statement

Klarflux helps candidates shape their career path: it combines their own aspirations with opportunities AI discovers from their history, so they find jobs that genuinely fit them — including jobs they would never have found on their own. Every step of analysis is transparent, and every decision remains theirs.

## Outcomes

The core outcome: **with the help of AI, the candidate finds their dream job.** This includes jobs that open up a new perspective on their career, beyond what they would have searched for themselves.

| When | Question | Purpose |
| --- | --- | --- |
| **During the search** | Is the job search less effortful than searching alone? | First success criterion; measured from the MVP onwards. |
| **New job found** | Did the candidate find a new job — and did it open a new path or continue an existing one? | Explicit success criterion; first feedback on new perspectives. |
| **After probation** | Has it turned out to be the dream job? | North star; long-term and influenced by much more than this system. |

## Workflow

Klarflux follows three stages. Each stage hands over fewer, better postings to the next.

| Stage | Who | What |
| --- | --- | --- |
| **1. Retrieval** | System, daily | Query all registered sources and capture new postings only. |
| **2. Coarse qualification** | System, automatic | Filter out postings that are fundamentally out of question: a few keyword rules for hard exclusions, and role fit judged by AI against a role profile derived from the candidate's drivers (ADR-0020). |
| **3. Fine qualification** | Candidate with the system, in dialogue | Review pre-qualified postings against the experience inventory and decide whether to apply. |

## Long-term scope

| Area | Description |
| --- | --- |
| **Profile** | Build a matching profile from three perspectives: *background* (AI analysis of career history and possible trajectories), *frame* (interview: qualitative and quantitative needs such as culture, commute, work model, workload, salary) and *aspiration* (the candidate's own description of their dream job). The frame consists of *limits*, which filter, and *preferences*, which weight; background and aspiration generate *role hypotheses*. |
| **Sources** | Derive a source portfolio per role hypothesis (major portals, guided e-mail alerts, niche/regional portals, individual employers, industries) and continuously test sources for the quality of their results. |
| **Assessment** | Analyse postings: extract requirements, map each to evidence from the experience inventory or mark it as a gap, and score the fit. |
| **Documents** | Select the most relevant experience building blocks per career station and draft CV and cover letter. The personal story of the cover letter comes from the candidate. |
| **Coaching** | Prepare the candidate for interviews and guide them through the process. |
| **Learning** | Turn candidate feedback into explicit, approved rules, and measure which sources and role hypotheses produce good results. |

## MVP

### Goal

The MVP covers **stage 1 (retrieval)** and a simple **stage 2 (coarse qualification)**. It proves that new postings from the managed sources are captured reliably, completely and transparently, and that a simple filter turns them into a manageable selection — so that nothing relevant is missed and the candidate is not flooded — at low and predictable cost.

Retrieval comes first because it is the current constraint (D1): prompt-based search in the predecessor solution covers only part of the sources, cannot reliably process only new postings, and breaks when sources are added (see ADR-0012).

### In scope

- **Source register:** the candidate manages sources in the sheet — add, pause, remove — with type, address or query, interval and status.
- **Source connectors** for the first source types: e-mail job alerts and public applicant tracking system (ATS) boards (e.g. Greenhouse, Ashby). The initial set is decided during story mapping.
- **Incremental collection:** postings are deduplicated by job ID or canonical URL; known, unchanged postings are never processed again.
- **Per-source status:** last attempt, last complete success, number of postings, errors. A failure is reported as a failure, never as "no results".
- **Coarse qualification:** a few keyword rules for hard exclusions, maintained in the sheet, and role fit against the role profile from the career interview, first in shadow mode (ADR-0020); since #123 a *does not fit* leaves a posting out of the shortlist, and since ADR-0033 role fit also judges ability. Filtered-out postings are never deleted; they remain in the posting inventory with the reason (e.g. *exclusion term: working student*). When in doubt, a posting passes (P9).
- **Employer check (while reviewing the shortlist):** once per employer, before the candidate decides to apply, the review skill searches the web for the employer's public review figures (kununu, Glassdoor, Indeed), reports rating, number of reviews, recommendation rate and critical themes with the profile links, and classifies the result as *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*. The result is kept per employer and reused; the candidate decides. No platform is queried automatically, because their terms prohibit it (ADR-0028, superseding ADR-0027 and ADR-0014).
- **Handover:** postings that pass coarse qualification are written to the review queue, where the existing process assesses them. *Since #123 the ranked shortlist is the working list instead: the candidate reviews it in the chat with the review skill and prepares applications with the application skill (ADR-0025, ADR-0028); the review queue is still written as a record of every handover.*
- **Run log and drop warning:** every run is documented in the sheet, including how many postings passed or were filtered out and by which rule; a source that suddenly delivers significantly fewer postings triggers a warning.
- **Interface:** Google Sheets.

### Non-goals for the MVP

- Fine qualification (planned for the existing solution and the review queue; it now starts from the shortlist in the chat, see *Next increment*).
- AI-based coarse qualification.
- Generating CV and cover letter drafts.
- Profile building through CV analysis and interview.
- Interview coaching.
- A custom user interface.
- Multi-user support or public availability.
- Circumventing logins, paywalls or access restrictions: sources such as LinkedIn or Indeed are covered via their e-mail alerts only.

### Success criteria

- Every registered source is either retrieved completely or reported as failing.
- No posting is processed twice.
- The review queue contains mostly plausible postings; spot checks of filtered-out postings reveal no relevant ones.
- A new source of a supported type can be added in the sheet without code changes.
- The candidate needs to search manually less often and trusts the coverage of the managed sources.
- Monthly cost stays within a budget set after a one-week test run.

## Next increment: fine qualification (assessment core)

Once retrieval and coarse qualification work, the constraint is expected to move to assessment throughput. The next increment then builds the **shared core** — posting analysis matched against the experience inventory — because both assessment and document creation rely on the same mapping: *requirement → evidence → gap*. Decisions already taken for it:

- **Analysis:** extract requirements and working conditions; map each requirement to evidence in the experience inventory or mark it as a gap; compute a weighted score with coverage.
- **Building block selection:** propose the most relevant experience entries per career station for the CV.
- **Gap handling:** ask the candidate about unmatched requirements; record the answer in the experience inventory with verification status, date and reference, and log the change.
- **Decision and feedback in one step:** the candidate decides (pursue, pause, discard, apply) with a short reason; the agent turns reasons into rule proposals; rules take effect only after approval.
- **Safeguards against over-filtering:** hard exclusions and soft weightings are separate; labelled outliers; drop warning when suggestions decline.
- **Employer profile:** created once per employer and reused: employee reviews, financial performance, product strategy, culture and values, each with its source. The employer's self-description is labelled as such and kept separate from independent reports; recurring patterns weigh more than individual reviews. The profile informs fine qualification and does not filter automatically. Review platforms are accessed only by permitted means.

Success of the assessment core is measured through **ongoing feedback on new suggestions**, not against historical decisions — a historical test set would only confirm what was already defined.
