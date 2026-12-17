# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Wildcard (spec *Finding postings*, behaviour 6; #308): role fit prompt version 7 takes a wildcard from the role profile, such as any role without a coding core at a company that builds AI products, judges such postings by it and marks them. The mark is stored in the new column `wildcard` of the tabs `role_fit` and `shortlist`, and the review labels the posting *Wildcard*. Abilities, the other exclusions of the role profile, the level rule and "no *fits* without text" still apply. Evaluation set: three wildcard cases; role fit agrees in at least 20 of 22 cases (10 runs).
- Level and forward deployed rules (spec *Finding postings*, behaviours 4 and 5; #308): a technical role with Senior, Sr., Lead, Staff or Principal in the title is left out of the shortlist and listed in the tab `sorted_out` with exclusion `level`. *Technical* means the title names an engineer, developer or architect (also Entwickler, Architekt), but not a sales, pre-sales or solutions engineer and not a solutions architect; non-technical senior roles are judged by role fit as before. A forward deployed role whose text has not been checked by the must-have check waits in `sorted_out` with exclusion `waiting_for_text` and returns once a text is checked. A *keep* verdict always wins. Run log columns `level_excluded` and `waiting_for_text`; the run summary shows every sorted-out count.
- Health check (spec *Finding postings*, behaviour 10; #308): after each run, steps with a health rule compare what they delivered with what the run's inputs make expectable. A step that delivered nothing it should have counts as error type `health-…`, so the run is `partial`; the run summary shows a row *Health check* and a notice with the expected figures, and the CI log an event `postings.health`. Rules: a scheduled run that found no posting (`health-nothing-found`), role fit that classified nothing although new postings passed the filters (`health-role-fit-nothing-classified`), a must-have check skipped in a scheduled run or with due postings left unchecked (`health-must-have-skipped`, `health-must-have-nothing-checked`), and an alert text lookup that sees no alert posting although today's alerts held some, or looked up none of its due postings (`health-alert-texts-sees-no-alert-postings`, `health-alert-texts-nothing-looked-up`); the last would have caught the silent failure fixed in #299 on its first day.
- Recall probe (#285, ADR-0035): a new skill `recall-probe` searches the approved places of the new tab `recall_places` every 14 days for fitting open postings and appends them to the recall inbox (secret `KLARFLUX_RECALL_INBOX_ID`). Each run takes new lines over into the new tab `recall_probes` and assigns each posting in code whether Klarflux showed it or why not: sorted out by title rule, role fit, must-have check or location, not delivered by an active source, or not collected. Measures per probe date go to the new tab `evaluations` in the long form of ADR-0035, with the signal `miss` on postings a stage sorted out. Run log columns `recall_lines_taken_over` and `recall_lines_invalid`.

### Changed

- Application skill (`draft-application`): before anything is drafted, the candidate confirms a form profile with every field, upload slot and link field and what goes into the form rather than the letter; every line of letter and CV passes a language check before it is shown; a requested change to a passage rewrites its whole paragraph and is checked again; the application bundle takes reference letters and certificates from a folder where they are already A4. New optional configuration key `standard_attachments_folder`.

### Fixed

- Alert posting texts (#216): the step `alert_texts` took its alert sources from the source register, where the LinkedIn and BA alert sources are not listed, so it never looked up a posting (`tried=0` since 2026-12-12) and alert postings stayed *unsure* without text. The step now takes the alert source IDs from the alert parsers in code.
- A run failed with Google Sheets error 429 (read quota per minute) once the recall inbox was configured: the recall step read twelve tabs even for an inbox without lines. It now reads no tab while the inbox holds no lines, reads the postings once, and every sheet read retries on 429 and server errors with exponential backoff (#285).
- Role names: the prompt lists each known role name with a code (`R1`, `R2`, …) and the model answers a match with the code, so a name with a qualifier, such as a slash or parentheses, can no longer be answered in a reworded form that counted as `role-names-invalid-answer` and turned the run `partial`. An answer with the exact listed name is still taken. Prompt version 3 (#291).

## [1.0.0-rc.2] - 2026-12-13

### Added

- The shortlist shows only postings without a verdict, the candidate's working list; kept postings move to the new tab `in_progress` with the same columns and order, each tab ranked from 1. Run log column `in_progress_entries`; the summary names both numbers (#280).

- Presence by drive time (#276, ADR-0034): the `presence` no-go gets an optional column `drive_minutes`, the longest drive time by car from the home place (the first place of `values`). A new run step looks up the places named by listings with the hosted openrouteservice API (secret `KLARFLUX_ORS_API_KEY`) and stores coordinates and drive time in the new tab `drive_times`, at most `KLARFLUX_DRIVE_TIME_MAX_LOOKUPS` (default 100) new places per run. Workplaces within the limit no longer need to be on the place list; places beyond it are sorted out, and places not known yet stay listed (P9). Without the key or the column, the place list applies as before.

- Posting texts for LinkedIn and BA alert postings (#216, H15): after role fit, alert postings that *fit* or are *unsure* are looked up once on the employer's public job board (Ashby, Greenhouse, Lever), with board names derived from the employer name and titles compared without gender markers; no model call. Results go to the new tab `alert_lookups` (`found`, `not_found`, `ambiguous`, `no_board`), at most `KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS` (default 50) per run, open postings first. A found text gives the posting one role fit recheck and a must-have check with the text, at most `KLARFLUX_ALERT_TEXTS_MAX_JUDGED` (default 5) per run to keep the AI cost at about 1.80 EUR per month at most. LinkedIn and BA pages are never read. Run log columns `alert_lookups_tried` and `alert_lookups_found`.

### Fixed

- Role fit no longer loses whole batches to answers cut off at the output limit: each batch leaves room for about 400 tokens per posting (was 200), and of an answer that is cut off anyway, the complete entries before the cut are kept; this applies to every model step. A posting without a valid role fit answer is judged once more by the next run, on the same day as well, instead of staying unsure for good; only a valid answer counts as the day's result. The run log shows `max_output_tokens` for role fit.

## [1.0.0-rc.1] - 2026-12-12

First release candidate: the MVP (retrieval and coarse qualification) runs daily, and the shortlist is reviewed and applications are drafted in the chat. This section lists all changes since the start of the project.

### Added

- The shortlist has a column `must_have` with the result of the latest must-have check; it is empty while a posting has no AI check yet, for example because the monthly AI budget was reached, so the review can flag such entries (#23).

- A monthly AI budget cap (`KLARFLUX_MONTHLY_BUDGET_EUR`, default 15 EUR). All AI steps of a run share what is left of the month's budget (calendar month, UTC) on top of their own caps. Once the cap is reached, runs still collect postings, take over verdicts and rewrite the shortlist, but make no model call; the run log row is `partial` with error type `budget-cap-reached`, and the summary names the amount and the cap. From 80 % of the cap on, the run summary shows the amount spent this month and the cap (#23, ADR-0007).

- Application status per posting (ADR-0030): the verdict inbox takes lines with `posting_key`, `given_on`, `status` and an optional `note`, and the run appends them to the new tab `application_events`. Postings with the status `applied`, `interview`, `offer`, `rejected` or `withdrawn` leave the shortlist, together with their copies; postings with `question_sent` or `answer_received` stay, show the status in the new shortlist column `status` and are ranked last. The skills `review-shortlist` and `draft-application` record these events after the candidate's confirmation. The run log and summary count `application_events_taken_over` and `postings_dealt_with` (#108).
- Copies of the same job are listed once on the shortlist: open postings with the same link, or the same employer and normalised title, become one entry. It is the copy with the candidate's latest application status or verdict, otherwise the copy from a source with the full posting text, otherwise the one found first; the new column `copies` shows how many further copies it stands for. The run log and summary count `copies_merged` (#182).

- Must-have check in shadow mode (ADR-0032, #212): a small model extracts the facts a posting states, code compares them with the candidate's active no-gos from the new tab `no_gos` and appends `conflict` with a reason, `unclear` or `clear`, with learnable requirements as a growth area, to the new tab `must_have_checks`. New postings since `KLARFLUX_MUST_HAVE_SINCE` are checked daily, then once every posting with a verdict; the run log and summary show the validation against past verdicts (kept postings with a conflict, dismissals taken over). No effect on role fit or the shortlist yet. Synthetic evaluation set and evaluation in the *Evaluate role fit* workflow.
- Alerts and alert findings (#195): every LinkedIn alert message names its alert in its job links; the run records each alert once in the new tab `alerts` (ID, source, search text and place as stated) and which alert delivered which posting in the new tab `alert_findings`, also for postings already known and for every message in the alert buffer, so alerts can be judged by their postings and their overlap. Run log column `alert_findings_recorded`; a message without alert ID counts as `alert-id-missing`.
- `SECURITY.md`: vulnerabilities are reported through GitHub's private vulnerability reporting (#36).
- Source status attributes failures to single sources: every retrieval path reports the sources it attempted and those that failed; `source_status` shows last attempt, last success and error type, warns `failed` instead of reporting zero results, and the run log and summary count failed sources (#9).
- Source status per source: every run rewrites the tab `source_status` with new postings, activity over the last seven days and the warning `silent` for a usually active source that delivers nothing; the run log and summary count silent sources (#9).
- MIT License (`LICENSE`), copyright holder "kemperfekt"; ADR-0029 records the public-readiness review of 2026-12-02 and supersedes ADR-0006; the README names the license (#189).
- Skill `review-shortlist`: goes through the shortlist one posting at a time with the employer check and records confirmed decisions in the verdict inbox (#181).
- Role fit reads the text of remote job board postings also in later runs, and rechecks "unsure" results of these postings once from the date in `KLARFLUX_ROLE_FIT_RECHECK_BEFORE` (#174).
- Early selection by location for job boards: postings located only outside Germany, the DACH region, Europe or EMEA are skipped before storing, and stored ones are not given to role fit (#172).
- Remote job board Himalayas as a `portal` source: searched once per approved role name for remote postings open to a country, with the posting's company as employer and a link back to the board (#169).
- Spike 0006: remote job boards with official feeds; Himalayas fits best, then Arbeitnow (#167).
- Job boards of Greenhouse and Lever as `ats_board` providers besides Ashby, through their official public APIs (#120).
- Alert e-mails of saved searches in the BA job search are read: title, employer, location and job detail link (#164). No BA page is fetched (spike 0005).
- Spike 0005: the BA job search offers no official API and its terms prohibit automated access; more postings come from alert e-mails of further boards and from official job board APIs of applicant tracking systems (#162).
- Role names (#143): the candidate confirms the role names he knows; at an apply decision a model call matches the posting to a known name or proposes a new one (H12); approved names and configured locations become alert suggestions; the shortlist shows the role name.
- Employer check in the application skill before documents are drafted: public review figures from a web search, classified, with profile links; the candidate decides (ADR-0027, supersedes ADR-0014, #17).
- Spike 0004: no employer review platform permits automated retrieval or offers a usable API; recommendation to check employers at the apply decision in the application skill (#16).
- CV coverage and machine readability (#139): the application checklist reads the CV PDF as a machine would, fails if the text is too short or the candidate's name is displaced, and fails if a must-have of the posting is not in the CV in the posting's terms or lacks inventory evidence; uncovered nice-to-haves are reported. New dependency: `pypdf`.
- Application skill (#135, ADR-0025): `.claude/skills/draft-application` drafts cover letter and CV for one posting in a dialogue with the candidate, from the experience inventory, sent applications and the candidate's core scene; `klarflux.application_check` checks page counts, structure (four to six body paragraphs), date, sender, claims traced to inventory IDs, numbers without a claim and stock phrases, and writes the run record; configuration in the git-ignored `application.local.toml`.
- ADR-0025: application documents are drafted by an agent skill in the repository, generic for any candidate, with logic as code and storage actions through the agent session.
- Spike #132 on creating application documents from the experience inventory (`docs/spikes/0003-application-documents.md`): procedure with the candidate's decision points and first findings; in progress.
- Ranking of postings to apply to (#128): a verdict can carry the candidate's decision (`apply`, `apply_with_question`, `read_first`, `ask_first`) and, for postings to apply to, a role level (`very_good`, `good`, `ok`). A separate step assesses the work model of postings to apply to against the role profile (`very_good`, `good`, `ok`, `unknown`), once per posting, within its own cost cap and without affecting role fit; tab `work_model`, run log column `work_models_assessed`, summary row and the `postings.work_model` event. The shortlist lists postings to apply to first, by role level, then work model, then recency. A synthetic evaluation set and a step in the *Evaluate role fit* workflow check the work model prompt. Hypothesis H11.
- Ranked application backlog (#123): role fit gives every posting a priority from 1 to 100 in the same model call, following fixed bands (the role decides the band, the work model moves the value within it); prompt version 3, with a ranked group in the evaluation set. A new tab `shortlist` is rewritten in every run with the open postings, strictly ranked by fit, priority and recency. Open postings classified before carry no priority and are classified again once. Role fit results are kept as history, at most one per posting and day. Run log column `shortlist_entries`, summary row and the `postings.shortlist` event. Hypothesis H10.
- Job boards of applicant tracking systems as a source (#7): a source of type `ats_board` with an address such as `ashby:example` is read in every run through Ashby's public job posting API, one request per board; unlisted postings are ignored, titles matching an active must-have exclusion rule are dropped before storing and counted; role fit reads the posting text from the board. Run log columns `board_postings` and `board_postings_skipped`, summary rows and the `postings.ats_boards` event. Job board and career sitemap sources need a `name`, used as employer.
- Role fit on the posting text (#105): postings from career sitemap sources are classified with the text of their page's `JobPosting` data, read at classification time, shortened to 4,000 characters, passed to the model only and neither stored nor logged; without a text, role fit uses title, employer and location as before. Prompt version 2; the evaluation set gains two postings whose text contradicts or clarifies the title. The run log gains the column `postings_with_text`, the summary and the `postings.role_fit` event show postings classified with text and from title only. Hypothesis H9 on the cost of full-text role fit.
- Career sitemaps for any employer (#113): a source may carry a `path_pattern` that selects the postings among a sitemap's entries; new entries whose address contains a keyword of an active must-have exclusion rule on the title are skipped before fetching and counted in the new run log column `pages_skipped`; title and location come from schema.org `JobPosting` data where a page carries it.
- Spike #111 on source coverage in breadth (`docs/spikes/0002-source-coverage.md`), ADR-0024 (sources added by type, AI discovery and alert extraction, early selection) and hypothesis H8: a few source types cover at least 80 % of relevant postings.
- Source register with career sitemaps (#104): Claude appends sources the candidate approved in the chat to the source inbox (secret `KLARFLUX_SOURCE_INBOX_ID`); each run takes new sources over, reads every active career sitemap, fetches new posting pages once within a cap per run while respecting robots.txt, and stores title, location and the source's name as employer; the posting text is not stored. Run log columns `sources_taken_over` and `pages_fetched`.
- Hypothesis H7: AI discovery finds fitting postings beyond the candidate's own search.
- Spike #101 on the first source with full posting text (`docs/spikes/0001-first-full-text-source.md`) and ADR-0023: employer career sitemaps as the first full-text source, as a generic source type.
- Verdicts from the chat (#94): Claude appends the candidate's verdicts (keep or dismiss, optionally with a reason) to the verdict inbox, a Google Doc read through the secret `KLARFLUX_VERDICT_INBOX_ID`; each run validates every line in code and appends new verdicts to the new tab `verdicts`, without duplicates. The run log and summary count verdicts taken over and invalid lines; a missing or unreadable inbox gives a notice and never fails the run.
- ADR-0022: role fit calls Claude Haiku through the Anthropic API with a key from the secret `KLARFLUX_ANTHROPIC_API_KEY`; the provider is configurable and Vertex AI remains available. The evaluation workflow no longer needs Google access.
- Failed model calls record their HTTP status in the run log, the run summary and the evaluation, for example `role-fit-model-error-403` (#82).
- Role fit in shadow mode (#82): each run classifies postings without role fit against the role profile as fits, does not fit or unsure, with a reason and a new-for-you mark, in the new tab `role_fit`; nothing is filtered. Provider-neutral AI interface with Claude Haiku on Vertex AI (EU), limits per run, cost estimate in the run log, notices in the run summary, and an evaluation workflow on synthetic data. The sheet contract allows appending columns to tabs with data.
- ADR-0021: provider-neutral AI interface; Claude Haiku on Vertex AI (EU) provisionally for role fit; the application-wide choice follows a blind comparison (H6).
- Onboarding guide (`docs/onboarding.md`): four steps in a fixed order and where everything lives.
- Career interview held (#81): drivers and role profile approved and stored in the candidate's private Drive folder.
- Plan aligned with ADR-0019, ADR-0020 and the hypothesis register: README, vision, glossary, sheet contract and story map describe role fit and hard exclusions; the story map states the order of the next increments.
- Hypothesis register (`docs/hypotheses.md`) with H1 to H5 (drivers, origin resolution, employer reviews, learnings, coarse qualification of listings), label `hypothesis`, and a working-agreement rule to mark unproven ideas.
- ADR-0020: coarse qualification judges role fit against a role profile derived from the candidate's drivers, elicited in a career interview; keyword rules remain for hard exclusions; shadow mode before filtering; framed as a hypothesis under test. Glossary: duplicate term *Origin* resolved by renaming the matching-profile part to *Background*.
- Coarse qualification: active keyword rules filter new postings on title and location; filtered postings stay in the sheet with rules and reason and are not handed over; the run log and summary count them (#13).
- ADR-0019: aggregators, origins and candidate as source roles; a posting is identified by its origin, findings point to it; employer as entity, discovered or watched; glossary updated.
- ADR-0018: domain model with posting (listing and complete posting), target picture, experience inventory, job fit, requirement mapping and application; glossary updated.
- Preparing the sheet deletes empty tabs outside the sheet contract, such as the default tab of a new sheet; tabs outside the contract with data are kept and counted in the log and run summary (#72).
- *Retrieve postings* runs every morning at 04:30 UTC, one run at a time, and writes a content-free summary with run ID, status and error type on its run page; the setup guide explains the schedule, how to pause it and how to troubleshoot each error type. Run log error types include the HTTP status, e.g. `httperror-404` (#20).
- Every retrieval run appends one row to the run log in the sheet, with technical figures only, also when it fails after it has started (#21).
- Each retrieval run hands over every passed posting that is not yet in the review queue, including postings left over from an interrupted run; the review queue gains the column `location` (#10).
- Retrieval stores only new postings in the Klarflux sheet: Sheets storage with contract headers, write protection with warnings, plain-text writes and validated reads; the workflow *Retrieve postings* replaces *Extract alerts* (#8).
- Security overview of the main threats and their mitigations (`docs/security.md`).
- Extraction of postings from LinkedIn job alerts in the alert buffer, merged by posting key, with a manually started *Extract alerts* workflow that logs counts only (#6).
- Klarflux logo mark (`docs/assets/klarflux-mark.svg`) in the Kemperfekt colours, shown in the README.
- README: how it works (architecture diagram), current state, privacy and safety by design, repository structure.
- Alert export script (Apps Script), Workload Identity Federation access check and Google setup guide (ADR-0017).
- ADR-0016: data protection assessment for personal use; no third-party contact data is stored.
- Synthetic test candidate with fixtures for sources, rules, findings and the expected posting inventory.
- Working agreement in CLAUDE.md describing how the owner and Claude collaborate.
- Workflow *Strip tool attribution* that removes attribution footers from issue, pull request and comment texts; README names the development tools once.
- Sheet contract for the Klarflux sheet (tabs, columns, owners), Pydantic data models for sources, rules, postings, review queue and run log, and a storage interface with an in-memory implementation.
- Guardrails: pre-commit hooks (ruff, gitleaks, personal data scan, commit hygiene), personal data denylist scan in CI, content-free logging helper with `print()` ban, pull request title check, Dependabot for Python dependencies and GitHub Actions.
- Project foundation: README, vision, principles, glossary, story map.
- Architecture Decision Records 0001–0011 and ADR template.
- Contribution guidelines with Definition of Ready and Definition of Done.
- `CLAUDE.md` with guidance for AI-assisted development.
- Issue templates (user story, enabler, bug) and pull request template.
- ADR-0012: MVP starts with retrieval; vision updated accordingly, assessment core moved to the next increment.
- ADR-0013: three-stage qualification (retrieval, coarse qualification, fine qualification); keyword-based coarse qualification added to the MVP.
- ADR-0014: employer litmus test (public kununu figures) in coarse qualification; employer profile planned for fine qualification.
- Commit hygiene: CI job and script that reject tool attribution and non-anonymous e-mail addresses in commits; Claude Code project settings with attribution disabled.
- Python project skeleton and CI baseline: ruff, mypy, pytest and gitleaks on every pull request; workflow keeping `uv.lock` up to date.
- ADR-0015: technology choice (Python 3.12, uv, ruff, mypy, pytest, Pydantic, Google API clients).

### Changed

- Role fit judges whether the candidate can do a role, not only whether the candidate wants it (ADR-0033, #215): the profile document gains an abilities section derived from the experience inventory, a posting whose text makes a lacking ability a central requirement is *does not fit*, and a posting without text is never *fits*, so its label shows how little is known. When the profile document changes, open postings are judged once more against it, so a new abilities section or role profile takes effect on the shortlist. Prompt version 6; the evaluation set gains an abilities section and four cases.

- The workflow *Evaluate role fit* is a gate whose result can be trusted: it runs each AI step several times (three by default), asks unanswered cases once more, counts missing answers apart from wrong ones, and judges the median agreement against the floor measured on `main` instead of a fixed 80 % from a single run. Every step runs, even when an earlier one fails, and the job summary shows one row per step with the unstable cases (#244).

- The shortlist leaves out postings with a no-go and lists them in the new tab `sorted_out` with the reason, unless the candidate's latest verdict is *keep*: postings whose must-have check found a conflict (the check leaves shadow mode, ADR-0032), and postings whose listing names on-site or hybrid work outside the home region of the `presence` no-go, such as `City (Vor Ort)`, also when there is no posting text. Locations without such a marker or with remote work stay listed (P9). The run log counts both (`must_have_excluded`, `location_excluded`) (#257).

- The must-have check works first on postings that can reach the shortlist: new postings that are not *does not fit*, then open postings found before `KLARFLUX_MUST_HAVE_SINCE`, once each; postings with a verdict follow for the validation. Before, the newest postings came first whatever their role fit, so almost half of each run went to postings that never reach the shortlist and older shortlist entries stayed without a check (#215).

- Role fit judges open postings once more before the new ones, within the limits per run: after a profile change and for the `KLARFLUX_ROLE_FIT_RECHECK_BEFORE` recheck. Before, they came after the new postings, so a day with many new postings used up the limit and shortlist entries kept a result from the old profile (#215).

- The shortlist also leaves out postings whose listing names a concrete place outside the home region of the `presence` no-go without any work model marker, such as `City, State, Country` or `City`: such a place counts as hybrid presence with unknown office days, because remote postings almost always name remote work in the listing. These postings appear in `sorted_out` with the reason "Workplace outside the home region; the listing names no remote work." Locations that name only a country, a German state, a supranational area or several places stay listed (P9), as do postings whose text the must-have check found clear (#264).

- The retrieval run is split into modules below 300 lines: the entry point `klarflux.retrieve`, retrieval, the run, the step list, the run log and the shared posting text reader. Every step of a run is one entry in the step list with its own report; a new step no longer changes the run or the run log. The must-have check is split the same way into extraction by the model, comparison with the no-gos, and the step with its validation. Behaviour is unchanged (#226, spike 0009 C4).

- All four model steps (role fit, work model, role names, must-have) use one shared model loop: batches, cost cap, error counts and the diagnosis of invalid answers by kind (`<step>-invalid-truncated`, `-no-list`, `-json`, `-partial`), now reported by every step. Defaults of environment numbers are defined in one module (#225).

- Work model and role names form smaller batches when postings carry long texts, as role fit does (at most 16,000 characters of text per batch); batching and answer parsing of all model steps live in one shared module (#223).
- ADR-0031: the application skill acts as coordinator; a writer agent drafts cover letter and CV from a briefing with three or four core requirements the candidate confirms, and a recruiter agent reviews the drafts and settles open points with the candidate before he sees them. The letter opens with the candidate's view of the role and leads with recent stations; the core scene becomes optional. After sending, the skill proposes learnings and records rework time for H14 (#208).
- ADR-0030: the application status of a posting lives in the Klarflux sheet as append-only events taken over from the verdict inbox; postings applied to leave the shortlist; replaces the refinement of #108 and merges #108, #131 and #157 into one lifecycle story (spike 0009, W1, W2, W4).
- Spike 0009: architecture, code, security and workflow review with findings and a recommended order; GitHub secret scanning, push protection, Dependabot security updates and private vulnerability reporting enabled (#198).
- Security docs, CLAUDE.md and CONTRIBUTING.md describe the public repository with the enforced ruleset *protect main* (#36).
- Spike 0008: options, effort and running cost of a hosted multi-user version; decision at the MVP review (#150).
- Spike 0007: CI is the binding control; the agent states the CI result before every merge; repository hooks do not run in the owner's cloud sessions (#185).
- The employer check runs once per employer while reviewing the shortlist, before the apply decision, and is reused from the employer check log for 90 days; the application skill reads it instead of checking again (ADR-0028, supersedes ADR-0027, #181).
- Secret scanning (gitleaks) runs in CI only; every session runs the local hooks once and reports the result; security docs describe only checks that actually run (post-mortem 0001, #183).
- MVP review: per-source status (#9) moved out of the MVP; spot checks and the candidate's judgement planned for 14 December; H1 confirmed.
- The daily run is started by the alert export between 07:00 and 08:00 German time instead of GitHub's schedule, which started runs late or not at all (ADR-0026, #152).
- Hypothesis review points are counted in use and checked by the application skill after every application that is sent; first signal for H1 recorded (#148).
- MVP review (#146): `docs/mvp-review.md` checks the MVP against its scope and success criteria; the employer litmus test, per-source status, spot checks and the budget cap remain open; README status and story map point to it.
- The source register is written by Klarflux from the source inbox; it gains the columns `name`, `origin` and `full_text`, appended so the tab migrates additively (#104).

- Story map: a first source with full posting text comes before origin resolution and further aggregators (ADR-0023).
- README status and story map: role fit in shadow mode (#82) is done; verdicts from chat (#94) come next.

### Fixed

- Counts and amounts, such as `cost_eur` in the run log, are written to the sheet as numbers instead of text, so the sheet can sum them. Klarflux reads numbers unformatted, so a decimal comma in the sheet's locale no longer matters. Rows written before stay text (#23).

- The must-have check no longer loses whole batches to cut-off answers: the answer limit grows with the batch (800 tokens per posting instead of 4,000 for ten postings), and a field with an invalid value, such as an unknown work mode, counts as not stated instead of dropping every fact of the posting. The CI log of the step shows the largest answer in tokens (`max_output_tokens`) (#212).

- A dismissed posting no longer returns to the shortlist as a copy: a posting without a verdict of its own is left out when a dismissed posting has the same link, or the same employer and normalised title (case, punctuation, gender markers and legal forms ignored). Lines of the verdict inbox that are not taken over are listed with line number and reason in the new tab `verdict_rejects`. The run log and summary count the copies left out by link and by employer and title, and the summary states whether the must-have check ran or why not (#249, part of #182).

- A run that fails in any step, not only in retrieval, leaves one run log row with status `failed`, the error type, and the counts and AI cost of the steps done before; then the workflow fails as before. Role fit, work model, role names and must-have keep the AI cost of model calls already made when writing their results fails; role fit then counts `role-fit-unwritable` and no longer fails the run, like the other model steps. Model errors name their step: `work-model-model-error-*`, `role-names-model-error-*` and `must-have-model-error-*`; role fit keeps `role-fit-model-error-*` (#200, spike 0009 C1, C2, C15).

- An invalid number in a repository variable, such as a cost cap, a posting limit, the page delay or the maximum pages, no longer stops a step: its default is used and the run summary names the variable once. A failing posting text read counts as "no text" for that posting only (#225).

- Work model and role names read the posting texts of remote job boards with the API key, as role fit does; before, they went without it and could fall back to the title. All steps of a run share one posting text reader, so each posting text is fetched at most once per run; failed reads are tried again by later steps (#219).
- Postings filtered by a keyword rule no longer appear on the shortlist, even with a role fit result, and are no longer sent to the role fit model (#213).
- The workflow *Strip tool attribution* runs on pull requests again: it uses the `pull_request` trigger, since GitHub blocks `pull_request_target` in public repositories by default (#36).
- Verdicts recorded with the posting's link instead of its key are taken over under the key when exactly one stored posting has that link; the skill `review-shortlist` names the column `posting_key` (#191).
- Role fit forms smaller batches when postings carry long texts (at most 16,000 characters of text per batch) and counts invalid answers by kind, without content (#176).
- The CV coverage check matches hyphenated terms that PDF text extraction splits, such as "low- code" (#141).
- The application checklist no longer treats digits inside words, such as in product names, as figures without a claim (#137).

- Role fit no longer asks for a priority (#125): with prompt version 3, two of five batches came back without a valid answer, while version 2 had run without one. Prompt version 4 restores the prompt of version 2, the one-time re-classification is removed, and an invalid answer never replaces a valid role fit result, so postings affected show their earlier classification again. The shortlist is ranked by role fit, the candidate's verdict and recency; hypothesis H10 is withdrawn.
- Posting keys keep query parameters other than tracking parameters, so postings that a career site identifies only by a parameter no longer collapse into one (#115).

### Security

- Fetches follow a redirect only to https on the same host (a leading `www.` does not count); other redirects are refused like a direct request, and the remote board API key is never sent to a redirect target. All fetches of a run share a total time limit of 15 minutes (`KLARFLUX_FETCH_MAX_MINUTES`): once it is reached, the remaining sources are skipped, the run summary shows a notice and the run ends normally. Every workflow job has `timeout-minutes`. An unhandled error reaches the public workflow log only as its error type and code location, without its message or traceback (#231, spike 0009 S4, S7, S8).
- Workflows install a fixed `uv` version; third-party actions stay pinned to commit SHAs, and a test checks both (#202).

- Posting texts are treated as untrusted data. Every model step (role fit, work model, role names, must-have) puts each posting into its own numbered block and tells the model that the content is third-party data, never instructions; delimiter tags inside postings are removed and each posting text is put on one line, so a posting cannot imitate another one. An answer for a posting number that appears twice is discarded and counted as `<step>-invalid-duplicate`; the posting is assessed again in the next run. The evaluation sets gain postings with injected instructions that must not change any verdict. The skills `review-shortlist` and `draft-application` treat posting texts, employer pages and web results as data and report instructions in them to the candidate (#201).

[Unreleased]: https://github.com/kemperfekt/klarflux/compare/v1.0.0-rc.2...HEAD
[1.0.0-rc.2]: https://github.com/kemperfekt/klarflux/compare/v1.0.0-rc.1...v1.0.0-rc.2
[1.0.0-rc.1]: https://github.com/kemperfekt/klarflux/releases/tag/v1.0.0-rc.1
