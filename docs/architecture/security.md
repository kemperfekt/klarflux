# Security

- **Purpose:** Main threats to Klarflux and how they are mitigated.
- **Status:** Current
- **Date:** 2026-12-09 (last change)

Klarflux handles personal data of the candidate and content from third parties. This page lists the main threats and how they are mitigated. It is proportionate to a single-user system for personal use (ADR-0016); it does not claim to cover every case. The repository has been public since the readiness review of 2026-12-02 (ADR-0029); reassess this page when anyone else uses the system (#37).

## Threats and mitigations

| Threat | Mitigation | Where |
| --- | --- | --- |
| Personal data ends up in the public repository | Synthetic test data only; the denylist scan runs before every commit where the git-ignored `.denylist` exists, and always in CI; gitleaks runs in CI on every pull request and push to `main` | ADR-0011, CI *Secret and data scan*, pre-commit |
| Personal data in workflow logs | Logs contain counts and status only; `print()` is banned. An unhandled error reaches the log only as its error type and code location (`module:line`), never with its message or traceback, and the workflow fails with exit code 1 | P8, `klarflux.logging` (#231) |
| A leaked credential exposes the mailbox | GitHub never gets mailbox access: an Apps Script in the candidate's account copies alerts to a buffer; scopes `gmail.readonly` and `drive.file` | ADR-0017 |
| A stolen key gives lasting access to Google | No service account key exists; GitHub authenticates via Workload Identity Federation, only for this repository | ADR-0017, `docs/operations/setup-google.md` |
| The service account sees more than it needs | It sees only the alert buffer (viewer) and the Klarflux sheet (editor) | ADR-0017 |
| Formula injection through posting titles or employer names | Values are written as plain text (`RAW`); control characters removed, text length limited | Sheet contract, `klarflux.sanitize`, `klarflux.sheets` |
| Query injection through configuration | Folder IDs are validated before they enter a Drive query | `klarflux.google_drive` |
| Manipulated or broken rows in the sheet | Every row is validated by its model; invalid rows are skipped and counted | `klarflux.sheets` |
| Klarflux data becomes reachable by link through an inherited Drive share | The `Klarflux` folder has limited access: it does not inherit sharing from its parent; the service account is added directly to the buffer and the sheet | `docs/operations/setup-google.md` |
| Accidental edits of system tabs | Tabs written by Klarflux are protected with a warning | Sheet contract |
| Prompt injection through posting content | Each posting goes to the model in its own block `<posting id="n">`; the system prompt says the content is third-party data, never instructions. Delimiter tags inside titles, employer names and texts are removed and each text is put on one line, so a posting can neither close its block nor imitate another one. Answers are taken only for whole numbers of the batch; a number answered twice gets no answer, is counted as `<step>-invalid-duplicate` and is assessed again in the next run. The evaluation sets hold postings with injected instructions that must not change any verdict. The chat skills treat posting texts, employer pages and web results as data and report instructions in them. **Limits:** delimiters lower the risk but do not remove it; a model can still follow a well-made instruction. The damage stays limited to a wrong assessment of that posting or its neighbours, because the system takes no external action and the candidate decides. | `klarflux.batching`, evaluation sets, skills (#201) |
| A fetch is redirected to a foreign site, or the remote board API key leaks to one | Every fetch is https only; a redirect is followed only to https on the same host (a leading `www.` does not count) and refused otherwise, like a direct request. The `Authorization` header goes only to the address asked for, never to a redirect target | `klarflux.fetching` (#231, spike 0009 S4) |
| A hung fetch or job blocks the next daily run | Every workflow job has `timeout-minutes`; all fetches of a run share one total time limit (`KLARFLUX_FETCH_MAX_MINUTES`, default 15). Once it is reached, the remaining sources are skipped, the run shows a notice and ends normally, and the next run continues | `.github/workflows/`, `klarflux.fetching`, `tests/test_workflows.py` (#231, spike 0009 S7) |
| Third-party contact data is collected | Contact details are not extracted or stored | ADR-0016 |
| A workflow runs code from a pull request with write access | *Strip tool attribution* uses the `pull_request` trigger and takes its script from the default branch; pull requests from forks get a read-only token. Texts are handled as data. | `.github/workflows/strip-attribution.yml` (#36) |
| Supply chain: outdated or compromised dependencies | Locked dependencies (`uv.lock`); Trivy scans them in CI and fails on high or critical vulnerabilities (pinned and checksum-verified, `tools/install_tools.sh`); third-party actions pinned to full commit SHAs with the version as a comment, and `setup-uv` installs a fixed `uv` version; every workflow declares minimal `permissions`; weekly grouped Dependabot updates, patch and minor merge automatically on green checks, major updates are reviewed | ADR-0015, #253, #202, `.github/dependabot.yml`, `tests/test_workflows.py` |
| Changes reach `main` unreviewed | Every change goes through a pull request. The ruleset *protect main* enforces squash merges and the three required CI checks on `main`, without bypass. The owner's approval is the merge itself; there is no second reviewer. | CLAUDE.md, ruleset *protect main* (#36) |
| A documented check silently stops running | Local hooks are run once at the start of every session and the result is reported; CI checks are the binding gate | CLAUDE.md, [post-mortem 0001](../operations/postmortems/0001-local-checks-not-running.md) |
| Data loss in the sheet | Append-only tabs and the sheet's version history; weekly copy planned | Sheet contract, #63 |

## Reporting

Report vulnerabilities privately through GitHub's private vulnerability reporting, as described in [`SECURITY.md`](../../SECURITY.md).
