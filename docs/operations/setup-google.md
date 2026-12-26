# Google setup

- **Purpose:** One-time Google setup for the daily run, and troubleshooting a failed run.
- **Status:** Current
- **Date:** 2026-12-17 (last change)

One-time setup that lets the daily run read job alerts without access to the mailbox (ADR-0017). It takes about 30 minutes in a desktop browser. Nothing from this setup goes into the repository: identifiers are stored as GitHub secrets or script properties.

Result:

- An Apps Script in the candidate's Google account copies new alert messages into the *alert buffer* folder every hour and deletes buffer files after three days.
- A service account without keys can see only the alert buffer; GitHub Actions of this repository may act as it via Workload Identity Federation.

Before you start:

- **Use one Google account throughout:** the account whose Gmail receives the job alerts. Check the account shown in the top right of every console (Google Cloud, Apps Script, Drive) before you create anything; the script reads the mailbox of the account it is created in.
- **On a phone or tablet,** paste into the Apps Script editor with a long tap → *Paste*.

## 1. Create a Google Cloud project

1. Open the [Google Cloud console](https://console.cloud.google.com/) and create a project named `klarflux`.
2. Note the **project number** from the project dashboard.

## 2. Enable the APIs

In *APIs & Services → Library*, enable:

- IAM Service Account Credentials API
- Security Token Service API
- Google Drive API

## 3. Create the service account

1. *IAM & Admin → Service Accounts → Create service account*, name `klarflux-run`.
2. Grant **no roles** and create **no keys**.
3. Note the service account's **e-mail address**.

## 4. Create the workload identity pool

1. *IAM & Admin → Workload Identity Federation → Create pool*, name `github`.
2. Add a provider of type **OpenID Connect (OIDC)**, name `klarflux`, issuer `https://token.actions.githubusercontent.com`.
3. Attribute mapping:
   - `google.subject` = `assertion.sub`
   - `attribute.repository` = `assertion.repository`
   - `attribute.repository_id` = `assertion.repository_id`
4. Attribute condition: `assertion.repository_id == '1470626472' && assertion.repository_owner_id == '206081446' && assertion.ref == 'refs/heads/main'`

The condition ensures that only workflows of this repository that run on `main` can use the pool. It checks the IDs of the repository and its owner, which stay the same when either is renamed; a run on any other branch is rejected with "rejected by the attribute condition" (checked on 2026-12-20).

## 5. Allow the repository to act as the service account

1. Open the service account from step 3 → *Permissions* → *Grant access*.
2. Principal (replace `PROJECT_NUMBER`):

   ```
   principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository_id/1470626472
   ```

3. Role: **Workload Identity User**.

## 6. Install the export script

1. Open [Apps Script](https://script.google.com/) and create a project named `Klarflux alert export`.
2. *Project settings*: enable **Show "appsscript.json" manifest file in editor**.
3. In the editor, replace the content of `appsscript.json` with [`apps-script/src/appsscript.json`](../../apps-script/src/appsscript.json).
4. Rename `Code.gs` to `main.gs` and paste [`apps-script/src/main.js`](../../apps-script/src/main.js). Add a file `logic.gs` and paste [`apps-script/src/logic.js`](../../apps-script/src/logic.js).
5. *Project settings → Script properties*: add `LABEL` with the exact name of the Gmail label that receives job alerts. Supported senders: LinkedIn job alerts and saved searches of the BA job search (`jobsuche@arbeitsagentur.de`, #164); other senders are counted as unsupported.
6. In the editor, select the function `setup` and click **Run**. Google asks for permission: read Gmail, manage files the script creates, and run on a schedule. The app is your own and unverified; continue via *Advanced*.
7. *Executions* shows a line `alerts.export listed=… exported=… deleted=…`.

`setup` creates the folder *Klarflux alert buffer* in your Drive and an hourly trigger. Messages are only read; labels and read status stay unchanged.

Alternatively, the script can be deployed from a computer with [`clasp`](https://github.com/google/clasp).

## 7. Share the alert buffer with the service account

1. In Google Drive, open the folder *Klarflux alert buffer* → *Share*.
2. Add the service account's e-mail address as **Viewer**; do not notify. Drive does not suggest service accounts: type the full address and confirm it with the Enter key.
3. Note the **folder ID**: the part of the folder's URL between `/folders/` and any `?`, without spaces.

## 8. Store the identifiers as GitHub secrets

In the repository: *Settings → Secrets and variables → Actions → New repository secret*:

| Secret | Value |
| --- | --- |
| `KLARFLUX_WIF_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github/providers/klarflux` |
| `KLARFLUX_SERVICE_ACCOUNT` | The service account's e-mail address |
| `KLARFLUX_BUFFER_FOLDER_ID` | The folder ID from step 7 |

## 9. Check access

*Actions → Google access check → Run workflow*. The log shows `google.access buffer_files=N`; N equals the number of files in the alert buffer. If the job fails with HTTP 404, the folder ID secret does not match the folder or the folder is not shared with the service account.

## 10. Create the Klarflux sheet

1. In the *APIs & Services → Library* of the `klarflux` project, enable the **Google Sheets API**.
2. In Google Drive, create a folder `Klarflux` and move the alert buffer into it. If the folder sits inside a shared folder, open *Share → Settings* and turn on **Limit access**: otherwise it inherits the parent's sharing, for example "anyone with the link". Check that only you and the service account have access.
3. In the `Klarflux` folder, create an empty Google Sheet, for example `Klarflux Daten`.
4. Share it with the service account's e-mail address as **Editor**; do not notify.
5. Store its ID as the GitHub secret `KLARFLUX_SHEET_ID`: the part of the sheet's URL between `/d/` and `/edit`.
6. *Actions → Retrieve postings → Run workflow*. The first run creates the tabs and header rows of the [sheet contract](../architecture/sheet-contract.md) and protects the tabs Klarflux writes. It also deletes the empty default tab of the new sheet; tabs you add yourself are kept as long as they hold data.

## 11. Daily run

The alert export starts *Retrieve postings* three times a day, at its first export from 06:00, 12:00 and 18:00 German time, so within the hour after each (ADR-0037). A run takes about ten minutes. GitHub's own schedule is not used: it started runs late or not at all. A manual start (*Actions → Retrieve postings → Run workflow*) is possible at any time; if a run is already in progress, the new one waits for it.

To let the export start the run:

1. On GitHub, open *Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.
2. Name: `Klarflux daily run`. Expiration: at most one year; note the date, the token must be renewed then. Resource owner: your account. Repository access: *Only select repositories* → the Klarflux repository.
3. Permissions → *Repository permissions*: **Actions: Read and write**. Leave every other permission at *No access*. Generate the token and copy it.
4. In the Apps Script project *Klarflux alert export*, replace `appsscript.json`, `main.gs` and `logic.gs` with the current versions from [`apps-script/src/`](../../apps-script/src/).
5. *Project settings → Script properties*: add `GITHUB_TOKEN` with the token and `GITHUB_REPOSITORY` with `owner/name` of the repository.
6. Select the function `setup` and click **Run**. Google asks once more for permission, now also to connect to an external service (GitHub).
7. After the next start hour, *Executions* shows a line `run.start status=204`, and the run log a run with trigger `scheduled`. Another status code means the start failed; the export retries every hour until a start succeeds or the next start hour comes.

Without `GITHUB_TOKEN`, the export works as before and starts no run.

Each run shows a summary at the top of its run page (*Actions → Retrieve postings → a run*): run ID, trigger, status, error type and counts, never posting content. When a run fails, GitHub sends an e-mail to the account that started it, which for the daily run is the token's owner; the summary is one click away from it.

To pause the daily run, remove `GITHUB_TOKEN` from the script properties, or open *Actions → Retrieve postings → ⋯ → Disable workflow*; *Enable workflow* resumes it.

## 12. AI model access for role fit

Role fit (ADR-0020) calls Claude Haiku through the Anthropic API (ADR-0022).

1. **Console account:** sign in at [platform.claude.com](https://platform.claude.com); the Claude subscription does not include API usage.
2. **Credit and limit:** buy a small prepaid credit under *Settings → Billing* and set a monthly spend limit under *Settings → Limits*. Keep this provider-side limit in place: Klarflux has its own monthly cap (below), but the provider's limit also covers calls outside the daily run, such as the evaluation.
3. **API key:** create a key and store it as the GitHub secret `KLARFLUX_ANTHROPIC_API_KEY`. Never paste it anywhere else.
4. **Target picture:** share the document *Klarflux – Zielbild* (drivers, role profile and abilities section, ADR-0033) in the Klarflux folder with the service account as *Viewer*, and store its ID (the part of the document's address between `/d/` and `/edit`) as the GitHub secret `KLARFLUX_ROLE_PROFILE_ID`.

All AI steps together stay within a monthly budget of 15 EUR (repository variable `KLARFLUX_MONTHLY_BUDGET_EUR`). Before a run starts, it sums the AI cost of all run log rows of the current calendar month (UTC). The AI steps of a run share the remaining budget on top of their own caps, so a run crosses the cap by at most one batch. At or above the cap, the AI steps make no model call, but every other step runs: postings are collected, verdicts taken over and the shortlist rewritten, so no alert posting is lost; the run is `partial` with error type `budget-cap-reached`, and new postings are assessed once budget is available again. From 80 % of the cap on, the run summary shows the amount spent this month (#23). Each run classifies up to 100 postings and stops at an estimated 0.50 EUR; both limits can be changed with `KLARFLUX_ROLE_FIT_MAX_POSTINGS` and `KLARFLUX_ROLE_FIT_MAX_COST_EUR`. Postings from career sitemap sources are classified with their posting text, read from the employer's page at classification time with the same spacing as the sitemap step (`KLARFLUX_SITEMAP_DELAY_SECONDS`); the run summary shows how many were classified with text and from the title only (#105). Every run rewrites the tab `shortlist` with the open postings, strictly ranked; the tab is created by the run (#123). For postings the candidate decided to apply to, a separate step assesses the work model against the role profile, once per posting and within an estimated 0.10 EUR per run (`KLARFLUX_WORK_MODEL_MAX_COST_EUR`); its prompt is checked by the same *Evaluate role fit* workflow (#128). After a prompt change, start *Evaluate role fit* by hand; it checks the prompt against the synthetic evaluation set. The must-have check (ADR-0032, #212) compares the facts a posting states with the active no-gos in the tab `no_gos`, which the run creates empty; the candidate fills it, and only rows with status `active` count. It starts once the repository variable `KLARFLUX_MUST_HAVE_SINCE` holds a date: postings that can reach the shortlist are checked first (found on or after that date and not *does not fit*, newest first, then older open postings), then once every posting with a verdict, for the validation against past verdicts. Each run checks up to 100 postings within an estimated 0.20 EUR (`KLARFLUX_MUST_HAVE_MAX_POSTINGS`, `KLARFLUX_MUST_HAVE_MAX_COST_EUR`; raise them for one run to check all postings with a verdict at once). Results go to the tab `must_have_checks` and have no effect yet; the run summary shows the validation counts. Its prompt is checked by the *Evaluate role fit* workflow too. LinkedIn and BA alert postings carry no text; after role fit, those that *fit* or are *unsure* are looked up once on the employer's public job board (Ashby, Greenhouse, Lever), up to 50 per run (`KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS`), without a model call, and the result goes to the tab `alert_lookups`. A found text gives the posting one role fit recheck and a must-have check, up to 5 per run (`KLARFLUX_ALERT_TEXTS_MAX_JUDGED`), about 1.2 cents each (#216). Claude on Vertex AI remains available with `KLARFLUX_AI_PROVIDER=vertex` (ADR-0021), but needs quota for partner models in the Google Cloud project.

## 13. Verdict inbox

The candidate gives verdicts on postings in the chat; Claude appends them to the verdict inbox, and each run takes new verdicts over into the tab `verdicts` (#94).

1. **Inbox:** Claude creates the Google Doc *Klarflux – Urteile* in the Klarflux folder; it may start with a comment line beginning with `#`.
2. **Sharing:** share the document with the service account as *Viewer*; the run never changes it.
3. **Secret:** store its ID (the part of the document's address between `/d/` and `/edit`) as the GitHub secret `KLARFLUX_VERDICT_INBOX_ID`.

The run summary shows how many verdicts were taken over and how many lines were invalid, never their content. An invalid line is not taken over; the tab `verdict_rejects` lists it with its line number and reason (#249). Correct it in the chat, and the next run takes it over.

## 14. Source inbox and career sitemaps

Approved sources reach the source register through the source inbox (#104); active career sitemaps are read in every run (ADR-0023).

1. **Inbox:** Claude creates the Google Doc *Klarflux – Quellen-Eingang* in the Klarflux folder; it may start with a comment line beginning with `#`.
2. **Sharing:** share the document with the service account as *Viewer*; the run never changes it.
3. **Secret:** store its ID (the part of the document's address between `/d/` and `/edit`) as the GitHub secret `KLARFLUX_SOURCE_INBOX_ID`.

Each run fetches at most 50 new posting pages (`KLARFLUX_SITEMAP_MAX_PAGES`), one second apart (`KLARFLUX_SITEMAP_DELAY_SECONDS`), and respects each site's robots.txt. All fetches of a run, from career sitemaps, job boards and posting texts, stop after 15 minutes in total (`KLARFLUX_FETCH_MAX_MINUTES`); the remaining sources are skipped with a notice and read in the next run. A redirect to another host or to http is refused like a direct request; a large first load spreads over several days. A sitemap that lists a whole website needs a `path_pattern` in its inbox line, such as `/jobs/*`, so that only postings count (#113). Entries whose address contains a keyword of an active exclusion rule on the title are skipped before fetching. The run summary shows sources taken over, pages fetched and pages skipped, never content.

An employer whose postings are published through the public job board of its applicant tracking system is added with the type `ats_board` and an address that names provider and board, such as `ashby:example` for the board `jobs.ashbyhq.com/example`, `greenhouse:example` for `boards.greenhouse.io/example` or `lever:example` for `jobs.lever.co/example` (#120); the `name` is used as employer (#7). Each run reads every active board once; the run summary shows job board postings and those skipped early. A board lists an employer's postings worldwide, so postings whose location lies only outside Germany, the DACH region, Europe or EMEA are skipped early as well; locations that are empty or only say "Remote" are kept (#172). Further places, such as a nearby city across the border, go into the repository variable `KLARFLUX_BOARD_LOCATION_TERMS`, separated by commas.

A remote job board is added with the type `portal` and an address that names board and country, such as `himalayas:DE` (#169, spike 0006). Each run searches it once per approved role name (step 16) for remote postings open to that country, newest first, up to `KLARFLUX_REMOTE_BOARD_MAX_PAGES` pages of 20 per name (repository variable, default 2). The employer is the company the posting names; the shortlist links to the posting on the board, as the board's terms require. Optional: create a free API key at himalayas.app and store it as the GitHub secret `KLARFLUX_HIMALAYAS_API_KEY` for higher request limits.

Presence by drive time (#276, ADR-0034): create a free account at account.heigit.org, create an openrouteservice API key (standard plan) and store it as the GitHub secret `KLARFLUX_ORS_API_KEY`. Then fill the column `drive_minutes` of the active `presence` no-go in the tab `no_gos` with the longest acceptable drive time in minutes; the first place of its `values` is the home place. Each run looks up up to 100 new places (`KLARFLUX_DRIVE_TIME_MAX_LOOKUPS`) and stores them in the tab `drive_times`.

Role fit reads the text of a remote job board posting through the same API, also in a later run (#174). Postings classified as "unsure" without their text can be checked once more: set the repository variable `KLARFLUX_ROLE_FIT_RECHECK_BEFORE` to a date, such as `2026-12-01`; from that day on, postings of remote job boards whose latest role fit is "unsure" and older than that date are classified again with text, before the new postings and within the limits per run. Each posting is rechecked at most once per date; the run summary counts rechecked postings.

## 15. Application skill

The application skill drafts cover letter and CV in a dialogue (ADR-0025, #135). It runs in the candidate's own agent session, not in the daily run.

1. **Folders:** create a folder for applications and a folder for applications you have actually sent; put sent cover letters and CVs there. The skill learns tone from them and copies the most recent one as template, so that photo, signature and layout carry over.
2. **Configuration:** copy `application.example.toml` to `application.local.toml` (git-ignored) and fill in your name, the address of your experience inventory and of both folders. Optionally add `standard_attachments_folder`: a folder with your reference letters and certificates, each converted to A4 once, plus one combined file, so that every application bundle is put together without resizing.
3. **Use:** ask Claude to draft an application for a posting. The skill asks for what is missing, asks you to confirm the core requirements of the role, lets a writer agent draft and a recruiter agent review before you see anything (ADR-0031), and checks the documents with `python -m klarflux.application_check`, including whether the CV can be read by machines and covers every must-have of the posting (#139). It never sends anything.

## 16. Role names and alert suggestions

The candidate confirms role names in the chat; Claude appends them to the role name inbox, and each run takes new entries over into the tab `role_names` (#143). When the candidate decides to apply to a posting, the run matches it to a known role name or proposes a new one; approved names become alert suggestions.

1. **Inbox:** Claude creates the Google Doc *Klarflux – Rollennamen* in the Klarflux folder; it may start with a comment line beginning with `#`.
2. **Sharing:** share the document with the service account as *Viewer*; the run never changes it.
3. **Secret:** store its ID as the GitHub secret `KLARFLUX_ROLE_NAME_INBOX_ID`.
4. **Locations:** store the locations for alert suggestions, separated by `;`, as the GitHub repository variable `KLARFLUX_ALERT_LOCATIONS` (*Settings → Secrets and variables → Actions → Variables*), for example `Germany; Remote EU`.
5. **Seed:** confirm the role names you already know in the chat, approved or rejected, before the first apply decision; without them nothing is judged.

The step stops at an estimated 0.10 EUR per run (`KLARFLUX_ROLE_NAME_MAX_COST_EUR`). The run summary shows entries taken over, postings judged and names proposed, never names or content.

## 17. Shortlist review and employer check

The candidate goes through the shortlist in the chat with the skill `review-shortlist`; the employer check runs once per employer and is kept in the employer check log (ADR-0028, #181). It runs in the candidate's own agent session, not in the daily run.

1. **Log:** Claude creates the Google Doc *Klarflux – Arbeitgebercheck* in the Klarflux folder at the first check; it may start with a comment line beginning with `#`. It is not shared with the service account; the run never reads it.
2. **Use:** ask Claude to go through the shortlist. Decisions you confirm are appended to the verdict inbox (section 13).

## 18. Recall probe

Every 14 days, a session runs the skill `recall-probe`: it searches the fixed places of the tab `recall_places` for open postings that fit, and each run then records whether Klarflux showed them and, if not, why (ADR-0035, #285). Scheduling is not part of the run: start the skill yourself, or let a scheduled Claude task start it.

1. **Places:** the run creates the tab `recall_places` empty. Enter the approved places, one per row (columns in `docs/architecture/sheet-contract.md`). The list stays in the sheet, never in the repository; every change needs your approval.
2. **Inbox:** Claude creates the Google Doc *Klarflux – Recall-Eingang* in the Klarflux folder; it may start with a comment line beginning with `#`.
3. **Sharing:** share the document with the service account as *Viewer*; the run never changes it.
4. **Secret:** store its ID (the part of the document's address between `/d/` and `/edit`) as the GitHub secret `KLARFLUX_RECALL_INBOX_ID`.

The run summary shows how many lines were taken over and how many were invalid, never their content. Results go to the tab `recall_probes`, measures to the tab `evaluations`.

The same inbox takes the weekly result of the skill `check-sorted-out` (#308): each run marks up to 20 rows of the tab `sorted_out` as this week's sample, a session checks them once a week and appends one line with the result; the run writes the measures to `evaluations`. Start the skill yourself, or let a scheduled Claude task start it.

## What the script can and cannot do

The script's permissions are limited by its scopes, not only by its code: `gmail.readonly` allows reading mail but not deleting, moving, labelling or marking it as read; `drive.file` allows access only to files the script created itself. Alert messages therefore stay unchanged in the mailbox; only the copies in the alert buffer are deleted after three days.

## Updating the script

When files in `apps-script/src/` change, paste them into the editor again (or run `clasp push`).

## Troubleshooting

Look up the error type from the run summary or the run log. The run ID (`gh-<number>-<attempt>`) identifies the workflow run whose log shows the failing step.

| Error type | Status | Likely cause | Where to look |
| --- | --- | --- | --- |
| `config-missing` | failed | The secret `KLARFLUX_BUFFER_FOLDER_ID` or `KLARFLUX_SHEET_ID` is not set. | Step 8 and step 10 |
| `httperror-403` | failed | The service account may not read the alert buffer or edit the sheet, or an API is not enabled. | Steps 2, 7 and 10 |
| `httperror-404` | failed | A folder or sheet ID in the secrets does not match an existing folder or sheet, or it is not shared with the service account. | Steps 7, 8 and 10 |
| `httperror-429`, `httperror-500`, `httperror-503` | failed | Google limits or a temporary outage. | Start the run again later |
| `refresherror` | failed | The service account could not obtain an access token. | Steps 3 to 5 |
| `sheetcontracterror` | failed | A tab's header row differs from the [sheet contract](../architecture/sheet-contract.md) and the tab already holds data. | The header row of the tab named in the workflow log |
| `no-postings` | partial | An alert e-mail contained no recognisable postings, for example a changed LinkedIn layout. | Usually harmless once; if it repeats, the parser needs an update |
| `empty-body`, `invalid-record` | partial | A file in the alert buffer has no e-mail body or is not a valid export. | The export script (step 6) |
| `alert-id-missing` | partial | The job links of a LinkedIn alert e-mail carry no usable alert ID, or more than one; its postings are stored, but not linked to an alert (#195). | Usually harmless once; if it repeats, LinkedIn changed its links and the parser needs an update |
| `invalid-posting` | partial | A posting in an alert has a field that fails validation. | The parser |
| `role-profile-unreadable` | partial | The target picture document cannot be read. | Step 12.4: sharing and secret |
| `role-fit-model-error-401` | partial | The Anthropic API key is missing, wrong or revoked. | Step 12.3 |
| `health-nothing-found` | partial | A scheduled run found no posting at all: no alert e-mail reached the buffer and no collecting source delivered (#308). | The export script (step 6) and the alert buffer (step 7) |
| `health-role-fit-nothing-classified` | partial | New postings with text passed the filters, but role fit classified none and reported no error, for example because the role profile or the API key is not configured (see the notice) (#308). | Step 12 |
| `health-role-fit-without-text` | partial | Role fit judged postings without a posting text. A posting without text belongs in the title triage, never to the AI (#331); look for a caller that passes postings without text. | Step 12 |
| `health-must-have-skipped`, `health-must-have-nothing-checked` | partial | The must-have check did not run in a scheduled run (start date, no-gos or model missing; see the notice), or it checked none of the postings due (#308). Postings with a no-go can then reach the shortlist. | Step 12: `KLARFLUX_MUST_HAVE_SINCE` and tab `no_gos` |
| `health-alert-texts-sees-no-alert-postings`, `health-alert-texts-nothing-looked-up` | partial | The alert text lookup (#216) sees no alert posting although today's alerts held some, or it looked up none of its due postings without a reason (#308, as in #299). | A code defect: open an issue |
| `budget-cap-reached` | partial | The AI cost of the runs this calendar month has reached `KLARFLUX_MONTHLY_BUDGET_EUR` (default 15 EUR); the AI steps made no model call, everything else ran. | Wait for the next month, or check the tab `runs` for unexpected costs and raise the variable on purpose |
| `role-fit-model-error-400` | partial | Often: the prepaid credit is used up. | Step 12.2: credit and limit |
| `role-fit-model-error-429`, `role-fit-model-error-529` | partial | Rate limit or temporary overload; the postings are classified in a later run. | Usually nothing to do |
| `role-fit-model-error`, other statuses | partial | The AI model could not be called; the postings are classified in a later run. | Steps 12.1 to 12.3 |
| `work-model-model-error-*`, `role-names-model-error-*`, `must-have-model-error-*` | partial | The same causes as for `role-fit-model-error-*`, in the work model, role name or must-have step (#200). | As for `role-fit-model-error-*` |
| `role-fit-unwritable`, `work-model-unwritable`, `role-names-unwritable`, `must-have-unwritable` | partial | Results could not be written to the sheet; the AI cost is recorded and the postings are assessed again in a later run (#200). | Usually a temporary Google error; if it recurs, check the sheet's tab |
| `verdict-inbox-unreadable` | partial | The verdict inbox cannot be read. | Step 13: sharing and secret |
| `source-inbox-unreadable` | partial | The source inbox cannot be read. | Step 14: sharing and secret |
| `sitemap-blocked` | partial | A career sitemap is disallowed by the site's robots.txt, or the robots.txt could not be read. | Check the address; if the site disallows access, set the source to `paused` |
| `sitemap-unreadable` | partial | A career sitemap could not be fetched or parsed, or it redirects to another host or to http; the next run tries again. | Check the address in the source register |
| `portal-unreadable` | partial | A remote job board could not be searched; the next run tries again. | Recurs: check the API key or the board's status |
| `portal-unsupported` | partial | A `portal` source names an unknown board or country. | Check the address, such as `himalayas:DE` |
| `posting-page-unreadable` | partial | Some posting pages could not be fetched or had no title; the next run tries again. | Recurs: the site layout may have changed |
| `role-fit-invalid-answer` | partial | The model's answer for a posting did not validate; the posting is stored as *unsure*. | Usually harmless; if frequent, the prompt needs an update |
| `role-fit-invalid-truncated`, `-no-list`, `-json`, `-partial`; the same for `work-model-`, `role-names-` and `must-have-` | partial | Why a batch had invalid answers, counted per batch (#176, #225): the answer hit the token limit, held no JSON list, the list did not parse, or postings were missing from it. | Recurs: look at the kind; *truncated* means batches are too large |

The run summary also lists what is missing or limited, for example a role profile that is not configured or a classification limit that was reached. A repository variable that holds no valid number, such as a cost cap, is named there once; its default is used (#225).

If the run fails in the step *Authenticate via Workload Identity Federation*, no summary is written: check the secrets `KLARFLUX_WIF_PROVIDER` and `KLARFLUX_SERVICE_ACCOUNT` and steps 4 and 5.
