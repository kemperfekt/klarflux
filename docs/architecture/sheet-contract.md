# Sheet contract

- **Purpose:** Reference for the tabs, columns and writers of the Klarflux sheet; checked against the models by a test.
- **Status:** Current
- **Date:** 2026-12-17 (last change)

The Klarflux Google Sheet is the data store of the MVP (ADR-0002). This contract defines its tabs, their columns and who writes them. Code accesses the sheet only through the storage interface (`klarflux.storage.Storage`), so the sheet can later be replaced by a database or service (#45).

The columns of each tab correspond to the fields of a Pydantic model in `klarflux.models`, in the same order. A test checks that this document and the models agree.

## Tabs and owners

Every tab has exactly one writer.

| Tab | Content | Model | Written by | Read by |
| --- | --- | --- | --- | --- |
| `sources` | Source register, taken over from the source inbox (#104) | `Source` | System, from sources Claude appends to the source inbox after the candidate's approval | System, Candidate, Claude |
| `rules` | Keyword rules for hard exclusions (ADR-0020) | `Rule` | Claude in the chat, after the candidate's approval | System |
| `postings` | Posting inventory, with the result of coarse qualification | `Posting` | System | Candidate, Claude |
| `review_queue` | Record of every posting handed over to fine qualification; the shortlist is the working list (#123) | `ReviewItem` | System | Candidate, Claude |
| `runs` | Run log | `Run` | System | Candidate, Claude, system (monthly AI cost, #23) |
| `role_fit` | Role fit of postings against the role profile and its abilities section (ADR-0020, ADR-0033); *does not fit* leaves a posting out of the shortlist (#123) | `RoleFitResult` | System | Candidate, Claude |
| `verdicts` | The candidate's verdicts on postings, taken over from the verdict inbox (#94) | `PostingVerdict` | System | Candidate, Claude |
| `shortlist` | Open postings without a verdict, strictly ranked: the candidate's working list; rewritten in every run (#123, #280) | `ShortlistItem` | System | Candidate, Claude |
| `in_progress` | Open postings the candidate kept, same columns and order as `shortlist`; rewritten in every run (#280) | `ShortlistItem` | System | Candidate, Claude |
| `sorted_out` | Postings without a verdict left out of the shortlist because the system is sure they do not fit (role fit, no-go, level) or because they wait for their text, with the reason; rewritten in every run (#257, #308) | `SortedOutItem` | System | Candidate, Claude |
| `title_triage` | Open postings without text that no deterministic rule sorted out, for the candidate's title triage; rewritten in every run (#331) | `TriageItem` | System | Candidate, Claude |
| `title_shadow` | Shadow test: whether the AI would have hidden a posting of the title triage; without effect, compared with the candidate's later decision (#340) | `TitleShadow` | System | Claude |
| `work_model` | Work model of postings the candidate decided to apply to, against the role profile (#128) | `WorkModelAssessment` | System | Candidate, Claude |
| `role_names` | Role names the candidate knows or Klarflux discovered at an apply decision (#143) | `RoleName` | System, from entries Claude appends to the role name inbox after the candidate's approval, and from discovered names | Candidate, Claude |
| `role_name_matches` | The role name each posting the candidate decided to apply to was matched to (#143) | `RoleNameMatch` | System | Candidate, Claude |
| `alert_suggestions` | Job alert criteria from approved role names and locations; rewritten in every run (#143) | `AlertSuggestion` | System | Candidate |
| `source_status` | Per active source: new postings, activity over the last seven days, silent warning; rewritten in every run (#9) | `SourceActivity` | System | Candidate, Claude |
| `alerts` | Job alerts of e-mail alert sources, one row per alert, as named in their messages (#195) | `Alert` | System | Candidate, Claude |
| `alert_findings` | Which alert delivered which posting, one row per posting and alert (#195) | `AlertFinding` | System | Candidate, Claude |
| `no_gos` | The candidate's no-gos for the must-have check (ADR-0032) | `NoGo` | Candidate or Claude in the chat, after the candidate's approval | System |
| `must_have_checks` | Must-have check of postings against the active no-gos (ADR-0032, #212); a conflict leaves the posting out of the shortlist (#257) | `MustHaveCheck` | System | Candidate, Claude |
| `alert_lookups` | Search for LinkedIn and BA alert postings on the employer's public job board, one row per posting (#216, H15) | `AlertLookup` | System | Candidate, Claude |
| `drive_times` | Coordinates of workplaces and the drive time by car from the home place of the `presence` no-go (#276, ADR-0034) | `DriveTime` | System | Candidate, Claude |
| `verdict_rejects` | Lines of the verdict inbox that were not taken over, with the reason; rewritten whenever the inbox is read (#249) | `RejectedVerdictLine` | System | Candidate, Claude |
| `application_events` | What happened after the candidate's apply decision, taken over from the verdict inbox (ADR-0030, #108) | `ApplicationEvent` | System | Candidate, Claude |
| `recall_places` | The fixed places the recall probe searches (ADR-0035, #285) | `RecallPlace` | Candidate, after approving the list or a change to it | System, Claude |
| `recall_probes` | Fitting postings the recall probe found, with the result assigned in code, taken over from the recall inbox (#285) | `RecallProbe` | System | Candidate, Claude |
| `evaluations` | Field evaluation measures in long form, one row per measure (ADR-0035, section 6); written by the recall probe so far (#285) | `EvaluationRow` | System | Candidate, Claude, monitoring |

## Format rules

- Row 1 holds the column names exactly as listed below; one record per row from row 2.
- Dates are ISO 8601 (`2026-11-24`); timestamps include the UTC offset (`2026-11-24T06:00:00+00:00`).
- Fixed values (types, statuses) are written in lowercase as listed in the models, e.g. `must_have`.
- An empty cell means *unknown* or *not set*. Unknown information never filters a posting (P9).
- Counts and amounts (such as `cost_eur`) are written as numbers, so the sheet can sum them; all other values as text. Rows written before 2026-12-10 hold them as text.
- Lists are separated by `; `. The mapping `filtered_by_rule` is written as `rule-id=count; rule-id=count`.
- Identifiers (`source_id`, `rule_id`, `run_id`) use lowercase letters, digits and hyphens.
- `postings`, `review_queue`, `runs`, `role_fit` and `verdicts` are append-only. In `sources` and `rules`, rows are updated in place but never deleted; a removed source or retired rule keeps its row and history.
- The `runs` tab contains technical information only: counts, durations, status, error types (P8).

New columns are added by the story that needs them, together with the model change and an update of this document.

## Protection and validation

- **Structure:** Klarflux creates missing tabs and header rows. A header that differs from this contract is updated only while the tab holds no data, or when the contract only appends columns at the end, which existing rows read as empty; otherwise the run stops, because existing rows would be misread. Tabs outside this contract are deleted when they hold no data, such as the default tab of a new sheet; tabs outside the contract that hold data are never changed, only counted in the log and the run summary.
- **Write protection:** every tab Klarflux writes (all tabs except `rules`, `no_gos` and `recall_places`) is protected with a warning on manual edits. Nobody is locked out, but accidental edits are noticed.
- **No formulas:** values are written with `RAW` input, counts and amounts as numbers and everything else as plain text; Google Sheets never interprets them as formulas. This prevents formula injection through posting titles or employer names, which come from third parties.
- **Clean input:** control and invisible format characters are removed, whitespace is collapsed, and text fields are limited to 500 characters.
- **Validated reads:** every row read from the sheet is validated by its model. Invalid rows are counted and skipped, never used in part.
- **Recovery:** the sheet's version history restores earlier states; postings, review queue and run log are append-only.

## Columns

### `sources`

| Column | Required | Meaning |
| --- | --- | --- |
| `source_id` | yes | Stable identifier of the source |
| `type` | yes | `email_alert`, `ats_board`, `career_page`, `portal` or `career_sitemap` |
| `address` | yes | URL, search query or Gmail label, depending on the type; for `ats_board` the provider and board, such as `ashby:example` (#7), `greenhouse:example` or `lever:example` (#120); for `portal` the board and country, such as `himalayas:DE` (#169) |
| `interval_days` | yes | Query interval in days; default 1 |
| `status` | yes | `active`, `paused`, `removed` or `not_supported` |
| `status_reason` | no | Reason for the status; required for `not_supported` |
| `added_on` | yes | Date the source was added |
| `changed_on` | yes | Date of the last change |
| `name` | no | Name shown to the candidate; for `career_sitemap` and `ats_board` required and used as employer |
| `origin` | yes | `candidate` (named by the candidate) or `discovery` (proposed by an AI search and approved, H7) |
| `full_text` | yes | `True` if the source provides the posting text (ADR-0023) |
| `path_pattern` | no | For a career sitemap: glob on the page path, such as `/jobs/*`, that selects the postings among the sitemap's entries; empty means every entry (#113) |

The register is written by Klarflux from the source inbox (#104): the candidate approves a source in the chat, and Claude appends it to the source inbox, a Google Doc in the candidate's Klarflux folder, one source per line as JSON with the fields `source_id`, `type`, `address`, `name`, `origin`, `full_text`, `interval_days` (optional), `path_pattern` (optional) and `added_on`. Each run validates every line in code and appends sources whose identifier is not yet in the register, as `active`. Invalid lines are counted in the run log, never stored. Active `career_sitemap` sources are read in every run: for each posting not yet stored, the employer's page is fetched once, within a cap per run; only entries matching `path_pattern` count as postings, entries whose address contains a keyword of an active must-have exclusion rule on the title are skipped before fetching (#113); title and location come from schema.org `JobPosting` data on the page or else from its head, the posting text is not stored. Active `ats_board` sources are read in every run through the provider's official public job posting API, one request per board; supported providers: Ashby, Greenhouse and Lever (#120). Unlisted postings are ignored, new postings whose title contains a keyword of an active must-have exclusion rule on the title are dropped before storing and counted (#7); the posting text is not stored.

### `rules`

| Column | Required | Meaning |
| --- | --- | --- |
| `rule_id` | yes | Stable identifier of the rule |
| `strength` | yes | `must_have` filters on a clear violation; `nice_to_have` never filters, it marks and ranks |
| `target` | yes | Part of the posting the rule looks at: `title`, `text` or `location` |
| `match` | yes | `include` (should contain one of the keywords) or `exclude` (must not contain any) |
| `keywords` | yes | One or more keywords |
| `statement` | yes | The rule in plain words, as approved by the candidate |
| `status` | yes | `proposed`, `active` or `retired`; only `active` rules are applied |
| `origin` | yes | `taken_over` from the predecessor solution or added in the `chat` |
| `added_on` | yes | Date the rule was added |
| `changed_on` | yes | Date of the last change |

How rules are applied to each new posting (#13):

- A `must_have` rule with `exclude` filters when its target contains one of its keywords; with `include`, it filters when its target is known and contains none of them.
- Keywords match as whole words and regardless of case: `Lead` matches "Team Lead" but not "Leadership". A keyword of several words, such as `Head of`, matches with any spacing.
- Unknown information never filters: a posting without location passes location rules, and `text` rules do not apply to listings, which carry no posting text (ADR-0018).
- A filtered posting names every rule that filtered it, and its reason joins their statements. A `nice_to_have` rule that matches is recorded in `rule_ids` of a passed posting.
- Changes to rules apply to new postings from the next run on; postings already stored are not re-qualified.

### `postings`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Deduplication key: canonical URL or the employer's job ID |
| `source_id` | yes | Source the posting was first found in |
| `title` | yes | Job title |
| `employer` | yes | Employer name |
| `url` | yes | Link to the posting |
| `location` | no | Place of work as stated |
| `found_on` | yes | Date the posting was first found |
| `published_on` | no | Publication date, if stated |
| `outcome` | yes | `pending`, `passed` or `filtered` |
| `rule_ids` | no | Rules that matched; required for `filtered` |
| `reason` | no | Why the posting was filtered, in plain words; required for `filtered` |

### `review_queue`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Key of the posting in `postings` |
| `title` | yes | Job title |
| `employer` | yes | Employer name |
| `location` | no | Place of work as stated |
| `url` | yes | Link to the posting |
| `found_on` | yes | Date the posting was first found |
| `handed_over_on` | yes | Date of the handover |
| `rule_ids` | no | Nice-to-have rules that matched; used for ranking |

Every posting that passed coarse qualification is handed over exactly once. A run hands over all passed postings that are not yet in the queue, so postings left over from an interrupted run follow in the next one. The tab was read by the predecessor solution; fine qualification now starts from `shortlist`, and the tab remains the record of every handover.

### `runs`

| Column | Required | Meaning |
| --- | --- | --- |
| `run_id` | yes | Identifier of the run |
| `trigger` | yes | `scheduled` for the runs started by the alert export (ADR-0037), `manual` for a start by hand |
| `started_at` | yes | Start timestamp |
| `finished_at` | yes | End timestamp |
| `status` | yes | `succeeded`, `partial` or `failed` |
| `sources_queried` | yes | Number of sources queried |
| `postings_found` | yes | Number of postings found |
| `postings_new` | yes | Number of postings not known before |
| `postings_passed` | yes | Number of new postings that passed coarse qualification |
| `postings_filtered` | yes | Number of new postings filtered out |
| `filtered_by_rule` | no | Filtered postings per rule |
| `errors` | yes | Number of errors |
| `error_types` | no | Technical error types |
| `cost_eur` | yes | Estimated AI cost of the run in euros |
| `postings_classified` | no | Number of postings classified for role fit |
| `verdicts_taken_over` | no | Number of verdicts taken over from the verdict inbox |
| `verdict_lines_invalid` | no | Number of lines in the verdict inbox that were invalid and not taken over |
| `sources_taken_over` | no | Number of sources taken over from the source inbox |
| `pages_fetched` | no | Number of posting pages fetched from career sitemaps |
| `pages_skipped` | no | Number of new sitemap entries skipped before fetching because their address matched an exclusion rule (#113) |
| `postings_with_text` | no | Number of postings classified for role fit with their posting text; the others were classified from the title only (#105) |
| `board_postings` | no | Number of new postings read from job boards of applicant tracking systems (#7) |
| `board_postings_skipped` | no | Number of new job board postings dropped before storing because their title matched an exclusion rule (#7) |
| `shortlist_entries` | no | Number of entries written to the shortlist, postings without a verdict only since #280 (#123) |
| `work_models_assessed` | no | Number of postings to apply to whose work model was assessed (#128) |
| `role_names_taken_over` | no | Number of role name entries taken over from the role name inbox (#143) |
| `role_names_judged` | no | Number of postings to apply to matched to a role name (#143) |
| `role_names_proposed` | no | Number of new role names proposed at apply decisions (#143) |
| `silent_sources` | no | Number of active sources marked `silent` in `source_status` (#9) |
| `failed_sources` | no | Number of active sources marked `failed` in `source_status` (#9) |
| `alert_findings_recorded` | no | Number of rows added to `alert_findings` (#195) |
| `must_have_checked` | no | Number of postings given a must-have check (#212) |
| `must_have_conflicts` | no | Number of those checks with the result `conflict` (#212) |
| `must_have_without_text` | no | Number of those checks left `unclear` because no posting text could be read (#212) |
| `validation_kept_conflict` | no | Postings whose latest verdict is *keep* and whose latest check is `conflict`; must be 0 before hiding is enabled (#212) |
| `validation_dismissed_checked` | no | Postings whose latest verdict is *dismiss* and that have a check with posting text (#212) |
| `validation_dismissed_conflict` | no | Of those, postings whose latest check is `conflict`: the dismissals the check would have taken over (#212) |
| `copies_dismissed_by_link` | no | Postings without a verdict of their own left out of the shortlist because a posting with the same link was dismissed (#249) |
| `copies_dismissed_by_title` | no | Postings without a verdict of their own left out of the shortlist because a posting of the same employer with the same normalised title was dismissed (#249) |
| `application_events_taken_over` | no | Application events taken over from the verdict inbox (#108) |
| `postings_dealt_with` | no | Open postings left out of the shortlist because they, or a copy of them, have an application status that closes them (#108) |
| `copies_merged` | no | Open copies listed under another copy's shortlist entry instead of their own (#182) |
| `must_have_excluded` | no | Open postings left out of the shortlist because their latest must-have check is `conflict` (#257) |
| `location_excluded` | no | Open postings left out of the shortlist because their listing names on-site or hybrid work, or a concrete place without remote work, outside the home region of the `presence` no-go (#257, #264) |
| `alert_lookups_tried` | no | Alert postings looked up on their employer's public job board and written to `alert_lookups` (#216) |
| `alert_lookups_found` | no | Of those, postings found there with exactly one matching posting (#216) |
| `in_progress_entries` | no | Number of kept postings written to `in_progress` (#280) |
| `recall_lines_taken_over` | no | Lines of the recall inbox taken over into `recall_probes` (#285) |
| `recall_lines_invalid` | no | Lines of the recall inbox that are invalid and were not taken over (#285) |
| `level_excluded` | no | Open postings left out of the shortlist because they are technical roles with Senior, Lead, Staff or Principal in the title (#308) |
| `waiting_for_text` | no | Open forward deployed postings left out of the shortlist until their text has been checked (#308) |
| `role_fit_excluded` | no | Postings without a verdict whose latest role fit is `does_not_fit`, listed in `sorted_out` (#308) |
| `sample_lines_taken_over` | no | Weeks of the `sorted_out` sample whose checked result the run took over from the recall inbox (#308) |
| `title_triage` | no | Open postings without text written to `title_triage` (#331) |
| `judged_without_text` | no | Postings the role fit step judged without a posting text; the spec's target is 0, more is a health finding (#331) |

Every run that reaches the sheet appends exactly one row, also when it fails after it has started (`status` `failed`, with the counts and AI cost known up to the failure, then the workflow fails; #200). `partial` means some messages could not be read. If the sheet cannot be reached at all, no row is written and the failed workflow is the signal. `run_id` is `gh-<run>-<attempt>` for GitHub Actions runs.

### `role_fit`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the result belongs to |
| `classified_on` | yes | Date of classification |
| `fit` | yes | `fits`, `does_not_fit` or `unsure` |
| `reason` | yes | One-line reason given by the model |
| `new_for_you` | no | `true` if the role type is not in the role profile but plausibly fits the drivers |
| `model` | yes | Model that classified, e.g. `claude-haiku-5-5` |
| `profile_version` | yes | Last modification time of the role profile the result is based on |
| `priority` | no | Written only by prompt version 3 on one day (#123) and no longer used (#125); empty otherwise |
| `wildcard` | no | `true` if the posting fits only through the wildcard the role profile defines, such as a role without a coding core at a company that builds AI products (prompt version 7, #308) |

A posting gets at most one valid result per day, and results are only appended: the latest valid result per posting counts, earlier ones stay as history; a result without a valid answer counts only while the posting has no valid one (#125). Postings without a result are classified in later runs, newest first, within the limits per run. When the profile document changes (its version is stored as `profile_version`), open postings — *fits* or *unsure*, not dismissed — are classified once more against the new version, before the new postings so that a full run cannot crowd them out (ADR-0033). A posting without text is never `fits` (ADR-0033). A posting whose role fit is `does_not_fit` is left out of the shortlist unless its latest verdict is *keep* (#123). An answer that does not validate is stored as `unsure` and counted as an error of type `role-fit-invalid-answer`. Such a posting is classified once more by the next run, the same day as well.

### `verdicts`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the verdict belongs to |
| `given_on` | yes | Date the candidate gave the verdict |
| `verdict` | yes | `keep` or `dismiss` |
| `reason` | no | The candidate's reason, if given |
| `taken_over_on` | yes | Date the run took the verdict over from the inbox |
| `decision` | no | For a kept posting: `apply`, `apply_with_question`, `read_first` or `ask_first` (#128) |
| `role_level` | no | For `apply` and `apply_with_question`: the role fit the candidate set, `very_good`, `good` or `ok` (#128) |

The candidate gives verdicts in the chat; Claude appends them to the verdict inbox, a Google Doc in the candidate's Klarflux folder, one verdict per line as JSON with the fields `posting_key`, `verdict`, `reason` (optional), `given_on`, and for kept postings optionally `decision` and `role_level`. Empty lines and lines starting with `#` are ignored. Each run validates every line in code: the posting must be stored, the verdict valid and the date not in the future. Valid verdicts not yet stored are appended; reading the inbox again changes nothing. Invalid lines are counted in the run log, never stored. A posting can receive several verdicts; the latest `given_on` counts, and on the same day the one taken over last.

### `shortlist`

| Column | Required | Meaning |
| --- | --- | --- |
| `rank` | yes | Position in the application backlog, starting at 1 |
| `fit` | yes | Latest role fit: `fits`, `unsure` or `does_not_fit` |
| `priority` | no | Not used (#125); kept empty until the ranking of postings to apply to replaces it |
| `title` | yes | Title of the posting |
| `employer` | yes | Employer of the posting |
| `location` | no | Location as published |
| `verdict` | no | The candidate's latest verdict, if any |
| `reason` | yes | Reason of the latest role fit |
| `url` | yes | Address of the posting |
| `found_on` | yes | Date the posting was first found |
| `posting_key` | yes | Posting the entry belongs to |
| `decision` | no | The candidate's decision from the latest verdict |
| `role_level` | no | The role level the candidate set |
| `work_model` | no | The work model level, if assessed |
| `role_name` | no | The role name the posting was matched to, for postings to apply to (#143) |
| `status` | no | The application status, `question_sent` or `answer_received`, while the posting waits for an answer (#108) |
| `copies` | no | How many further open copies of the posting this entry stands for; empty when none (#182) |
| `must_have` | no | Result of the latest must-have check (`conflict`, `unclear`, `clear`); empty while the posting has no AI check yet, for example because a cost cap or the monthly AI budget was reached. The review shows such entries with a warning |
| `wildcard` | no | `true` if role fit marks the posting as a wildcard of the role profile; the review labels it *Wildcard* (#308) |

Every run replaces all rows below the header. Open postings are listed: those whose role fit that counts is `fits` or `unsure`, and any posting whose latest verdict is `keep`; a latest verdict `dismiss` always leaves a posting out. A dismissal applies to every copy of the posting: a posting without a verdict of its own is left out when a dismissed posting has the same link, or the same employer and the same normalised title (case, punctuation, gender markers such as `(m/w/d)` and legal forms such as `GmbH` ignored; #249). The order is strict. Postings whose latest verdict has the decision `apply` or `apply_with_question` come first, ranked by role level (`very_good`, `good`, `ok`, empty last), then work model (`very_good`, `good`, `unknown` or not yet assessed, `ok`), then the newest found first (#128). All other open postings follow, ranked by fit (`fits`, `unsure`, `does_not_fit`), then postings whose latest verdict is `keep` before the others, then the newest found first (#125). The latest application event is the posting's application status (#108): a posting with the status `applied`, `interview`, `offer`, `rejected` or `withdrawn` is never listed, nor is a copy of it (same link, or same employer and normalised title) without a status of its own. A posting with the status `question_sent` or `answer_received` stays, shows it in `status`, and is ranked after every posting without status, in the same order among themselves. Open copies of each other (same link, or same employer and normalised title, also through a third copy) are listed once (#182): the entry is the copy with the latest application status, else the latest verdict, else the copy from a source with `full_text`, else the copy found first; `copies` counts the others, and the entry is ranked by its own fit and verdict. The rank is a proposal; the decision stays with the candidate (P1).

Open postings with a no-go are left out and listed in `sorted_out` instead, unless their latest verdict is `keep` (#257): a posting whose latest must-have check is `conflict`, and a posting whose listed location names on-site or hybrid work (for example `City (Vor Ort)`, `City (On-site)`, `City (Hybrid)`) at a place outside the home places of the active `presence` no-go, or beyond its drive time (#276). The location is compared by the same code as the must-have check: hybrid work at the exception place stays listed, because the office days are unknown; on-site work there counts as five days. A location that names remote work never leads to a conflict. A location that names a concrete place without any work model marker (for example `City`, `City, State, Country`) counts as hybrid presence there with unknown office days, because remote postings almost always say so in the listing; it is left out with its own reason, unless the must-have check has read the posting text and found it clear (#264). A location that names only countries, German states, a supranational area or several places (for example `Deutschland`, `Schweiz`, `Europäische Union`, `verschiedene Arbeitsorte`, `Deutschland (Hybrid)`) never leads to a conflict (P9).

The open postings are written in two tabs (#280): postings without a verdict go to `shortlist`, postings whose latest verdict is `keep` go to `in_progress`. Each tab keeps the order above and is ranked from 1, so `shortlist` is the candidate's working list of postings still to decide, and `in_progress` shows the kept postings with their decision and status. Dismissed postings stay in `verdicts`, postings dealt with in `application_events`; no data is deleted.

### `in_progress`

| Column | Required | Meaning |
| --- | --- | --- |
| `rank` | yes | Position in the application backlog, starting at 1 |
| `fit` | yes | Latest role fit: `fits`, `unsure` or `does_not_fit` |
| `priority` | no | Not used (#125); kept empty until the ranking of postings to apply to replaces it |
| `title` | yes | Title of the posting |
| `employer` | yes | Employer of the posting |
| `location` | no | Location as published |
| `verdict` | no | The candidate's latest verdict, if any |
| `reason` | yes | Reason of the latest role fit |
| `url` | yes | Address of the posting |
| `found_on` | yes | Date the posting was first found |
| `posting_key` | yes | Posting the entry belongs to |
| `decision` | no | The candidate's decision from the latest verdict |
| `role_level` | no | The role level the candidate set |
| `work_model` | no | The work model level, if assessed |
| `role_name` | no | The role name the posting was matched to, for postings to apply to (#143) |
| `status` | no | The application status, `question_sent` or `answer_received`, while the posting waits for an answer (#108) |
| `copies` | no | How many further open copies of the posting this entry stands for; empty when none (#182) |
| `must_have` | no | Result of the latest must-have check (`conflict`, `unclear`, `clear`); empty while the posting has no AI check yet, for example because a cost cap or the monthly AI budget was reached. The review shows such entries with a warning |
| `wildcard` | no | `true` if role fit marks the posting as a wildcard of the role profile; the review labels it *Wildcard* (#308) |

Same columns as `shortlist`. Every run replaces all rows below the header with the open postings whose latest verdict is `keep`, ranked from 1: postings to apply to first, postings waiting for an answer last (#280). A posting leaves the tab when its latest verdict becomes `dismiss` or its application status closes it (#108).

### `sorted_out`

| Column | Required | Meaning |
| --- | --- | --- |
| `title` | yes | Title of the posting |
| `employer` | yes | Employer of the posting |
| `location` | no | Location as published |
| `reason` | yes | Why the posting was left out: the reason of the must-have check, or the listed workplace |
| `url` | yes | Address of the posting |
| `found_on` | yes | Date the posting was first found |
| `posting_key` | yes | Posting the entry belongs to |
| `exclusion` | yes | `role_fit`, `must_have`, `level`, `location` or `waiting_for_text` (not sorted out for good: the posting returns once its text is checked) |
| `sample_week` | no | ISO week, such as `2026-W51`, when the row is in that week's sample to check (#308) |

Every run replaces all rows below the header, newest found first. Every run also marks up to 20 rows sorted out for good (not `waiting_for_text`) with the current ISO week in `sample_week`: the rows with the smallest hash of week and posting key, so the sample stays the same within a week. The skill `check-sorted-out` checks them once a week (spec Finden, behaviour 9). The candidate brings a posting back with the verdict `keep`; it is then listed in `in_progress` (P1, #280). Postings are never deleted from the posting inventory.

### `title_shadow`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting of the title triage the answer belongs to |
| `judged_on` | yes | Date of the answer |
| `hide` | yes | `True` where the AI would not have shown the posting |
| `reason` | yes | One-line reason given by the model |
| `model` | yes | Model that answered |
| `profile_version` | yes | Version of the role profile |
| `prompt_version` | yes | Version of the prompt; only answers of the current version count |

Append-only; a posting is judged once, only while it is in the title triage and has no verdict. No other step reads the tab, and its content is not shown to the candidate before the decision (spec *Finding postings*, behaviour 7). Counts, compared with `verdicts`: a posting ever kept is *kept*; one dismissed with the reason `title triage` is *dismissed*. The test ends by its own rule ([spike 0016](../research/spikes/0016-learning-from-dismissal-reasons.md)).

### `title_triage`

| Column | Required | Meaning |
| --- | --- | --- |
| `title` | yes | Title of the posting |
| `employer` | yes | Employer of the posting |
| `location` | no | Location as published |
| `url` | yes | Address of the posting |
| `found_on` | yes | Date the posting was first found |
| `posting_key` | yes | Posting the entry belongs to |
| `copies` | no | Number of other open copies listed under this entry (same link, or same employer and normalised title) |

Spec *Finding postings*, behaviour 7 (#331). A posting without text is never judged by the AI. The role fit step judges only postings of sources whose texts the run reads (`career_sitemap`, `ats_board`, `portal`); alert postings get a role fit only from a text the alert lookup found (`alert_lookups`). Every run replaces all rows below the header, newest found first, with the open postings found since 2026-12-05 that have no role fit from text, no verdict, no closing application status and no deterministic exclusion (keyword rule, must-have conflict, level, location; these go to `sorted_out`). Role fits judged from a title alone before the change are ignored for postings found since that day, so the title-only postings of the 14 days before the change moved to the triage once.

The candidate dismisses a posting on the review page, asks first or applies. A dismissal goes to the verdict inbox as `dismiss` with the reason `title triage`, followed by a colon and the candidate's note where there is one (`title triage: …`); *ask first* and *apply* go there as `keep` with the decision (#333). A posting whose text is found later gets its role fit from it and leaves the tab.

### `work_model`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the assessment belongs to |
| `assessed_on` | yes | Date of the assessment |
| `level` | yes | `very_good`, `good`, `ok` or `unknown` |
| `reason` | yes | One-line reason given by the model, naming the work model |
| `model` | yes | Model that assessed |
| `profile_version` | yes | Last modification time of the role profile the assessment is based on |

Postings whose latest verdict has the decision `apply` or `apply_with_question` are assessed once, in a step of its own after role fit, so that a failure there never affects role fit. The model judges only the work model against what the role profile says about work location; the posting text is passed where a source provides it. An answer that does not validate stores nothing and is counted as an error of type `work-model-invalid-answer`; the posting is tried again in a later run. The step stops at an estimated 0.10 EUR per run (`KLARFLUX_WORK_MODEL_MAX_COST_EUR`).

### `role_names`

| Column | Required | Meaning |
| --- | --- | --- |
| `name` | yes | Role name, e.g. `Solutions Engineer` |
| `origin` | yes | `seed` (known to the candidate before) or `discovered` (found at an apply decision) |
| `status` | yes | `proposed`, `approved` or `rejected` |
| `example_posting_key` | no | Posting the name was discovered with, or an example |
| `reason` | no | One-sentence reason, naming the core task |
| `added_on` | yes | Date the entry was made |

Entries are only appended; with several entries for one name, compared case- and space-insensitively, the latest one counts. The candidate confirms or rejects names in the chat; Claude appends them to the role name inbox, a Google Doc in the candidate's Klarflux folder, one entry per line as JSON with the fields `name`, `origin`, `status`, `example_posting_key` (optional), `reason` (optional) and `added_on`. Each run validates every line in code and appends entries not yet stored; invalid lines are counted, never stored. Every name in the list is *known*, whatever its status: approved names are used for alert suggestions, rejected ones are never proposed again. A name with origin `discovered` and status `approved` is a role Klarflux discovered that the candidate applies to and did not know before (H12).

### `role_name_matches`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the match belongs to |
| `judged_on` | yes | Date of the judgement |
| `role_name` | yes | The role name the posting was matched to |
| `new` | yes | `True` when the role was not yet in the list and was proposed as a new name |
| `reason` | yes | One-sentence reason given by the model, naming the core task |
| `model` | yes | Model that judged |

Postings whose latest verdict has the decision `apply` or `apply_with_question` are judged once, after the work model step, against every name in `role_names`, rejected ones included: the same role (a variant in language, gender form or seniority, or a synonym) is matched to the listed name; a role whose core task differs from every listed role is appended to `role_names` as `discovered` and `proposed`. Role fit and other verdicts never add names. Nothing is judged while the list is empty. An answer that does not validate stores nothing and is counted as an error of type `role-names-invalid-answer`; the posting is tried again in a later run. The step stops at an estimated 0.10 EUR per run (`KLARFLUX_ROLE_NAME_MAX_COST_EUR`).

### `alert_suggestions`

| Column | Required | Meaning |
| --- | --- | --- |
| `role_name` | yes | An approved role name |
| `location` | yes | A location from the repository variable `KLARFLUX_ALERT_LOCATIONS`, separated by `;` |

Every run replaces all rows below the header: every approved role name at every location. The candidate creates job alerts himself; Klarflux creates nothing externally (P1, ADR-0008).

### `source_status`

| Column | Required | Meaning |
| --- | --- | --- |
| `source_id` | yes | The source, as in `sources` |
| `name` | no | The source's display name |
| `type` | yes | The source type |
| `checked_on` | yes | Date of the run that wrote the row |
| `new_this_run` | yes | Postings from this source that were new in this run |
| `active_days` | yes | Number of the seven days before `checked_on` on which postings from this source were found |
| `last_new_on` | no | Latest date a posting from this source was found; empty when the source never delivered |
| `days_since_last_new` | no | Days between `last_new_on` and `checked_on` |
| `warning` | no | `failed` when the source could not be read in this run; `silent` when it was attempted, was active on at least three of the last seven days and delivered nothing new in this run, today or yesterday |
| `last_attempt_on` | no | Date of the last run that tried to read the source |
| `last_success_on` | no | Date of the last run that read the source without error |
| `error_type` | no | Error type when the source failed in this run, e.g. `sitemap-unreadable`, `ats-board-unreadable`, `portal-unreadable`, `no-postings` |

Every run replaces all rows below the header with one row per active source. The status is derived from the stored postings; a posting found from an e-mail alert counts on the date of its alert. Every retrieval path reports which sources it attempted and which failed. E-mail alert sources count as attempted in every run, because every run reads the alert buffer; an alert source fails when its messages in this run could not be read and none delivered postings. A failed source is never shown as a source without results. `last_attempt_on` and `last_success_on` are carried over from the previous status while a source is not due or fails. The run summary shows the numbers of silent and failed sources only, never their names (P8).

### `alerts`

| Column | Required | Meaning |
| --- | --- | --- |
| `alert_id` | yes | The alert's own ID, as it appears in the job links of its messages; for LinkedIn the saved search ID |
| `source_id` | yes | The e-mail alert source the messages came from, as in `sources` |
| `label` | no | The alert's search text and place as stated in the first message that named them, at most 200 characters; the place is kept and the search text shortened. LinkedIn states the full text in its confirmation ("wurde erstellt") and a shortened one in its digests |
| `first_seen_on` | yes | Date of the first message from this alert |

Append-only; an alert ID is stored once. Alerts are read from LinkedIn messages only, because only they name their alert in every job link. A message whose job links carry no alert ID, or more than one, keeps its postings and is counted as an error of type `alert-id-missing`. Deleted alerts stay in the tab; their last message ends their findings.

### `alert_findings`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Key of the posting in `postings` |
| `alert_id` | yes | The alert that delivered it, as in `alerts` |
| `first_found_on` | yes | Date of the first message in which this alert delivered the posting |

Append-only; one row per posting and alert, so a posting several alerts delivered has several rows and overlap between alerts can be counted. Findings are recorded for every message in the alert buffer, also for postings already in the inventory; since the buffer keeps messages for three days, a run records the findings of those days. Counts and verdicts per alert are derived by joining with `postings` and `verdicts`. The run log and summary show the number of rows added only, never IDs or labels (P8).

### `no_gos`

| Column | Required | Meaning |
| --- | --- | --- |
| `no_go_id` | yes | Stable identifier of the no-go |
| `type` | yes | `technical_depth`, `platform_or_domain`, `travel`, `presence`, `region`, `sales`, `language`, `contract`, `method` or `salary` |
| `values` | no | Places or terms, depending on the type (below) |
| `limit` | no | A number, depending on the type (below) |
| `exception` | no | For `presence` only: one place outside the home region where presence is allowed |
| `statement` | yes | The no-go in plain words, as approved by the candidate |
| `status` | yes | `proposed`, `active` or `retired`; only `active` no-gos are applied |
| `added_on` | yes | Date the no-go was added |
| `changed_on` | yes | Date of the last change |
| `drive_minutes` | no | For `presence` only: the longest drive time by car in minutes from the first place of `values` (#276); the limit for hybrid work, and for on-site work unless `drive_minutes_on_site` is set |
| `drive_minutes_on_site` | no | For `presence` with `drive_minutes` only: the longest drive time by car for on-site work, if it differs from hybrid work (#308) |

Values and limits per type (ADR-0032); the concrete values are the candidate's and never enter the repository or the prompt:

- `technical_depth`: conflict when hands-on development, model training or running infrastructure is the core of the role and multi-year professional experience in it is a must. Otherwise the named technologies are a growth area.
- `platform_or_domain`: conflict when deep expertise in a platform or domain is the core must (e.g. certified platform consultant, several years in a regulated industry). Otherwise it is a growth area.
- `travel`: `limit` is the highest acceptable travel share in percent, `values` the places of the home region. A higher share conflicts when it involves overnight stays or nationwide or international travel; day trips within the home region are no conflict.
- `presence`: `values` are the places of the home region, `exception` a nearby place, `limit` the office days per week allowed there (default 1). On-site or hybrid presence elsewhere conflicts, as does remote work that requires residence abroad. With `drive_minutes` set (#276), the first place of `values` is the home place, and presence at another place is compared with the drive time stored in `drive_times`: within the limit it is no conflict, beyond it it conflicts, and a place without a stored drive time is `unclear` (P9). Places in `values` and the exception place keep their meaning without a lookup. On-site presence is compared with `drive_minutes_on_site` where it is set, hybrid presence and a place without a work model always with `drive_minutes` (#308). Without `drive_minutes`, or without the secret `KLARFLUX_ORS_API_KEY`, presence is compared with the places of `values` only.
- `region`: `values` are excluded places of workplace or employer.
- `sales`: conflict when revenue or quota responsibility is the core of the role.
- `language`: `values` are the accepted languages, such as `English; German`; any other language as a must conflicts.
- `contract`: `values` are the contract forms ruled out: `freelance`, `part_time`, `working_student`, `junior`.
- `method`: conflict when classic project management (PMP, waterfall) or process reengineering or modelling is the core of the role.
- `salary`: `limit` is the salary floor in EUR per year; a stated range whose upper end is below it conflicts.

Rows are updated in place but never deleted; a retired no-go keeps its row. Changes apply to postings checked from the next run on.

### `must_have_checks`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the check belongs to |
| `checked_on` | yes | Date of the check |
| `result` | yes | `conflict`, `unclear` or `clear` |
| `no_go_ids` | no | The no-gos in conflict, or left unclear |
| `reason` | no | Why, in one line per no-go; required for `conflict` |
| `growth_area` | no | Learnable technologies, platforms or domains the posting asks for; no conflict |
| `verdict` | no | The candidate's latest verdict when the posting was checked, for the validation against past verdicts |
| `model` | no | Model that extracted the facts; empty when no posting text could be read |
| `prompt_version` | yes | Version of the extraction prompt |
| `work_mode` | no | Work model the text names: `on_site`, `hybrid`, `remote` or `not_stated`; empty without text and for checks before #308. A `clear` check whose text names no work model does not override a listing place beyond the drive time (#308) |

Append-only; a posting is checked once, and once more with the text found for it in `alert_lookups` (#216), also on the same day (#352); the latest check counts. Checked are postings that passed the keyword rules and can reach the shortlist first: postings found on or after `KLARFLUX_MUST_HAVE_SINCE` whose role fit is *fits* or *unsure*, or that have no role fit yet or a latest verdict *keep*, newest first; then older open postings, once each (#215). Postings with a verdict follow, so that the check can be validated against past verdicts; all within the limits per run. A posting whose role fit is *does not fit* without a *keep* is checked only when it has a verdict. A posting without readable text, or without a valid answer from the model, is `unclear` (P9). The validation found no kept posting with `conflict`, and the candidate approved leaving shadow mode on 2026-12-09: a posting whose latest check is `conflict` is left out of the shortlist unless its latest verdict is `keep` (#257). Role fit is not affected.

### `alert_lookups`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Key of the LinkedIn or BA alert posting in `postings` |
| `looked_up_on` | yes | Date of the lookup |
| `result` | yes | `found` (exactly one board posting with the same normalised title), `not_found` (none), `ambiguous` (several) or `no_board` (no name derived from the employer answers on Ashby, Greenhouse, Lever, Personio or Recruitee) |
| `board` | no | The board that answered, such as `greenhouse:example`; empty for `no_board` |
| `url` | no | The board posting found; only for `found` |

Append-only; a posting is looked up once; a `no_board` result from before 2026-12-18, when Personio and Recruitee were added, is looked up once more (#308). Looked up are alert postings whose latest role fit is *fits* or *unsure*, open postings first, newest first, at most `KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS` (default 50) per run. Board names come from the employer only (lower case, legal forms removed, words joined with nothing or a hyphen); a BA title "Employer: Title" names its employer. Titles are compared without gender markers and punctuation. A board that gives no clear answer (server error, no connection) records nothing, and the posting is tried again in a later run. No model call is made for a lookup. A found posting's text is read again from the board when needed and never stored: the posting gets one role fit recheck and one must-have check with it, at most `KLARFLUX_ALERT_TEXTS_MAX_JUDGED` (default 5) per run, and not on a day it already has a role fit or check. The share of `found` among all rows measures hypothesis H15.

### `drive_times`

| Column | Required | Meaning |
| --- | --- | --- |
| `place` | yes | The workplace as named by a listing, without work model marker, in lower case |
| `origin` | yes | The home place the drive time starts from, in lower case |
| `looked_up_on` | yes | Date of the lookup |
| `result` | yes | `found` or `not_found` (no town found, or no route by car) |
| `latitude` | no | Latitude of the place; only for `found` |
| `longitude` | no | Longitude of the place; only for `found` |
| `minutes` | no | Drive time by car in minutes; empty when the straight-line distance alone rules out the limit (no route requested) |

Append-only; the latest row per place and home place counts. Looked up are the places named by listings that do not name remote work, newest postings first, at most `KLARFLUX_DRIVE_TIME_MAX_LOOKUPS` (default 100) per run, only while the active `presence` no-go has `drive_minutes` and the secret `KLARFLUX_ORS_API_KEY` is set. Geocoding and routing use the hosted openrouteservice API (ADR-0034). A place is looked up once; a `not_found` place is tried again after 30 days; a failed request records nothing and is tried again in the next run. A place whose straight-line distance needs longer than the longer of both limits even at 130 km/h is not routed. After a change of the home place, places are looked up again for it, reusing their coordinates. The tab holds places and coordinates only, never posting content.

### `verdict_rejects`

| Column | Required | Meaning |
| --- | --- | --- |
| `line` | yes | Line number in the verdict inbox, counted from 1 |
| `content` | yes | The line as written, cut to 500 characters |
| `reason` | yes | `not_json`, `unexpected_fields` (a field outside the verdict format), `invalid_value` (verdict, status, date, decision or role level invalid), `unknown_posting` (no stored posting has this key or link), `ambiguous_link` (several stored postings have this link) or `future_date` |
| `checked_on` | yes | Date of the run that read the line |

Rewritten whenever the verdict inbox is read; empty when every line was taken over. The candidate corrects a line in the inbox, and the next run takes it over. The content stays in the sheet; logs and the run summary only count the lines (P8).

### `application_events`

| Column | Required | Meaning |
| --- | --- | --- |
| `posting_key` | yes | Posting the event belongs to |
| `given_on` | yes | Date the candidate reported the event |
| `status` | yes | `question_sent`, `answer_received`, `applied`, `interview`, `offer`, `rejected` or `withdrawn` |
| `note` | no | The candidate's note, if given |
| `taken_over_on` | yes | Date the run took the event over from the inbox |

Append-only (ADR-0030). The candidate reports an event in the chat; Claude appends it to the verdict inbox as one JSON line with the fields `posting_key`, `given_on`, `status` and optionally `note`. The run validates it like a verdict line (stored posting or unique link, valid status, date not in the future); an invalid line is listed in `verdict_rejects`. The same event is stored once. The latest `given_on` per posting is its application status, and on the same day the event taken over last.

### `recall_places`

| Column | Required | Meaning |
| --- | --- | --- |
| `place_id` | yes | Stable identifier of the place, used in the recall inbox and as subject in `evaluations` |
| `kind` | yes | `board_page` (a job board page the session reads) or `web_search` (a fixed query the session runs) |
| `address` | yes | The page address or the query |
| `status` | yes | `proposed`, `active` or `retired`; only `active` places are searched |
| `added_on` | yes | Date the place was added |

The candidate approves the list and every change to it, so that periods stay comparable (ADR-0035); the concrete list never enters the repository. Rows are updated in place but never deleted; a retired place keeps its row, and earlier lines naming it stay valid. The session reads pages at a person's pace; there is no scraping in code, and the BA job search is not used (terms of use, #216).

### `recall_probes`

| Column | Required | Meaning |
| --- | --- | --- |
| `probed_on` | yes | Date of the probe |
| `place_id` | yes | Place in `recall_places` where the posting was found |
| `url` | yes | Address of the posting as found |
| `title` | yes | Title of the posting |
| `employer` | yes | Employer of the posting |
| `location` | no | Location as published |
| `why_fit` | yes | Why the posting fits, in at most 200 characters |
| `taken_over_on` | yes | Date the run took the line over |
| `result` | yes | `shown`, `sorted_out_title_rule`, `sorted_out_role_fit`, `sorted_out_must_have`, `sorted_out_location`, `sorted_out_level`, `sorted_out_waiting_for_text`, `source_not_delivered` or `not_collected` |
| `posting_key` | no | The stored posting the line was matched to; empty for `source_not_delivered` and `not_collected` |

Append-only. The skill `recall-probe` appends one JSON line per posting to the recall inbox with the fields `probed_on`, `place_id`, `url`, `title`, `employer`, `location` (may be `null`) and `why_fit`; each run validates every line and takes new ones over once (same `probed_on`, `place_id` and `url`). A line with a missing or unexpected field, a `why_fit` over 200 characters, a `place_id` not in `recall_places` or a date in the future is counted as invalid and not stored.

The result is assigned in code. A line is matched to stored postings by its link (without tracking parameters, fragment, `www.` and trailing slash), otherwise by employer and title normalised as in `alert_lookups`. A matched posting is `shown` when it has a verdict or an application status, or when the shortlist lists it or leaves it out only as a copy of a posting already judged or dealt with. Otherwise the stage that kept it away is the result: `sorted_out_title_rule` (filtered by a keyword rule), `sorted_out_must_have`, `sorted_out_location`, `sorted_out_level` or `sorted_out_waiting_for_text` (listed in `sorted_out`), or `sorted_out_role_fit` (latest role fit *does not fit*, no *keep*). Of several matched postings, the one that got furthest counts. A matched posting without a role fit yet gives no result: the line waits in the inbox and is taken over once it has one. An unmatched line is `source_not_delivered` when its employer is the name of an active `ats_board` or `career_sitemap` source, or an `ats_board` address names it; otherwise it is `not_collected`.

### `evaluations`

| Column | Required | Meaning |
| --- | --- | --- |
| `evaluated_on` | yes | Date the row was computed |
| `period_start` | yes | First day of the period |
| `period_end` | yes | Last day of the period; for the recall probe, the probe date |
| `final` | yes | `True` when the period will not be computed again with other data; `False` while it is provisional |
| `touchpoint` | yes | The touchpoint measured, such as `recall` |
| `arm` | yes | `champion` or a challenger's identifier (ADR-0035, section 5) |
| `subject` | yes | An identifier only, such as `all` or a place ID; never content |
| `metric` | yes | Snake case with its unit, such as `probe_found_count` |
| `value` | yes | The measured number |
| `n` | yes | The number of items the measure is based on |
| `signal` | no | A signal marking the row for attention (ADR-0035, section 7), such as `miss` |

Append-only, one row per measure (ADR-0035, section 6). A period computed again appends new rows; the latest `evaluated_on` counts, and of the same day the row appended last. The rows hold numbers and identifiers only, so a monitoring system can read them unchanged.

Recall probe (#285): for every probe date with lines taken over in a run, the run appends rows for touchpoint `recall`, arm `champion`, the subject `all` and every active place or place named by a line. The period is the 14 days up to the probe date; `final` is `False` while lines of that date still wait for a result. Metrics: `probe_found_count`, `probe_shown_count`, `probe_missed_count` and `probe_missed_<result>_count` for every result except `shown`; `n` is the number of postings found for the subject. The signal `miss` marks a `probe_missed_sorted_out_…_count` row whose value is at least 1. Few postings are expected per probe, so the measures are counts, not rates (H16).

Sample of `sorted_out` (#308): the skill `check-sorted-out` appends one line per ISO week to the recall inbox, `{"sample_week": "2026-W51", "checked": 20, "wrong_exclusions": ["level"]}`, with the exclusion of every posting the candidate confirmed as wrongly sorted out. The run appends rows for touchpoint `sorted-out-sample`, arm `champion`, subject `all`; the period is the ISO week from Monday to Sunday, `n` is the number checked. Metrics: `sample_checked_count`, `sample_wrong_count` and `sample_wrong_<exclusion>_count` for every exclusion except `waiting_for_text`. The signal `miss` marks `sample_wrong_count` above 1 (spec Finden: at most 1 in 20). A line whose figures are already recorded for its week is not appended again; a corrected line of the same week is, and the latest counts.
