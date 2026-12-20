# Quality goals

- **Purpose:** Quality goals with measure, threshold and the check that enforces each.
- **Status:** Current
- **Date:** 2026-12-20 (last change)

The quality goals Klarflux is checked against, in priority order (#253, quality baseline of fruehlux ADR-0016). Each goal has a measure, a threshold and the check that enforces it. A goal without an automatic check is marked as a gap.

A pull request states which goals it affects (`Quality goals: none | <IDs> checked` in the pull request template).

| ID | Goal | Measure | Threshold | Check |
|----|------|---------|-----------|-------|
| Q1 | Completeness and precision of the qualification | Agreement of role fit, work model, role names and must-have with the synthetic evaluation sets | median agreement over three runs at least the floor measured on `main`; no lost fit, no false conflict, no missing answer | `tools/evaluate.py`, baseline `tests/fixtures/synthetic/eval_baseline.json` (CONTRIBUTING.md, *Evaluation*). **Gap:** started by hand. |
| Q2 | Privacy | Real personal data in the repository; content in CI logs | none | *Secret and data scan* (gitleaks, denylist) on every pull request; `print()` banned by ruff, logging only through `log_event` (P8); unhandled errors reach the log by type and location only (`klarflux.logging.guarded`, #231). **Gap:** content in logs is checked by review, not automatically. |
| Q3 | A daily run that can be repeated safely | A second run over the same input stores nothing twice and takes over no verdict twice | zero duplicates | Tests for storage, verdicts and sheet structure (`tests/test_storage.py`, `tests/test_verdicts.py`, `tests/test_sheets.py`); daily run status in the run log. |
| Q4 | Budget cap | AI cost per run and per month | per step: role fit 0.50 €, must-have 0.20 €, work model 0.10 €, role names 0.10 € per run; 15 € per calendar month in total | Cost caps in `src/klarflux/settings.py`, cost in the run log; monthly cap `KLARFLUX_MONTHLY_BUDGET_EUR` (default 15 €) across all AI steps, `klarflux.budget` (#23). |
| Q5 | Secure supply chain | Known high or critical vulnerabilities in locked dependencies; unpinned actions | none | Trivy in *Secret and data scan*; `tests/test_workflows.py` (SHA pins, fixed `uv` version, permissions, credentials, `timeout-minutes`). |
| Q6 | Nothing fitting is lost in operation | Share of postings in the weekly sample of `sorted_out` the candidate confirms as wrongly sorted out | at most 1 in 20 (5 %) | Weekly sample drawn by the run, judged with the skill *check-sorted-out* (#308); the share is a public figure (`docs/product/outcome-kpis.md`). |
| Q7 | The daily run happens | Run status of the daily run | a successful run every day | Run log; the platform alarms when a run is missing or failed (fruehlux ADR-0034). **Gap:** alarm to be built. |

## Standards

The goals follow the quality model of ISO/IEC 25010 and, for the AI steps, the performance evaluation of ISO/IEC 42001 (decided with the owner on 2026-12-20). This is an orientation, not a certification. Under the EU AI Act, Klarflux serves the candidate's own job search; this is likely outside the scope of the act (Art. 2(10), purely personal use). It would be high-risk only if employers used it to select candidates (Annex III).

| Goal | ISO/IEC 25010 | ISO/IEC 42001 |
| --- | --- | --- |
| Q1 Qualification | Functional suitability | Performance evaluation |
| Q2 Privacy | Security | Data for AI systems |
| Q3 Repeatable run | Reliability | – |
| Q4 Budget cap | Performance efficiency | – |
| Q5 Supply chain | Security | – |
| Q6 Nothing lost in operation | Functional correctness | Monitoring in operation |
| Q7 Daily run | Reliability (availability) | – |

## Development cost (D1)

The warning sign "a module grows beyond 300 lines" is checked by `tests/test_module_size.py`. Modules already beyond the limit are listed there as exceptions; each is a candidate for an enabler before the next story that touches it. A module that is split below the limit is taken off the list.
