# Glossary

Domain terms used consistently in code, documentation, issues and the user interface. The German column shows the term used in the candidate's sheets, where it differs.

When a new term is introduced, add it here in the same pull request.

## People and inputs

| Term | German | Definition |
| --- | --- | --- |
| **Candidate** | Bewerber | The person searching for a job and the only decision-maker in the system. |
| **Posting** | Stellenanzeige | A job advertisement, identified by its canonical URL or the employer's job ID. |
| **Pipeline** | Pipeline | The candidate's curated list of postings currently under consideration. |
| **Posting inventory** | Stellenbestand | The raw, deduplicated collection of all postings found, before assessment. |
| **Source** | Quelle | A place postings come from: portal, e-mail alert, employer career page, ATS board. |
| **Source connector** | — | A code module that retrieves postings from one type of source deterministically. |
| **Source register** | Quellenregister | The candidate-managed list of sources with type, address or query, interval and status. |
| **Source status** | Quellenstatus | Per source: last attempt, last complete success, number of postings and errors. |
| **Review queue** | Prüfqueue | Postings that passed coarse qualification and are waiting for fine qualification. |
| **Coarse qualification** | Grobqualifizierung | Automatic filter for postings that are fundamentally out of question; starts with candidate-maintained keyword rules (ADR-0013). |
| **Employer litmus test** | Kununu-Lackmustest | Part of coarse qualification: a check of the employer's public review figures, once per employer, resulting in *unremarkable*, *critical voices present*, *predominantly critical* or *unknown* (ADR-0014). |
| **Employer profile** | Unternehmensprofil | Per-employer research for fine qualification: employee reviews, financial performance, product strategy, culture and values, each with its source. |
| **Fine qualification** | Feinqualifizierung | Review of pre-qualified postings with the candidate, in dialogue, leading to the decision whether to apply. |

## Working conditions

Conditions are described on two sides: what a posting offers, and what the candidate needs or prefers. Each condition from a posting is either *stated*, *inferred with reason* or *unknown*; unknown conditions stay open and reduce coverage, they never count as a mismatch.

| Term | German | Definition |
| --- | --- | --- |
| **Working conditions** | Rahmenbedingungen | The conditions under which a job is performed. Extracted from the posting; distinct from requirements, which describe what is expected of the candidate. |
| **Work model** | Arbeitsmodell | On-site, hybrid or remote, including the actual distribution of office presence and its flexibility. |
| **Workload** | Arbeitsumfang | Contracted working time as a percentage of full time (FTE), e.g. 80 % or 100 %. |
| **Compensation (FTE)** | Vergütung FTE | Total annual gross compensation normalised to 100 % workload, used for comparison. |
| **Actual compensation** | Tatsächliche Vergütung | Total annual gross compensation at the actual workload. Fixed salary, variable pay, benefits and equity are recorded separately. |
| **Location** | Standort | Place of work; for on-site and hybrid models, assessed by door-to-door commute time. |
| **Travel requirements** | Pflichtreisen | Mandatory travel (customers, onboarding, headquarters, offsites), with frequency, duration and destination. |
| **Contract type** | Vertragsart | Permanent or fixed-term, direct employment or contractor arrangement. |

## Candidate frame

| Term | German | Definition |
| --- | --- | --- |
| **Frame** | Rahmen | The candidate's needs and preferences regarding working conditions and work environment (e.g. culture, hierarchy, agility). Part of the matching profile. |
| **Limit (must-have)** | Grenze | A frame condition that must be met, e.g. no mandatory intercontinental travel. Violating a documented limit is a red flag. |
| **Preference (nice-to-have)** | Präferenz | A frame condition that is desired but negotiable, e.g. 80 % workload or a bike leasing benefit. Affects the score or ranking, never excludes. |
| **Target picture** | Zielbild | The approved result of CV analysis and exploratory dialogue: role hypotheses, limits and preferences. Basis for coarse qualification rules. |

## Experience

| Term | German | Definition |
| --- | --- | --- |
| **Experience inventory** | Bewerbungsfundus | The candidate's structured, verified collection of career facts. Source of truth for all matching (ADR-0003). |
| **Career station** | Station | A position or engagement in the candidate's history, with context and outcome. |
| **Experience entry** | Erfahrung | A single, selectable building block of a career station: contribution, result, metric, verification status and limitations. |
| **Verification status** | Prüfstand | How an entry is substantiated, e.g. *documented in reference*, *confirmed by candidate*. |

## Assessment

| Term | German | Definition |
| --- | --- | --- |
| **Requirement** | Anforderung | A single expectation extracted from a posting (experience, skill, responsibility, condition). |
| **Evidence** | Beleg | An experience entry that substantiates a requirement. |
| **Gap** | Lücke | A requirement without sufficient evidence. |
| **Requirement mapping** | — | The result of matching each requirement to evidence or a gap. Shared core of assessment and document creation. |
| **Assessment** | Bewertung | The evaluation of a posting: requirement mapping, criterion scores, score, coverage, red flags and reasoning. |
| **Criterion** | Kriterium | A weighted dimension of the assessment, e.g. task fit, work model, governance, compensation, interest. |
| **Score** | Passung | The weighted result across all criteria that could be evaluated. |
| **Coverage** | Abdeckung | The share of criterion weight that could be evaluated; unknown criteria reduce coverage, not the score. |
| **Red flag** | Red Flag | A documented condition that overrides the score. |
| **Building block selection** | — | The experience entries per career station proposed as most relevant for a posting. |

## Learning and control

| Term | German | Definition |
| --- | --- | --- |
| **Feedback** | Feedback | The candidate's rating of a suggestion: *fits* or *does not fit*, with an optional reason. |
| **Rule** | Regel | An approved instruction that influences assessment. Either a *hard exclusion* or a *soft weighting*. In coarse qualification, a rule is marked *must-have* (filters only on a clear violation) or *nice-to-have* (never filters; marks and ranks). |
| **Hard exclusion** | Ausschluss | A rule that removes matching postings from suggestions. Used sparingly (P9). |
| **Soft weighting** | Gewichtung | A rule that raises or lowers the score without excluding. |
| **Rule proposal** | Regelvorschlag | A rule derived from feedback by the agent; takes effect only after approval (ADR-0008). |
| **Outlier** | Ausreißer | A deliberately labelled suggestion outside the current rules, used to detect over-filtering. |
| **Drop warning** | Frühwarnung | A notification when the number of suggestions drops significantly. |

## Profile (post-MVP)

| Term | German | Definition |
| --- | --- | --- |
| **Matching profile** | Matchingprofil | Combination of origin, frame and aspiration used to generate role hypotheses and filter postings. In the assessment core increment, only the frame is used, taken from the existing sheet. |
| **Origin** | Herkunft | AI analysis of the candidate's history and possible career trajectories. |
| **Aspiration** | Wunsch | The candidate's own description of their dream job. |
| **Role hypothesis** | Rollenhypothese | A role considered promising, derived from origin and aspiration; measured by the results it produces. |

## Operation

| Term | German | Definition |
| --- | --- | --- |
| **Run** | Lauf | One execution of the system, scheduled or manual. |
| **Sheet contract** | — | The documented tabs, columns and owners of the Klarflux sheet ([sheet-contract.md](sheet-contract.md)). |
| **Finding** | Fund | A posting as found in one source on one day, before deduplication against known postings. |
| **Alert buffer** | Alert-Puffer | Folder in the candidate's Google Drive into which the export script copies new alert messages; files are deleted after three days (ADR-0017). |
| **Storage interface** | — | The only way code reads and writes stored records; keeps Google Sheets replaceable (P6). |
| **Run log** | Laufprotokoll | The record of a run in the candidate's sheet: input, results, rules applied, errors, cost. |
| **Change log** | Änderungsprotokoll | The record of every write to the experience inventory. |
| **Budget cap** | Budgetdeckel | The maximum AI spend per month; the system stops and notifies when reached. |
| **Synthetic test candidate** | Synthetischer Testkandidat | The fictional candidate whose sources, rules and postings are the only data used in tests and examples ([synthetic-candidate.md](synthetic-candidate.md), ADR-0011). |
| **Evaluation set** | Evaluierungsset | Synthetic postings with expected results, used to verify assessment quality after prompt changes. |

## Delivery

| Term | Definition |
| --- | --- |
| **Constraint** | Whatever currently stands most in the way of productive use; drives prioritisation (D1). Used only in this delivery sense — the candidate's needs are *limits* and *preferences*. |
| **Enabler** | Structural work without direct user benefit, made explicit in the backlog (D2). |
