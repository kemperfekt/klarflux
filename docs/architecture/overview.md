# Architecture overview

- **Purpose:** One-page overview of how Klarflux is built, following arc42 (light): context, building blocks, runtime of the daily run, deployment and cross-cutting concepts. Details and reasons are linked, not repeated.
- **Status:** Current
- **Date:** 2026-12-18 (last change)

Goals, scope and quality requirements are in the [vision](../product/vision.md), the [principles](../product/principles.md) and the [quality goals](../development/quality.md); decisions and their reasons are in the [ADRs](adr/README.md).

## 1. Context

Klarflux finds job postings, judges them against the candidate's search profile and keeps every decision with the candidate (P1, ADR-0008). It runs no service of its own: it uses existing components (P3).

| Neighbour | Exchange | Reference |
| --- | --- | --- |
| Candidate | Reads the shortlist, reviews postings and drafts applications in the chat with Claude; writes decisions into the inboxes | [Onboarding](../development/onboarding.md) |
| Gmail and the alert export (Apps Script) | Job alert e-mails are exported into a Drive folder, the alert buffer; the export starts the daily run | ADR-0017, ADR-0037 |
| Google Drive, Sheets and Docs | Klarflux sheet as data store; role profile and inboxes as documents | ADR-0002, [sheet contract](sheet-contract.md) |
| Job sources | Career sitemaps, job boards of applicant tracking systems and remote boards, read in the daily run | ADR-0023, ADR-0024 |
| Anthropic API | AI judgement: must-have check, role fit, work model, role names | ADR-0022, ADR-0033 |
| OpenRouteService | Drive times for the location filter | ADR-0034 |
| GitHub | Code, backlog, runtime (Actions) and secrets | ADR-0005, ADR-0009 |

## 2. Building blocks

The Python package `klarflux` (`src/klarflux/`) is the only code base besides the export script in `apps-script/`.

| Block | Modules | Responsibility |
| --- | --- | --- |
| Entry point and run | `retrieve`, `run`, `run_steps`, `run_log`, `health`, `summary` | Start the run, execute the steps in order, write one row to the run log, judge step health, write the run summary |
| Retrieval | `alerts`, `sources/`, `retrieval`, `career_sitemap`, `ats_board`, `remote_board`, `fetching`, `copies`, `alert_lookup`, `alert_texts`, `posting_texts` | Read alert e-mails and sources, extract postings, keep only new ones, find missing posting texts (deterministic, P4) |
| Coarse qualification | `rules`, `exclusions`, `locations`, `drive_times`, `route_service`, `level`, `must_have*` | Keyword rules, no-gos, location and level filters, must-have check |
| AI judgement | `ai`, `role_fit`, `work_model`, `role_names`, `answer_array`, `batching`, `invalid_batch`, `budget`, `sanitize` | Model calls in batches, validated answers, monthly budget cap, third-party text cleaned before storage |
| Shortlist and feedback | `shortlist`, `selection`, `title_triage`, `title_shadow`, `shortlist_step`, `verdicts`, `source_inbox`, `source_status`, `sorted_out_sample`, `recall_*`, `application_check` | Ranked shortlist, title triage, the candidate's verdicts, sources, recall probe and samples |
| Storage | `storage`, `sheets`, `google_drive`, `models` | One storage interface; Pydantic models mirror the tabs of the [sheet contract](sheet-contract.md) |
| Cross-cutting | `settings`, `logging`, `evaluation` | Configuration from the environment, content-free logging, evaluation gate for the AI steps |

The chat side is not code in the package: Claude sessions use the skills in `.claude/skills/` (review the shortlist, draft an application, recall probe, sorted-out sample).

## 3. Runtime: the daily run

1. The alert export starts the workflow *Retrieve postings* three times a day (ADR-0037).
2. **Intake:** approved sources are taken over from the source inbox.
3. **Collect:** career sitemaps and job boards are read.
4. **Retrieve:** postings from the alert buffer and the collected postings are deduplicated against the sheet; new postings pass the keyword rules.
5. **Assess and texts:** in the order of the step list in `run_steps.STEPS`, the run computes drive times, looks up missing posting texts, checks must-haves, judges role fit, takes over verdicts, assesses work models and role names, and takes over recall results. The AI steps share the month's remaining budget.
6. **Final:** the shortlist is rewritten, strictly ranked, and the source status is updated.
7. **Health and log:** each step with a health rule compares what it delivered with what its inputs make expectable; findings make the run `partial`. One row goes to the tab `runs`, and a summary to the run page.

How the session checks the result each day is in the [runbook](../operations/runbook.md).

## 4. Deployment

| Part | Where it runs | Reference |
| --- | --- | --- |
| Daily run | GitHub Actions, workflow `retrieve-postings.yml`, authenticated to Google via Workload Identity Federation (no key) | ADR-0005, ADR-0017, [Google setup](../operations/setup-google.md) |
| Alert export | Apps Script in the candidate's Google account | [Google setup](../operations/setup-google.md), step 6 |
| Data | Klarflux sheet and documents in the candidate's Drive folder | ADR-0002, ADR-0030 |
| Checks | GitHub Actions, workflow `ci.yml`: lint, type check, tests, commit hygiene, secret and data scan | [CONTRIBUTING](../../CONTRIBUTING.md) |

## 5. Cross-cutting concepts

- **Privacy:** no personal data in the repository, no content in logs (ADR-0011, P8, [threat model](threat-model.md)).
- **Human decides:** the system sends nothing and changes no rule without approval (ADR-0008).
- **Deterministic where possible:** procedures are code, prompts judge only (ADR-0004, P4).
- **Cost:** pay per use with a monthly cap (ADR-0007, P7).
- **Domain model and terms:** ADR-0018 and the [glossary](../product/glossary.md).
- **Quality:** [quality goals](../development/quality.md) and the evaluation set for prompts.
