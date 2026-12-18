# ADR-0035: Field evaluation of every AI touchpoint every 14 days

- **Status:** Accepted (by the owner on 2026-12-14)
- **Date:** 2026-12-14

## Context

AI judges postings at several places, inside Klarflux and outside it. Today, their quality is checked in two ways only:

- **The offline evaluation** (CONTRIBUTING.md, *Evaluation*; quality goal Q1) runs the model steps against synthetic evaluation sets whenever a prompt or model setting changes. It protects against regressions. It cannot tell whether a step helps with real postings, and it does not reach AI outside Klarflux.
- **Ad hoc analyses** answer a concrete worry, such as the recall audit of 2026-12-12 or the comparison of keyword and natural-language LinkedIn alerts of 2026-12-14. Each analysis defines its own measures, so results cannot be compared over time, and nobody looks again once the worry has passed.

The comparison of 2026-12-14 showed what a regular measure would have answered earlier. The natural-language alerts deliver more postings per day than the keyword alerts, with a far higher share of AI and remote roles, and the candidate keeps the same share of them (7 % against 8 % of the postings he judged). The perceived drought had other causes: the backlog of the first runs was used up. The same analysis also showed that LinkedIn ignores location and remote constraints written into the alert text, and that some alerts deliver almost nothing relevant. This is a field result that no synthetic set can produce.

The places where AI acts (AI touchpoints) are:

| ID | Touchpoint | Kind | Decided in |
| --- | --- | --- | --- |
| T1 | Search behind the LinkedIn alerts | External AI, a black box | ADR-0017, ADR-0026 |
| T2 | Role fit, including the recheck with an alert posting's text | Klarflux, model | ADR-0020, ADR-0033, #216 |
| T3 | Must-have check | Klarflux, model | ADR-0032 |
| T4 | Work model of postings to apply to | Klarflux, model | #128, H11 |
| T5 | Role name matching and discovery | Klarflux, model | #143, H12 |
| T6 | Recommendation and employer check during the shortlist review | Claude in the chat | ADR-0028 |
| T7 | Application documents (writer agent and recruiter review) | Claude in the chat | ADR-0031 |

The keyword search behind the BA alerts involves no AI. It serves as the non-AI baseline for T1. The location and keyword filters are deterministic. They are not touchpoints, but their overrides are counted, because they also decide what the candidate never sees.

The owner wants a consistent evaluation of all touchpoints that can serve as the reference for evaluations in this project.

## Decision

### 1. Two layers

The **offline evaluation** stays as it is: synthetic, run for every change to a prompt or model setting, a gate for merging. A **field evaluation** is added: it uses real data, runs every 14 days, and serves as a signal for the owner. It never blocks a merge or a run.

### 2. The candidate's verdicts are the reference

A posting is **judged** when it has a verdict. A judged posting is **relevant** when its latest verdict is *keep* or when it carries a decision (*apply*, *apply with question*, *ask first*, *read first*). Rates are always computed over judged postings only and always reported together with their count *n*. A rate with *n* below 20 is reported as *too few*, not as a number (P9: no conclusion from noise).

What the candidate never sees cannot be judged. Postings that a touchpoint sorted out are therefore measured in two ways: by the overrides the candidate makes (a *keep* on a sorted-out posting) and by the recall probe in section 4.

### 3. One fixed set of measures per touchpoint

| Touchpoint | Measures |
| --- | --- |
| T1 alerts, per alert and per source | postings per day; share passing role fit; share relevant of judged; unique share (postings no other alert or source delivered); share sorted out by location |
| T2 role fit | share relevant of judged, per result (*fits*, *unsure*) and per basis (text, title only); overrides on *does not fit* |
| T3 must-have | overrides on *conflict*; share *unclear*; share relevant of postings without conflict |
| T4 work model | agreement of the work model rating with the candidate's role level and later decisions |
| T5 role names | share of proposed names the candidate approves |
| T6 review recommendation | share of recommendations the candidate confirms |
| T7 application documents | review rounds until the candidate approves a draft; share of drafts that are sent |
| All | AI cost per relevant posting |

T6 and T7 need their inputs recorded in a structured form (the recommendation per card, the rounds per application). Until a story adds that, they are reported as *not measured*, not left out.

### 4. Recall probe

Every period, a session searches a fixed list of external places for open postings that fit the role profile and the no-gos: for example, the job boards for forward-deployed roles, remote boards with German postings, and the BA job search. It then checks whether Klarflux has each posting. A miss is assigned to one cause: *source missing*, *alert did not deliver*, *sorted out by role fit*, *sorted out by must-have*, or *sorted out by location*. Finding fitting postings is judgement and is done by the session. Counting and assigning causes against the sheet is a procedure (P4). The list of places is kept in the private sheet and changes only with the owner's agreement, so that periods stay comparable.

### 5. Challengers

Every touchpoint can run a **challenger** next to the current setup (the **champion**) on the same input and in the same period, and both are measured against the same verdicts:

- **T1:** a parallel alert with a different text, such as a keyword alert next to a natural-language alert. The owner creates and deletes alerts himself (P1, ADR-0008).
- **T2 to T5:** a second model or prompt on a sample of judged postings, in shadow mode. Its answers never change the shortlist.

A challenger with **another provider** (for example ChatGPT, H6) runs on the synthetic evaluation sets first. With real postings, it would also send the role profile to a second processor. That needs the owner's approval, an API key as a secret and an entry in the data protection assessment (ADR-0016) first. This ADR does not give that approval.

### 6. Procedure in code, interpretation by people

Computing the measures is a procedure (P4). A scheduled job runs every 14 days, reads the sheet, and appends its results to a new tab `evaluations` in long form, one row per measure:

`evaluated_on, period_start, period_end, final, touchpoint, arm, subject, metric, value, n, signal`

- **Periods.** A period covers the postings found in 14 days. Verdicts lag, so each evaluation writes the period that has just ended as provisional (`final` false) and computes the period before it again as final.
- **Subjects** are identifiers only, such as an alert ID or `all`. Labels, titles and employers stay in their own tabs. The CI log shows counts only (P8).
- **Metric names** are snake case with their unit, such as `relevant_ratio`, `postings_per_day` and `cost_eur`. Each row can then be exposed unchanged as an OpenMetrics gauge, for example `klarflux_eval_relevant_ratio{touchpoint="T1",arm="champion",subject="…"}`. The owner plans a Prometheus and Grafana setup that collects KPIs from all his apps, including Klarflux. Prometheus collects by scraping a long-running endpoint, and Klarflux has none, so the evaluation job will push its rows to a Prometheus Pushgateway, or an exporter in the owner's monitoring setup will read the tab. Which of the two is decided when that setup runs. Either way, the sheet remains the store and the monitoring system only receives numbers and identifiers, never content.

Interpretation is judgement. After each evaluation, a session gives the owner a short summary in German with signals and proposals. Every change that follows, such as a rewritten alert, a new prompt or a new source, needs the owner's approval (ADR-0008).

### 7. Signals

A signal marks a row for attention. It does not trigger an action by itself. The first rules are listed below. The owner changes them, and every change is recorded in this ADR's successor or in the sheet contract.

| Signal | Rule |
| --- | --- |
| `weak_alert` | An alert's share relevant is below 5 % at *n* ≥ 30 in two final periods in a row |
| `redundant_alert` | An alert's unique share is below 10 % in a final period |
| `override` | Any *keep* on a posting that role fit, the must-have check or the location filter sorted out |
| `blind_spot` | The share *unclear* of the must-have check is above 50 % |
| `miss` | The recall probe finds a fitting posting that Klarflux sorted out |
| `challenger_ahead` | A challenger's share relevant exceeds the champion's by 5 points at *n* ≥ 30 per arm |

## Alternatives considered

- **Keep ad hoc analyses.** Each answer is good for its moment, but the measures differ from one analysis to the next, there is no trend, and a slowly degrading touchpoint goes unnoticed.
- **Extend the synthetic evaluation sets only.** These protect against regressions, but they cannot show how the setup performs on today's real postings, and they cannot reach LinkedIn's search at all.
- **Evaluate in every daily run.** There are too few verdicts per day to compute stable rates, and it would add a step and cost to the run that has to be green every day.
- **An external evaluation platform** (for example a hosted LLM evaluation service). This would be a new service with an account, and real postings and the role profile would leave the existing processors (P3, P8, ADR-0016). The sheet, a scheduled workflow and the existing evaluation tool cover the need.
- **A monitoring system as the primary store.** Prometheus and similar systems expect a long-running service to collect from. Klarflux runs as a batch job in GitHub Actions (ADR-0005). The sheet stays the store, and a monitoring system can later read from it through an exporter.

## Consequences

- Questions like "did the alert change make things worse?" get an answer from the last evaluation instead of a new analysis, and challengers make such changes testable before they replace the champion.
- New tab `evaluations` in the sheet contract, a new tool for the measures, and a scheduled workflow every 14 days. The recall probe and the summary become a step in an agent skill.
- Follow-up stories, each refined just in time: (1) the measures for T1 to T5 and the tab; (2) the recall probe; (3) a structured record of review recommendations (T6) and review rounds (T7); (4) the connection to the owner's Prometheus and Grafana setup (Pushgateway or exporter), once it runs; (5) a challenger with another provider, only after the owner's approval.
- Quality goal Q1 gains a field part once story 1 is built. Until then it is listed as a gap.
- Hypotheses: H16 (14 days give enough verdicts per touchpoint), H17 (natural-language alerts find relevant postings at least as well as keyword alerts); H6 is tested by the challenger with another provider.
- Related principles: P1, P2, P4, P5, P8, P9; ADR-0005, ADR-0008, ADR-0016, ADR-0017, ADR-0020, ADR-0028, ADR-0031, ADR-0032, ADR-0033.
