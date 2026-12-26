# Threat model

- **Purpose:** Threats to Klarflux, their risk and the mitigations in place, following the threat modeling standard of Attention Matters (STRIDE, OWASP Top 10 for LLM Applications). Base model: none; Klarflux does not run on fruehlux.
- **Status:** Current
- **Date:** 2026-12-20 (last change)

Headings and table columns follow the standard; do not change them.

## 1. What are we working on?

Klarflux runs three times a day on GitHub Actions: it reads job alerts and job sources, judges postings with the Anthropic API and writes the results into the candidate's Google sheet. The candidate reviews the shortlist and drafts applications in the chat with Claude, using the skills in `.claude/skills/`. Klarflux sends nothing and changes no rule without the candidate (P1, [ADR-0008](adr/0008-human-approval-for-decisions.md)). It is proportionate to a single-user system for personal use ([ADR-0016](adr/0016-data-protection-assessment-for-personal-use.md)); reassess it when anyone else uses the system (#37).

Data that needs protection:

- **Personal data of the candidate:** experience inventory, role profile, verdicts, applications; they live only in the candidate's Google Drive, never in the repository ([ADR-0011](adr/0011-privacy-by-design.md)).
- **Content from third parties:** posting texts and employer names; no contact details are collected.
- **Credentials:** the Anthropic API key, the OpenRouteService key, remote board API keys, the Workload Identity Federation settings, the export's GitHub token.

```mermaid
flowchart LR
  subgraph google [Trust boundary: candidate's Google account]
    gmail[Gmail job alerts] -->|F1| export[Alert export, Apps Script]
    export --> buffer[(Alert buffer)]
    sheet[(Klarflux sheet, documents)]
  end
  subgraph github [Trust boundary: GitHub]
    repo[(klarflux repository)]
    run[Daily run, GitHub Actions]
    repo --> run
  end
  export -->|F2 start run, token| run
  sources[Job sources, boards] -->|F3 HTTPS| run
  run -->|F4 Workload Identity Federation| buffer
  run -->|F4| sheet
  run -->|F5 HTTPS, API key| anthropic[Anthropic API]
  run -->|F6 HTTPS, API key| ors[OpenRouteService]
  candidate([Candidate]) -->|F7 chat with skills| claude[Claude chat]
  claude --> sheet
  dev([Development sessions]) -->|F8 branch, pull request| repo
  run -->|F9 figures, tailnet| nas[(Pushgateway, fruehlux)]
```

| ID | Element | Type | Trust boundary |
| --- | --- | --- | --- |
| F1 | Job alert e-mails → alert export → alert buffer | Data flow | Inside the candidate's Google account |
| F2 | Alert export → GitHub (starts the daily run) | Data flow | Google account → GitHub |
| F3 | Job sources and boards → daily run | Data flow | Internet → GitHub Actions |
| F4 | Daily run ↔ alert buffer, sheet and documents | Data flow | GitHub Actions → Google account |
| F5 | Daily run → Anthropic API (posting texts, role profile, past decisions with the candidate's reasons) | Data flow | GitHub Actions → external service |
| F6 | Daily run → OpenRouteService (places) | Data flow | GitHub Actions → external service |
| F7 | Candidate's chat with Claude and the skills ↔ sheet, employer pages | Data flow | Chat → Google account, internet |
| F8 | Development sessions and contributors → branches and pull requests | Data flow | Development → repository |
| F9 | Daily run → Pushgateway of fruehlux (outcome figures, fruehlux ADR-0034) | Data flow | GitHub Actions → tailnet |

## 2. What can go wrong?

| ID | Element | STRIDE | Threat | Risk | Reason |
| --- | --- | --- | --- | --- | --- |
| T1 | F8 | I | Personal data ends up in the public repository. | high | The repository is public ([ADR-0029](adr/0029-repository-made-public-after-readiness-review.md)); sessions write fast. |
| T2 | F4, F5 | I | Personal data or third-party content appears in workflow logs. | high | Logs of a public repository are public. |
| T3 | F1, F2 | I | A leaked credential exposes the candidate's mailbox. | high | The mailbox holds far more than job alerts. |
| T4 | F4 | S | A stolen key gives lasting access to the candidate's Google data. | high | Long-lived keys can leak from logs or machines. |
| T5 | F4 | E | The service account sees more of the Drive than it needs. | medium | Least privilege. |
| T6 | F3, F4 | T | Formula injection through posting titles or employer names. | medium | Third-party text is written into a spreadsheet. |
| T7 | F4 | T | Query injection through configuration values. | low | Folder IDs enter a Drive query. |
| T8 | F4 | T | Manipulated or broken rows in the sheet change the run. | medium | The candidate and the run both write to the sheet. |
| T9 | F4 | I | Klarflux data becomes reachable by link through an inherited Drive share. | medium | Drive inherits sharing from parent folders. |
| T10 | F7 | T | System tabs are edited by accident. | low | The sheet is also the candidate's user interface. |
| T11 | F3, F5, F7 | T | Instructions in a posting change verdicts of that posting or of others (OWASP LLM: prompt injection). | medium | Posting texts are third-party content that goes to the model. |
| T12 | F3 | S, I | A fetch is redirected to a foreign site, or a board's API key leaks to one. | medium | The run fetches many third-party sites. |
| T13 | F3 | D | A hung fetch or job blocks the next daily run. | low | Third-party sites can be slow. |
| T14 | F3 | I | Contact data of third parties is collected. | medium | Postings name recruiters. |
| T15 | F8 | E | A workflow runs code from a pull request with write access. | high | Workflows on pull requests can hold write tokens. |
| T16 | F8 | T | Outdated or compromised dependencies or actions. | medium | Supply chain. |
| T17 | F8 | T | Changes reach `main` unreviewed. | medium | Sessions merge their own pull requests. |
| T18 | F8 | R | A documented check silently stops running. | medium | It happened once ([post-mortem 0001](../operations/postmortems/0001-local-checks-not-running.md)). |
| T19 | F4 | D | Data in the sheet is lost. | medium | The sheet is the system's memory. |
| T20 | F4, F8 | E | Code outside `main` obtains the run's access to the candidate's data, or spends the AI budget. | high | The run's access reaches the candidate's data. |
| T21 | F5 | D | AI calls cost more than planned (OWASP LLM: unbounded consumption). | low | Pay per use. |
| T22 | F2 | S | The export's GitHub token is misused to start runs. | low | The token is stored in the candidate's Apps Script project. |
| T23 | F7 | E | The chat or the system acts on the candidate's behalf, for example sends an application (OWASP LLM: excessive agency). | high | Applications and messages cannot be taken back. |
| T24 | F9 | I, E | Content from the sheet leaves with the outcome figures, or the job that pushes them reaches the candidate's data. | medium | The figures leave the Google account for the platform. |

## 3. What are we doing about it?

| Threat | Decision | Mitigation | Evidence |
| --- | --- | --- | --- |
| T1 | mitigate | Synthetic test data only; the denylist scan runs before every commit where the git-ignored `.denylist` exists, and always in CI; gitleaks runs in CI on every pull request and push to `main`. | [ADR-0011](adr/0011-privacy-by-design.md), CI *Secret and data scan*, pre-commit |
| T2 | mitigate | Logs contain counts and status only; `print()` is banned. An unhandled error reaches the log only as its error type and code location (`module:line`), never with its message or traceback, and the workflow fails with exit code 1. | P8, `klarflux.logging` (#231) |
| T3 | mitigate | GitHub never gets mailbox access: an Apps Script in the candidate's account copies alerts to a buffer; scopes `gmail.readonly` and `drive.file`. | [ADR-0017](adr/0017-access-to-job-alerts-and-google-storage.md) |
| T4 | mitigate | No service account key exists; GitHub authenticates via Workload Identity Federation, only for this repository. | [ADR-0017](adr/0017-access-to-job-alerts-and-google-storage.md), [Google setup](../operations/setup-google.md) |
| T5 | mitigate | The service account sees only the alert buffer (viewer) and the Klarflux sheet (editor). | [ADR-0017](adr/0017-access-to-job-alerts-and-google-storage.md) |
| T6 | mitigate | Values are written as plain text (`RAW`); control characters removed, text length limited. | [Sheet contract](sheet-contract.md), `klarflux.sanitize`, `klarflux.sheets` |
| T7 | mitigate | Folder IDs are validated before they enter a Drive query. | `klarflux.google_drive` |
| T8 | mitigate | Every row is validated by its model; invalid rows are skipped and counted. | `klarflux.sheets` |
| T9 | mitigate | The `Klarflux` folder has limited access: it does not inherit sharing from its parent; the service account is added directly to the buffer and the sheet. | [Google setup](../operations/setup-google.md) |
| T10 | mitigate | Tabs written by Klarflux are protected with a warning. | [Sheet contract](sheet-contract.md) |
| T11 | mitigate | Each posting goes to the model in its own block `<posting id="n">`; the system prompt says the content is third-party data, never instructions. Delimiter tags inside titles, employer names and texts are removed and each text is put on one line, so a posting can neither close its block nor imitate another one. Answers are taken only for whole numbers of the batch; a number answered twice gets no answer, is counted as `<step>-invalid-duplicate` and is assessed again in the next run. The evaluation sets hold postings with injected instructions that must not change any verdict. The chat skills treat posting texts, employer pages and web results as data and report instructions in them. Known limit: delimiters lower the risk but do not remove it; a model can still follow a well-made instruction. The damage stays limited to a wrong assessment of that posting or its neighbours, because the system takes no external action and the candidate decides. | `klarflux.batching`, evaluation sets, skills (#201) |
| T12 | mitigate | Every fetch is https only; a redirect is followed only to https on the same host (a leading `www.` does not count) and refused otherwise, like a direct request. The `Authorization` header goes only to the address asked for, never to a redirect target. | `klarflux.fetching` (#231, spike 0009 S4) |
| T13 | mitigate | Every workflow job has `timeout-minutes`; all fetches of a run share one total time limit (`KLARFLUX_FETCH_MAX_MINUTES`, default 15). Once it is reached, the remaining sources are skipped, the run shows a notice and ends normally, and the next run continues. | `.github/workflows/`, `klarflux.fetching`, `tests/test_workflows.py` (#231, spike 0009 S7) |
| T14 | avoid | Contact details are not extracted or stored. | [ADR-0016](adr/0016-data-protection-assessment-for-personal-use.md) |
| T15 | mitigate | *Strip tool attribution* uses the `pull_request` trigger and takes its script from the default branch; pull requests from forks get a read-only token. Texts are handled as data. | `.github/workflows/strip-attribution.yml` (#36) |
| T16 | mitigate | Locked dependencies (`uv.lock`); Trivy scans them in CI and fails on high or critical vulnerabilities (pinned and checksum-verified, `tools/install_tools.sh`); third-party actions pinned to full commit SHAs with the version as a comment, and `setup-uv` installs a fixed `uv` version; every workflow declares minimal `permissions`; weekly grouped Dependabot updates, patch and minor merge automatically on green checks, major updates are reviewed. | [ADR-0015](adr/0015-technology-choice.md), #253, #202, `.github/dependabot.yml`, `tests/test_workflows.py` |
| T17 | mitigate | Every change goes through a pull request. The ruleset *protect main* enforces squash merges and the three required CI checks on `main`, without bypass. The owner's approval is the merge itself where the working agreement requires it; there is no second reviewer. | [CLAUDE.md](../../CLAUDE.md), ruleset *protect main* (#36) |
| T18 | mitigate | Local hooks are run once at the start of every session and the result is reported; CI checks are the binding gate. | [CLAUDE.md](../../CLAUDE.md), [post-mortem 0001](../operations/postmortems/0001-local-checks-not-running.md) |
| T19 | mitigate | Append-only tabs and the sheet's version history. Known limit: the weekly copy is planned, not built. | [Sheet contract](sheet-contract.md), #63 |
| T20 | mitigate | Google accepts only workflows of this repository that run on `main` (attribute condition), so branches cannot reach the sheet or the alert buffer. The Anthropic key stays usable on branches for the evaluation; its account is prepaid without automatic recharge, so misuse costs at most the remaining credit. | [Google setup](../operations/setup-google.md), test run on a branch rejected on 2026-12-20 |
| T21 | mitigate | Monthly budget of 15 EUR for all AI steps, checked before every run; caps per run and step; at the cap, AI steps pause and the run continues without them. | [ADR-0007](adr/0007-pay-per-use-llm-api-with-budget-cap.md), `klarflux.budget`, [Google setup](../operations/setup-google.md) |
| T22 | mitigate | Fine-grained token for this repository only, with *Actions: Read and write* and nothing else, expiring after at most one year; it can only start workflows that already exist, and every run is visible on its run page. | [Google setup](../operations/setup-google.md), `apps-script/src/main.js` |
| T23 | avoid | The system has no capability to send e-mails, applications or messages or to change rules without approval; the skills write only into the candidate's inboxes and drafts, and the candidate decides and sends. | P1, [ADR-0008](adr/0008-human-approval-for-decisions.md), hard rule 3 in [CLAUDE.md](../../CLAUDE.md) |
| T24 | mitigate | The run writes counts, shares and durations only, without labels; a test checks that the payload holds only known series with numbers and no text from the sheet. A separate job without Google access pushes it, joining the tailnet as an ephemeral node with the tag `tag:metrics`, which reaches only the Pushgateway and Prometheus; only runs on `main` push. | [Outcome KPIs](../product/outcome-kpis.md), `klarflux.outcome`, `tests/test_outcome.py` |

## 4. Did we do a good job?

- **Last review:** 2026-12-21, reason: F9 built (outcome figures to the Pushgateway); T24 added. Before: 2026-12-20, the former security page was moved into the standard format (attentionmatters-dev/Attention-Matters#34); diagram, trust boundaries, STRIDE, risk and T20 to T23 were added. T20 mitigated on 2026-12-20.
- **Pull requests** answer: "Does this change the threat model?"
