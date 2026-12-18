# Spike 0010: The owner's interface to agent sessions

- **Purpose:** Research record: how the owner works with agent sessions.
- **Issue:** #242 (post-mortem 0002, action A7)
- **Date:** 2026-12-08
- **Status:** Recommendation approved by the owner; the changes to `CLAUDE.md`, `CONTRIBUTING.md` and the templates are in the same pull request.

## Question

How do sessions work so that the owner decides product questions only, and no text is copied between chats? Then: should well-specified issues run as autonomous agent tasks?

## Findings

- **Two roles, one person.** *Candidate* is the role in the product: the person searching for a job. *Owner* is the role in development: the person who steers the repository. The working agreement mixed both; it now uses *owner* for development and keeps *candidate* for the product (glossary).

- **The owner's attention is the constraint, not implementation capacity.** On 2026-12-07 thirteen pull requests were opened in about four hours; most of the owner's time went into reading implementation details and relaying text between chats (post-mortem 0002, factor 7).
- **The working agreement caused the relay work.** "Explain before building" asked for approval of every plan, and "Ask before deciding" applied to any lasting choice. Sessions therefore escalated implementation questions the owner cannot judge and does not need to.
- **Code review by the owner adds no control.** The owner does not write code. The controls that work without him reading code exist already: CI, tests, the evaluation set, and independent review sessions (spike 0009).
- **ADRs had become the default record.** Thirty-two ADRs in two weeks, some of them on choices that are easy to reverse. That spends the owner's attention on decisions that a comment would record as well.
- **A working model exists in a sibling project.** fruehlux (ADR-0013) runs on the same split: the owner sets goal and frame, approves hard-to-reverse decisions and judges results; sessions deliver within guardrails.

## Recommendation

1. **Roles.** The owner sets goal and frame per issue, decides product questions, approves ADRs and accepts results. Sessions decide implementation within that frame. The owner does not review code.
2. **Escalate four things only:** product decisions, deviations from an acceptance criterion, ADR-worthy choices and raised risks, each phrased as effect, risk and cost, in German.
3. **Start from the issue, hand over in the issue.** A session starts from an issue number alone and ends with a handover comment.
4. **ADRs for hard-to-reverse decisions only.** Other decisions are recorded in the issue or pull request.
5. **Automatic merge** for fixes and enablers with green checks and no deviation or raised risk; the owner merges stories with user-facing behaviour, ADRs, rule changes and pull requests with a deviation or raised risk.
6. **Autonomous agent tasks:** yes for well-specified issues, but only after one trial run. The trial is #206 (office dog signal, draft #207): small, user-visible and already specified. A ten-minute look back after the trial decides whether to keep the model.

## Preconditions and limits

- **The evaluation must be a stable gate (#244).** When the owner reads signals instead of code, a signal that is red without any change misleads. Until #244 is done, prompt changes wait for the owner's merge.
- **Automatic merge needs the repository setting** *Allow auto-merge*; until it is enabled, the owner merges every pull request.
- **Related actions:** this pull request covers the escalation of deviations (#238) and the handover in the issue (#239) in the working agreement; what remains of those issues is checked when they are refined.
