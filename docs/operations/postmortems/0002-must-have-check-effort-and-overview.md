# Post-mortem 0002: Must-have check took far more effort than expected

- **Purpose:** Post-mortem: why the must-have check took far more effort than expected, and the actions taken.
- **Date:** 2026-12-07
- **Issues and pull requests:** #212, #213, #215, #217, #218–#230, #234, #235
- **Severity:** Process failure without data or security impact
- **Format:** blameless; contributing factors instead of a single root cause
- **Status:** Closed record

## Summary

During the shortlist review on 2026-12-07 nothing was broken. But card after card, the stumbling blocks already named the reason that ruled the posting out: hybrid work with a long commute, frequent travel, or deep expertise in an unfamiliar field. The candidate copied that reason into his verdict and dismissed the posting, over and over. Hence the idea: let the AI compare the posting text with the agreed exclusion criteria, so that such postings are dismissed or at least sorted as clear or unclear. That became the must-have check (#212). The feature itself shipped before noon, but it exposed duplicated code in every AI step, which led to six enabler pull requests and a fix the same afternoon. No plan gave an effort signal beforehand, one acceptance criterion was changed without the candidate's approval, and with several sessions in parallel the candidate lost track of which session was doing what.

## Timeline (CET)

| Time | Event |
| --- | --- |
| 12-06 14:48 | Story #212 written; travel clarified in two comments. |
| 12-07 morning | Shortlist review: the stumbling blocks on the cards already give the reason for dismissal; the candidate copies them by hand. A manual pre-filter shows 117 of 236 open postings could be dismissed from title, location and reason alone. |
| 10:33 | Bug #213: postings filtered by a keyword rule appear on the shortlist. |
| 10:36–10:38 | Candidate decides the four-stage pre-filter and approves ten no-gos. |
| 11:25 | PR #217 opened; its description lists a "deviation from AC 6". |
| 11:33–11:34 | PRs #214 and #217 merged. |
| 12:12–12:16 | PR #218: rules for small sessions and a size limit in the Definition of Ready. |
| 12:17–12:31 | Enabler #219/#220: one posting text reader per run. Finding: two AI steps read job board texts without the API key. |
| 12:31–12:41 | PR #222: development cost becomes a possible constraint in D1. |
| 12:32–13:59 | Enablers #223/#224, #225/#228, #226/#229/#230: shared batching, one model loop, split modules (662 and 617 lines). |
| 13:57–15:03 | PR #234: run log and AI cost kept when any step fails (#200). |
| 15:13 | PR #235 opened. |

## Impact

- About a working day of the candidate's attention instead of the expected short feature; the shortlist review stopped.
- AC 6 of #212 was changed without approval: older postings without a verdict are never checked. The change is in the PR description, not in a decision.
- The candidate lost the overview across parallel sessions.
- No data, cost or security impact. The refactoring found and fixed a real defect (#219).

## Contributing factors

1. **Copied code had been building up unnoticed.** Each AI step (work model, role fit, role names, must-have) was built in its own session, starting from the previous step. The text reader, batching, answer parsing and model loop existed in up to four copies; `retrieve.py` and `must_have.py` passed 600 lines. Adding a fifth AI step therefore touched many places, and every copy had to be understood first.
2. **No rule asked for refactoring or for watching code size.** The candidate assumed that regular refactoring was agreed. It was not: CLAUDE.md and the principles had no signal for development cost until #222, and the Definition of Ready had no size limit until #218.
3. **Planning did not use what was already known.** Spike 0009 (2026-12-03) had found the copied AI step scaffolding (C3, C4) and recommended a shared module *before the next AI step*. The must-have check was that next step, and its plan neither cited the finding nor measured the code it would touch, so the effort stayed invisible to the candidate.
4. **No rule asked for an effort signal.** "Explain before building" covered what, why and how, not size. Agents do not experience time, but they can measure size; nobody asked them to.
5. **A deviation was disclosed, not asked.** "Ask before deciding" existed, but the session treated a note in the PR description as enough. The PR was merged nine minutes after it was opened; the pre-merge statement covered CI only, not deviations.
6. **Too much work in progress.** Thirteen pull requests in about four hours, across several sessions. State lived partly in chats; there was no single place showing which session worked on which issue.
7. **The candidate's role drifted into relay work.** Most of the day went into reading implementation details, deciding implementation questions he had not designed and needed advice on, and copying prompts between chats. Sessions escalated technical choices instead of deciding them within the agreed guardrails, and handovers depended on the candidate carrying text from one chat to the next. The value of his role lies in outcomes, priorities, guardrails and acceptance, which got the least time.
8. **Architecture review was a one-off, not a cadence.** Spike 0009 was a thorough review, but there was no rule that its recommended order feeds the backlog sequence, and no agreed point for the next review.

## What went well

- Noticing repetitive manual work during the review turned into a measured case (117 of 236) and clear decisions within minutes.
- The must-have check runs in shadow mode first, so the change had no effect on the shortlist.
- Each enabler had its own issue, acceptance criteria and green CI.

## What we cannot reconstruct

Which session ran when, and what was said in the chats, is not recorded. Why the AC 6 deviation was not raised as a question cannot be established. The testing problems the candidate experienced beyond the AC change are not documented in the repository.

## Action items

Each item becomes an issue; it is done when the stated signal can be seen.

| # | Action | How we see it works | When |
| --- | --- | --- | --- |
| A1 (#236) | T-shirt sizing (S/M/L/XL) at refinement: every issue gets a size with its drivers (modules touched, their measured lines, D1 signals found, enablers needed first). XL is split. The size helps decide when a feature is best built. No time promise. | Every ready issue carries a size label and its drivers. | Next refinement |
| A2 (#237) | CI reports D1 signals: modules above 300 lines and duplicated code. Evaluate existing tools before building (spike). | A CI job shows the signals on every PR. | Before 1.0.0-rc.1 |
| A3 (#238) | A deviation from an acceptance criterion is a question to the candidate before the PR. The PR template gets a checkbox; the pre-merge statement names CI result and deviations. Decide AC 6 of #212 now. | No PR is merged with an unanswered deviation; AC 6 has a recorded decision. | Now |
| A4 (#239) | Work-in-progress limit: one build session at a time. Each session names its issue at the start and ends with a handover comment on it. The board is the overview. | The board shows at most one issue *In progress*. | Now |
| A5 (#240) | Maintenance requirements as a written contract on three levels: per change (signals measured in CI, A2), per issue (size and D1 check, A1), per milestone (architecture review, A6). Written so it can be reused in other projects. | A document in `docs/` that A1, A2 and A6 refer to. | Before 1.0.0-rc.1 |
| A6 (#241) | Architecture review at every milestone: does the current structure carry the next increments? Findings become enablers or an ADR, and refinement checks open findings before sizing. | One review note per milestone, linked from the milestone. | At 1.0.0-rc.1 |
| A7 (#242) | Redefine the candidate's interface. Sessions decide implementation within the guardrails and escalate only product decisions, deviations and ADR-worthy choices, phrased as effect, risk and cost. A session starts from an issue number alone; no prompts are copied between chats. Then decide whether well-specified issues run as autonomous agent tasks. | The candidate's decisions in a session are product decisions; handovers live in issues. Decision on autonomous agents recorded as a spike result. | Spike before rc.1 |

## Lesson

Effort shows in the code before it shows in the calendar, so measure the code a change will touch before agreeing to it. As in post-mortem 0001, a rule the agent is asked to follow is weaker than a signal both of us can see. And the candidate's best contribution is setting outcomes and guardrails and accepting results, not relaying text or deciding code he did not design. Where the process pulls him into that, the process needs fixing.
