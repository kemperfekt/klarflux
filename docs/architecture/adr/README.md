# Architecture Decision Records

- **Purpose:** Index of the architecture decision records and how to write one.
- **Status:** Current
- **Date:** 2026-12-16 (last change)

We record significant decisions using a short form of [MADR](https://adr.github.io/madr/). Each record states the context, the decision, and its consequences. Records are immutable in content once accepted; a changed decision gets a new record that supersedes the old one. When a referenced document moves, only paths and links in a record are corrected.

The records moved from `docs/adr/` to `docs/architecture/adr/` on 2026-12-18 (#319); paths inside them were corrected in #323.

New records: copy [`template.md`](template.md), use the next free number, and submit it in the pull request that implements the decision.

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-google-sheets-as-user-interface.md) | Google Sheets as user interface | Accepted |
| [0003](0003-experience-inventory-as-source-of-truth.md) | Experience inventory sheet as source of truth | Accepted |
| [0004](0004-separate-retrieval-from-ai-assessment.md) | Separate deterministic retrieval from AI assessment | Accepted |
| [0005](0005-github-actions-as-runtime.md) | GitHub Actions as runtime | Accepted; trigger of the runs superseded by ADR-0026, now ADR-0037 |
| [0006](0006-private-repository-until-public-readiness.md) | Private repository until public-readiness review | Superseded by ADR-0029 |
| [0007](0007-pay-per-use-llm-api-with-budget-cap.md) | Pay-per-use LLM API with budget cap | Accepted |
| [0008](0008-human-approval-for-decisions.md) | Human approval for decisions | Accepted |
| [0009](0009-github-issues-as-backlog.md) | GitHub Issues and Projects as backlog | Accepted |
| [0010](0010-english-as-project-language.md) | English as project language | Accepted |
| [0011](0011-privacy-by-design.md) | Privacy by design | Accepted |
| [0012](0012-mvp-starts-with-retrieval.md) | MVP starts with retrieval | Accepted |
| [0013](0013-three-stage-qualification.md) | Three-stage qualification | Accepted; keyword-only method superseded by ADR-0020 |
| [0014](0014-employer-litmus-test.md) | Employer litmus test in coarse qualification | Superseded by ADR-0027, then ADR-0028 |
| [0015](0015-technology-choice.md) | Technology choice | Accepted |
| [0016](0016-data-protection-assessment-for-personal-use.md) | Data protection assessment for personal use | Accepted |
| [0017](0017-access-to-job-alerts-and-google-storage.md) | Access to job alerts and Google storage | Accepted |
| [0018](0018-domain-model.md) | Domain model | Accepted |
| [0019](0019-aggregators-and-origins.md) | Aggregators and origins | Accepted |
| [0020](0020-role-fit-from-drivers.md) | Role fit from the candidate's drivers | Accepted; leniency and judgement against the role profile alone superseded by ADR-0033 |
| [0021](0021-ai-model-access.md) | AI model access | Accepted; provisional provider choice superseded by ADR-0022 |
| [0022](0022-anthropic-api-for-role-fit.md) | Anthropic API for role fit | Accepted |
| [0023](0023-first-full-text-source.md) | Employer career sitemaps as the first full-text source | Accepted |
| [0024](0024-source-types-and-ai-discovery.md) | Source types, AI discovery and early selection | Accepted |
| [0025](0025-application-documents-via-agent-skill.md) | Application documents via an agent skill | Accepted; letter structure and single-session drafting superseded by ADR-0031 |
| [0026](0026-daily-run-started-by-alert-export.md) | Daily run started by the alert export | Superseded by ADR-0037 |
| [0027](0027-employer-check-at-apply-decision.md) | Employer check at the apply decision | Superseded by ADR-0028 |
| [0028](0028-employer-check-while-reviewing-the-shortlist.md) | Employer check while reviewing the shortlist | Accepted |
| [0029](0029-repository-made-public-after-readiness-review.md) | Repository made public after readiness review | Accepted |
| [0030](0030-application-status-in-the-klarflux-sheet.md) | Application status in the Klarflux sheet | Accepted |
| [0031](0031-writer-agent-and-recruiter-review.md) | Writer agent and recruiter review for application documents | Accepted |
| [0032](0032-must-have-check-against-approved-no-gos.md) | Must-have check against approved no-gos | Accepted |
| [0033](0033-role-fit-judges-ability.md) | Role fit judges ability as well as wish | Accepted |
| [0034](0034-drive-time-with-openrouteservice.md) | Presence by drive time with openrouteservice | Accepted |
| [0035](0035-field-evaluation-of-ai-touchpoints.md) | Field evaluation of every AI touchpoint every 14 days | Accepted |
| [0036](0036-candidate-run-editor-step-with-chatgpt.md) | Candidate-run editor step with ChatGPT for application documents | Proposed |
| [0037](0037-three-runs-a-day.md) | Three runs a day | Accepted |
