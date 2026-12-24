# Glossary

- **Purpose:** Reference for the domain terms used in code, docs and the sheets.
- **Status:** Current
- **Date:** 2026-12-17 (last change)

Domain terms used consistently in code, documentation, issues and the user interface. The German column shows the term used in the candidate's sheets, where it differs.

When a new term is introduced, add it here in the same pull request.

## People and inputs

| Term | German | Definition |
| --- | --- | --- |
| **Candidate** | Bewerber | The person searching for a job and the only decision-maker in the system. |
| **Owner** | Owner | The person who steers development of the repository: sets goal and frame per issue, decides product questions, approves ADRs and accepts results; does not review code (spike 0010). The same person as the candidate, in a different role. |
| **Posting** | Stellenanzeige | A job advertisement as published by the employer, identified by its origin's job ID or URL. Holds what the posting says, not what the candidate thinks of it (ADR-0018, ADR-0019). |
| **Listing** | Listing | A posting with only source, posting key, title, employer, location, link and dates, as job alerts deliver it. Enough for coarse qualification. |
| **Complete posting** | Vollständige Stellenanzeige | A posting whose information groups needed for assessment are filled, or marked as *not stated* after they were looked for; completed from the posting text, the employer's website, an answer from the employer or the candidate. Required for fine qualification and applications. |
| **Information group** | Informationsgruppe | A group of posting content answering one kind of question: role, requirements, working conditions, work environment, employer. Every value records its source and date. |
| **Pipeline** | Pipeline | The candidate's curated list of postings currently under consideration. |
| **Posting inventory** | Stellenbestand | The raw, deduplicated collection of all postings found, before assessment. |
| **Source** | Quelle | A place postings come from, in one of three roles: aggregator, origin or candidate (ADR-0019). |
| **Aggregator** | Aggregator | A source that distributes postings of many employers, such as a job portal or its e-mail alerts. Delivers findings, not postings. |
| **Job board** | Stellenbörse eines Bewerbersystems | The public list of all open postings of one employer, published by its applicant tracking system (such as Ashby) through an API meant for programs; a source of type `ats_board` (#7). |
| **Origin** | Ursprung | Where an employer publishes its own postings: its career page or the public job board of its applicant tracking system. The authoritative version of a posting. |
| **Origin not found** | Ursprung nicht gefunden | State of a finding whose origin could not be found unambiguously; kept with its link and a note that it can be completed in the chat or by hand. |
| **Source connector** | — | A code module that retrieves postings from one type of source deterministically. |
| **Source register** | Quellenregister | The candidate-managed list of sources with type, address or query, interval and status. |
| **Source status** | Quellenstatus | Per active source, rewritten in every run: new postings in this run, days with postings in the last seven days, last posting found, last attempt, last success, error type, and the warnings *failed* or *silent* (#9). |
| **Silent source** | Stille Quelle | A source that delivered postings on at least three of the last seven days and nothing new in the current run, today or yesterday (#9). |
| **Review queue** | Prüfqueue | Postings that passed coarse qualification and are waiting for fine qualification. |
| **Coarse qualification** | Grobqualifizierung | Automatic filter for postings that are fundamentally out of question; hard exclusions by keyword rules and role fit against the role profile (ADR-0013, ADR-0020). |
| **Employer check** | Arbeitgebercheck | Once per employer while reviewing the shortlist: the employer's public review figures from a web search, classified as *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*; information for the candidate's decision, never a filter (ADR-0028). Replaces the employer litmus test of ADR-0014. |
| **Employer check log** | Arbeitgebercheck-Protokoll | Google Doc in the candidate's Klarflux folder with one employer check per employer; reused for 90 days; read and written only by Claude in the chat (ADR-0028). |
| **Employer** | Arbeitgeber | The organisation that publishes a posting; holds its origin and employer profile. Either discovered through findings or watched. |
| **Watched employer** | Beobachteter Arbeitgeber | An employer the candidate added, or approved after a proposal; its origin is read daily as a source. |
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
| **Work environment** | Arbeitsumfeld | Company culture, leadership style, hierarchy and way of working (e.g. agility). An information group of its own, next to working conditions. |

## Candidate frame

| Term | German | Definition |
| --- | --- | --- |
| **Frame** | Rahmen | The candidate's needs and preferences regarding working conditions and work environment (e.g. culture, hierarchy, agility). Part of the matching profile. |
| **Limit (must-have)** | Grenze | A frame condition that must be met, e.g. no mandatory intercontinental travel. Violating a documented limit is a red flag. |
| **Preference (nice-to-have)** | Präferenz | A frame condition that is desired but negotiable, e.g. 80 % workload or a bike leasing benefit. Affects the score or ranking, never excludes. |
| **Target picture** | Zielbild | The approved result of CV analysis and exploratory dialogue: drivers, role profile, role hypotheses, limits and preferences. Basis for coarse qualification (ADR-0020). |
| **Drivers** | Antriebe | What moves the candidate: purpose, enjoyment, effectiveness (where and under which conditions the candidate was self-effective) and development. Elicited in the career interview; a hypothesis under test (ADR-0020). |
| **Career interview** | Karriere-Interview | The dialogue in which Claude and the candidate elicit the drivers, starting from the experience inventory. |
| **Role profile** | Rollenprofil | Plain-words description of which roles fit and why, derived from the drivers; example roles illustrate it. |
| **Abilities section** | Können | Part of the profile document, derived from the experience inventory and approved by the candidate: what the candidate can do, is building up and lacks. Role fit uses it to judge whether the candidate can do a role (ADR-0033). |
| **Role fit** | Rollenpassung | Coarse qualification by a small AI model: *fits*, *does not fit* or *unsure* against the role profile and the abilities section, with a reason; only *does not fit* filters. Uses the posting text where a source provides it, otherwise the title (#105); a posting without text is never *fits* (ADR-0033). |
| **Drive time** | Fahrzeit | Time by car from the home place to a workplace, looked up once per place and stored in the tab `drive_times`; the `presence` no-go can set a limit for it (#276, ADR-0034). |
| **No-go** | No-Go | A requirement or condition the candidate rules out, approved in the tab `no_gos`: one of ten types such as travel, presence, language or salary (ADR-0032). |
| **Must-have check** | Muss-Abgleich | Stage of coarse qualification between keyword rules and role fit: a small model extracts the facts a posting states, code compares them with the no-gos and gives *conflict* with a reason, *unclear* or *clear*; a conflict leaves the posting out of the shortlist since 2026-12-09, after validation against past verdicts (ADR-0032, #212, #257). |
| **Growth area** | Lernfeld | A learnable technology, platform or domain a posting asks for; recorded by the must-have check and never a conflict (ADR-0032). |
| **Decision** | Entscheidung | What the candidate decided to do next with a kept posting: *apply*, *apply with question*, *read first* or *ask first*; part of the verdict (#128). |
| **Application event** | Bewerbungsereignis | What happened with a posting after the candidate's apply decision: *question sent*, *answer received*, *applied*, *interview*, *offer*, *rejected* or *withdrawn*, with date and optional note; reported in the chat, taken over from the verdict inbox, stored append-only (ADR-0030, #108). |
| **Application status** | Bewerbungsstatus | The latest application event of a posting. *Applied*, *interview*, *offer*, *rejected* and *withdrawn* take the posting and its copies off the shortlist; *question sent* and *answer received* keep it, ranked last (#108). |
| **Copy** | Kopie | Another stored posting of the same job: same link, or same employer and normalised title. A dismissal or a closing application status applies to every copy; open copies appear once on the shortlist, under the copy with the candidate's latest status or verdict, else the one with full text (#249, #108, #182). |
| **Role level** | Rollenpassung (Stufe) | The candidate's own rating of a posting to apply to: *very good*, *good* or *ok*; set on the card, used to rank (#128). |
| **Work model assessment** | Einschätzung des Arbeitsmodells | A separate model call judging only the work model of a posting to apply to against the role profile: *very good*, *good*, *ok* or *unknown* (#128). |
| **Role name** | Rollenname | A name for a role type, e.g. *Solutions Engineer*. The candidate confirms which names he knows (approved or rejected); at an apply decision, a model call matches the posting to a known name or proposes a new one, compared by core task, not by wording (#143, H12). |
| **Alert** | Jobbenachrichtigung | A saved search that sends postings by e-mail, such as a LinkedIn job alert; known by its own ID from the job links of its messages (#195). |
| **Alert finding** | Alert-Fund | That one alert delivered one posting, recorded once per posting and alert (#195). |
| **Alert lookup** | Alert-Abgleich | The search for an alert posting on its employer's public job board, to give it a posting text; recorded once per posting with its result (#216, H15). |
| **Alert suggestion** | Alert-Vorschlag | An approved role name at one location, as criteria for a job alert the candidate creates himself (#143). |
| **Shortlist** | Bewerbungs-Backlog | The open postings, strictly ranked — postings to apply to first, by role level and work model; then the others by role fit, the candidate's verdict and recency — rewritten in every run; a proposal, the decision stays with the candidate (#123). Postings with a closing application status are not on it (#108); kept postings are listed in *in progress* instead (#280). |
| **In progress** | In Arbeit | The tab of open postings the candidate kept, with decision and application status, in the order of the shortlist; rewritten in every run (#280). |
| **Posting text** | Anzeigentext | The description of a posting as published by the employer, read at classification time for role fit; never stored or logged (#105). |
| **New for you** | Neu für dich | Mark for a role type the role profile does not mention but that plausibly fits the drivers; such postings pass. |
| **Verdict** | Urteil | The candidate's decision on a posting, *keep* or *dismiss*, optionally with a reason; given in the chat, the latest one counts. A dismissal applies to every copy of the posting: same link, or same employer and normalised title (#249). Measures role fit (H1, H5). |
| **Source inbox** | Quellen-Eingang | Google Doc in the candidate's Klarflux folder into which Claude appends sources the candidate approved in the chat, one per line; each run takes new sources over into the source register. |
| **Career sitemap** | Karriere-Sitemap | Sitemap of an employer's career site listing every open posting; a source type whose postings Klarflux fetches from the employer's own pages (ADR-0023). |
| **Path pattern** | Adressmuster | Glob on the page path of a career sitemap source, such as `/jobs/*`, that selects the postings among the sitemap's entries (#113). |
| **Early selection** | Frühe Auswahl | Dropping irrelevant postings as early as a source allows, before their pages are fetched, by query parameters or by exclusion rules applied to the address; dropped postings are counted, not stored (ADR-0024). |
| **Verdict inbox** | Urteilseingang | Google Doc in the candidate's Klarflux folder into which Claude appends verdicts and application events from the chat, one per line; each run takes new verdicts over and lists lines it could not take over, with the reason, in the tab `verdict_rejects` (#249). |

## Experience

| Term | German | Definition |
| --- | --- | --- |
| **Experience inventory** | Bewerbungsfundus | The candidate's structured, verified collection of career facts. Source of truth for all matching (ADR-0003). |
| **Career station** | Station | A position or engagement in the candidate's history, with context and outcome. |
| **Experience entry** | Erfahrung | A single, selectable building block of a career station: contribution, result, metric, verification status and limitations. |
| **Verification status** | Prüfstand | How an entry is substantiated, e.g. *documented in reference*, *confirmed by candidate*. |
| **Application skill** | Bewerbungs-Skill | The agent skill that drafts cover letter and CV for one posting in a dialogue with the candidate, from the experience inventory (ADR-0025, #135). Its session acts as coordinator for a writer agent and a recruiter agent (ADR-0031, #208). |
| **Briefing** | Briefing | Everything the writer agent needs for one application, gathered by the coordinator: posting, core requirements, mapping, inventory entries with limits, form questions, settled open points, tone references. Stored in the application folder, never in the repository. |
| **Core requirements** | Kernanforderungen | The three or four things a role really needs, named by the coordinator from the posting and confirmed by the candidate before drafting; the writer must cover each and the recruiter checks each (ADR-0031). |
| **Writer agent** | Schreib-Agent | Subagent with a fresh context that drafts cover letter, CV and form answers from the briefing alone and returns plain text with claims and inventory IDs (ADR-0031). |
| **Recruiter review** | Recruiter-Prüfung | Review of the drafts by a subagent that has not seen the drafting, before the candidate sees them: verdict, coverage of the core requirements, findings for the writer or questions for the candidate (ADR-0031). |
| **Core scene** | Kernszene | Three to five sentences from the candidate about one concrete moment that fits the role. Optional since ADR-0031: the writer may use it as evidence; it no longer frames the letter. |
| **Must-have coverage** | Abdeckung der Muss-Anforderungen | Every must-have of the posting appears in the CV in the posting's terms and is backed by inventory evidence; checked on the text extracted from the CV PDF (#139). |
| **Run record** | Laufprotokoll | The record the application skill stores in the application folder: inputs, inventory IDs used, checklist result, proposed new facts. |

## Assessment

| Term | German | Definition |
| --- | --- | --- |
| **Requirement** | Anforderung | A single expectation extracted from a posting (experience, skill, responsibility, condition). |
| **Evidence** | Beleg | An experience entry that substantiates a requirement. |
| **Gap** | Lücke | A requirement without sufficient evidence. |
| **Assessment** | Bewertung | The evaluation of a posting, consisting of job fit and requirement mapping, each tied to the state of posting and candidate data it is based on (ADR-0018). |
| **Job fit** | Stellenpassung | *Does the job fit me?* A complete posting checked against the target picture: limits and preferences met, violated or unknown, criterion scores, score, coverage, red flags and reasoning. Decides whether to apply. |
| **Requirement mapping** | Anforderungsabgleich | *Do I fit the job?* The result of matching each requirement to evidence or a gap, with reasoning on which gaps are acceptable. Basis for the application documents. |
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
| **Learning** | Lernsatz | An explicit, readable insight proposed by the AI from feedback and application outcomes, e.g. an acceptable gap, a red flag or an equivalence between requirement and experience. Takes effect only after approval; never learned implicitly (ADR-0018). |
| **Outlier** | Ausreißer | A deliberately labelled suggestion outside the current rules, used to detect over-filtering. |
| **Drop warning** | Frühwarnung | A notification when the number of suggestions drops significantly. |

## Profile (post-MVP)

| Term | German | Definition |
| --- | --- | --- |
| **Matching profile** | Matchingprofil | Combination of background, frame and aspiration used to generate role hypotheses and filter postings. In the assessment core increment, only the frame is used, taken from the existing sheet. |
| **Background** | Herkunft | AI analysis of the candidate's history and possible career trajectories. |
| **Aspiration** | Wunsch | The candidate's own description of their dream job. |
| **Role hypothesis** | Rollenhypothese | A role considered promising, derived from background and aspiration; measured by the results it produces. |

## Operation

| Term | German | Definition |
| --- | --- | --- |
| **Run** | Lauf | One execution of the system, scheduled or manual. |
| **Sheet contract** | — | The documented tabs, columns and owners of the Klarflux sheet ([sheet-contract.md](../architecture/sheet-contract.md)). |
| **Finding** | Fund | A pointer to a posting from one source on one day. Several findings can point to the same posting (ADR-0019). |
| **Alert buffer** | Alert-Puffer | Folder in the candidate's Google Drive into which the export script copies new alert messages; files are deleted after three days (ADR-0017). |
| **Storage interface** | — | The only way code reads and writes stored records; keeps Google Sheets replaceable (P6). |
| **Run log** | Laufprotokoll | The record of a run in the candidate's sheet: input, results, rules applied, errors, cost. |
| **Change log** | Änderungsprotokoll | The record of every write to the experience inventory. |
| **Budget cap** | Budgetdeckel | The maximum AI spend per month; the system stops and notifies when reached. |
| **Synthetic test candidate** | Synthetischer Testkandidat | The fictional candidate whose sources, rules and postings are the only data used in tests and examples ([synthetic-candidate.md](../development/synthetic-candidate.md), ADR-0011). |
| **Evaluation set** | Evaluierungsset | Synthetic postings with expected results, used to verify assessment quality after prompt changes. |
| **AI touchpoint** | KI-Berührungspunkt | A place where AI judges postings or drafts for the candidate, inside Klarflux or outside it, such as the search behind the LinkedIn alerts (ADR-0035). |
| **Field evaluation** | Feldevaluierung | The evaluation of every AI touchpoint against the candidate's verdicts on real postings, every 14 days; a signal for the owner, never a gate (ADR-0035). |
| **Recall probe** | Recall-Stichprobe | A search of fixed external places for open, fitting postings, checking for each whether Klarflux has it and, if not, why (ADR-0035). A session runs it with the skill `recall-probe`; the run assigns the cause in code (#285). |
| **Recall inbox** | Recall-Eingang | Google Doc in the candidate's Klarflux folder into which the recall probe appends one line per fitting posting found; each run takes new lines over into the tab `recall_probes` (#285). |
| **Recall place** | Recall-Ort | A job board page or fixed web search on the list the recall probe searches; the candidate approves the list and every change to it (tab `recall_places`, #285). |
| **Miss** | Fehlgänger | A fitting posting the recall probe found that Klarflux did not show, with its cause: sorted out by a stage, not delivered by an active source, or not collected at all (#285). |
| **Title triage** | Titelsichtung | The daily list of open postings without text that no deterministic rule sorted out (tab `title_triage`); the candidate reads each posting via its link and dismisses it, asks first or applies, before the review cards (#333). No AI judgement from the title alone has an effect (spec Finden, behaviour 7, #331). |
| **Shadow test on titles** | Stiller Test auf Titeln | The AI says for each posting of the title triage whether it would have hidden it (tab `title_shadow`); the answer has no effect and is only compared with the candidate's decision: kept postings *lost*, dismissals *saved* (#340). |
| **Sorted-out sample** | Stichprobe Aussortierte | Up to 20 rows of the tab `sorted_out` that each run marks for the current ISO week; a session checks them with the skill `check-sorted-out` to find postings sorted out wrongly (spec Finden, behaviour 9, #308). |
| **Champion, challenger** | Champion, Herausforderer | The current setup of a touchpoint and an alternative that runs next to it on the same input, measured against the same verdicts (ADR-0035). |

## Delivery

| Term | Definition |
| --- | --- |
| **Constraint** | Whatever currently stands most in the way of productive use; drives prioritisation (D1). Used only in this delivery sense — the candidate's needs are *limits* and *preferences*. |
| **Enabler** | Structural work without direct user benefit, made explicit in the backlog (D2). |
