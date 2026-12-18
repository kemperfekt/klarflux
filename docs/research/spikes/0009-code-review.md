# Spike 0009: Architecture, code, security and workflow review

- **Purpose:** Research record: review of architecture, code, security and workflow.
- **Issue:** #198
- **Date:** 2026-12-03
- **Status:** Findings complete; recommendation below. Follow-up issues are created only after the candidate approves them.

## Question

Where does the code base deviate from the accepted architecture (ADRs, principles), where is technical debt building up, which security risks exist, and how well does the workflow from the shortlist onwards fit together for the candidate, before Klarflux grows further or is used by others (#150)?

## Approach

Three independent read-only reviews, by agents that had not written the code: architecture and code, security, and the workflow from the shortlist onwards (usability, information architecture, workflow logic). The main findings were verified against the code, the repository settings and the backlog before they were recorded here. No code was changed.

## Overall assessment

- **Code:** disciplined for its size. mypy strict and ruff pass, about 420 tests pass, logging goes through `log_event` only, model answers are validated in code and the sheet contract is enforced by a test. The weaknesses come from growth: each new step was added by copying the previous one.
- **Security:** well above average for a personal project; no finding of high severity. The remaining risks are hardening gaps.
- **Workflow:** up to the apply decision the flow is well built. Everything after "apply" lives outside Klarflux and does not flow back into the shortlist.

## Findings

Severity: high, medium, low. Effort: S, M, L.

### Workflow from the shortlist onwards

| # | Finding | Severity | Effort |
| --- | --- | --- | --- |
| W1 | Postings already applied to or asked about stay at the top of the shortlist: there is no state for sent, rejected or withdrawn (`shortlist.is_open`, #108). | high | M |
| W2 | Application status lives only in the private application pipeline, linked by hand; outcomes never reach Klarflux, so H11, #157 and #178 lack data. | high | M |
| W3 | Names and value sets differ: decision values, the candidate's own review skill, pipeline labels and the glossary term *Pipeline* do not match; the difference between `apply_with_question`, `ask_first` and `read_first` is not defined. | medium | S |
| W4 | `read_first` and `ask_first` lead nowhere: the posting is not shown again, and question and answer are not recorded (#131). | medium | M |
| W5 | Decisions reach the shortlist only with the next daily run; a second review on the same day shows decided postings again. | medium | S |
| W6 | Two review skills diverge: the candidate's own skill has the better phone card and reads the full text; the repository skill has the employer check log, per-decision writes and the full value set. | medium | M |
| W7 | The work model is assessed after the apply decision it should inform (same reasoning as ADR-0028 for the employer check; #156). | medium | M |
| W8 | Two application skills diverge: only the candidate's own skill has the pre-check (posting version, application route, form questions); only the repository skill has the code checklist, which needs a local Python run. | medium | M |
| W9 | Proposed role names are never shown for approval, so alert suggestions do not grow. | low | S |
| W10 | Vision, story map, MVP review and some issues (#85, #108, #154) still describe the old handover. | low | S |
| W11 | The repository review skill shows too much text per posting on a phone and asks several questions in a row. | medium | S |
| W12 | Postings found outside Klarflux have no key and stay invisible to status and learning (#87). | low | M |

### Architecture and code

| # | Finding | Severity | Effort |
| --- | --- | --- | --- |
| C1 | The run log guarantee is broken: only retrieval is inside the failure handler in `run_and_log`; a storage error in role fit, verdicts, source inbox or source status ends the run without a run log row and loses the recorded AI cost. | high | S |
| C2 | AI cost is recorded as zero when a write fails after model calls (work model, role names); model errors of all AI steps are labelled `role-fit-model-error-*`. | medium | S |
| C3 | The AI step scaffolding (answer parsing, text reading, batching with cost cap, model name) is copied three times; "latest result" is implemented twice with different rules. | medium | M |
| C4 | Each new step touches about six places in `retrieve.py`; the step results share a shape but no protocol. | medium | M |
| C5 | No per-run read cache: a minimal run reads 22 full tabs, `postings` nine times. | medium | S–M |
| C6 | The same pages and APIs are fetched several times per run (sources, role fit, work model, role names). | medium | M |
| C7 | About 25 `KLARFLUX_*` variables are parsed in nine modules, with inconsistent validation. | medium | M |
| C8 | The sheet migration model cannot drop columns, even in tabs rewritten every run. | medium | M |
| C9 | Dead fields and types: `priority` (no longer produced since role fit prompt version 4), `interval_days`, `full_text`, `career_page`, rule target `text`. | low | S |
| C10 | Hidden module-level state in `remote_board.py`; shared HTTP helpers live in `career_sitemap.py`. | low | S |
| C11 | E-mail alert sources bypass the source register: a paused alert source is still read. | low | S |
| C12 | The storage protocol leaks (`getattr` for diagnostics); in-memory and sheet storage already diverge. | low | S |
| C13 | Typing shortcuts; `requests` is used but not declared as a dependency. | low | S |
| C14 | Naming drift from the glossary (`Step`, `Level`, `SourceStatus` vs *source status*; portal terms missing). | low | S |
| C15 | Storage write failures are untested per step, which is why C1 went unnoticed; no coverage report. | low | S |
| C16 | `docs/architecture/sheet-contract.md` and the `sheets.py` docstring no longer match the code. | low | S |

### Security

| # | Finding | Severity | Effort |
| --- | --- | --- | --- |
| S1 | Secret scanning, push protection, Dependabot security updates and private vulnerability reporting were off. **Resolved on 2026-12-03:** all four enabled by the candidate. | medium | S |
| S2 | Third-party actions are pinned by mutable tag in jobs that hold OIDC tokens and secrets; `uv` is not pinned. | medium | S |
| S3 | Prompt injection: posting texts are inlined in batches without delimiters and the prompts do not mark them as untrusted, so one posting can change the verdicts of others in its batch. `docs/architecture/security.md` lists this as mitigated. | medium | S–M |
| S4 | Redirects skip the https-only and same-host checks, and the remote board API key is forwarded on redirects. | low | S |
| S5 | The XML entity guard can be bypassed with UTF-16; only the parser's built-in limit stops entity expansion. | low | S |
| S6 | Workload Identity Federation is bound to the repository only, not to the main branch or the two Google workflows. | low | S |
| S7 | No total time limit for fetches and no `timeout-minutes` on jobs; a hung run blocks the next one. | low | S |
| S8 | Unhandled exceptions are re-raised into public workflow logs, where a future error message could carry content. | low | S |
| S9 | The chat skills that read posting texts and web results have no rule to treat that content as data. | low | S |

Checked and adequately mitigated: script injection in workflows, token permissions, the ruleset, formula injection (`RAW` writes, `clean_text`), Drive query injection, validation of inbox lines, content-free logging, credentials (no service account key), robots.txt and fetch limits, HTML parsing, locked dependencies, and personal data in the history.

## Recommendation

1. **Fix now (small):** C1 with C2 and failure tests (C15); S3 together with S9; S2.
2. **Workflow increment (largest benefit for the candidate):** an ADR on where the application status lives, then one lifecycle story merging #108, #131 and #157 (W1, W2, W4); then one merged review skill for the phone (W3, W5, W6, W9, W11); then the pre-check in the application skill, merging #50 and #155 (W8).
3. **Enabler against technical debt:** a shared AI step module and step protocol (C3, C4), a central settings object (C7) and a per-run read cache (C5), before the next AI step or source is added.
4. **Small items, bundled:** S4 to S8, C9 to C14, C16, W10, and a `SECURITY.md` pointing to private vulnerability reporting (#36).
5. **Later:** W7, W12 and C6, C8 once the items above are done.

## Limits

The reviews were read-only and covered the repository, its settings as far as the API allowed, the candidate's own skills (structure only) and the structure of the private application pipeline. Actions permissions for forks, Dependabot alerts and the list of secrets could not be read through the session's proxy.
