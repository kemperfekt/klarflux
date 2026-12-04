# ADR-0031: Writer agent and recruiter review for application documents

- **Status:** Accepted
- **Date:** 2026-12-04

## Context

The application skill (ADR-0025) drafts cover letter and CV in one agent session. In use, the candidate spends one to two hours reworking each pair of drafts. Most of the rework falls into two kinds:

- **Structure and opening.** ADR-0025 fixed a narrative: the letter opens with a moment that shaped the career and builds the stations around one core scene. In practice the scene that fits best is often more than ten years old. Readers at younger employers take such an opening as a sign that the candidate's relevant experience lies in the past, and the most recent station is pushed to the margin. The candidate rewrites the opening and reorders the letter.
- **Relevance to the posting.** The story sets the outline and the posting's requirements are fitted in afterwards. The relevance check runs only after the candidate has already seen and reworked the drafts.

A third force is context: by the time the session writes, it holds the posting search, the employer check, the application form and the open points. The writing competes with all of that for attention.

Forces: P1 (the candidate decides and sends), P4 (procedures are code, judgement is prompts), P8 (no personal data in the repository), and the candidate's working agreement (one question at a time, show complete drafts rather than paragraph by paragraph).

## Decision

1. **Three roles in one skill.** The session that runs the application skill becomes the *coordinator*. It gathers the inputs and writes a *briefing*, then hands the writing to a *writer agent* and the review to a *recruiter agent*. Both are started as subagents with a fresh context; their instructions live next to the skill (`writer.md`, `recruiter.md`).
2. **The briefing sets the target.** The coordinator names three or four *core requirements*: what the role really needs, not the full list of the posting. The writer must cover each of them; the recruiter checks each of them.
3. **The writer works from the briefing alone** and returns plain text: the letter, the CV content and every claim with its inventory IDs. It does not touch documents. The coordinator places the text into copies of the sent documents, exports PDFs and runs the checklist as before (ADR-0025, point 6).
4. **New letter structure** (supersedes the letter structure of ADR-0025, point 5):
   - the opening states the candidate's view of the role: what the employer has to solve and how the candidate looks at it, with a present-day reference;
   - the middle covers the core requirements, each with the strongest evidence, held together by the candidate's attitude rather than by one anecdote; recent stations come first;
   - an older story may serve as one piece of evidence, never as the frame;
   - the closing says why this role is the candidate's next step.
   The core scene is no longer a required input; the writer may use it as evidence.
5. **The recruiter reviews before the candidate sees anything.** It has not seen the drafting. It reads like someone screening many applications: first impression within seconds, coverage of each core requirement, weight of recent stations, every claim backed by the inventory, tone. It sorts its findings in two groups:
   - wording and structure that need no new facts go back to the writer, at most two rounds;
   - anything that needs a fact or a decision becomes a question to the candidate, one at a time, multiple choice, asked and worked in before the drafts are shown.
6. **What the candidate sees.** Two links, a recruiter verdict of two or three lines and only the points that remain weak. The relevance table of the old final step becomes part of the recruiter review.
7. **Learning loop.** After the candidate has sent the application, the coordinator compares the sent documents with the drafts and proposes learnings: generic ones as changes to the skill (through a pull request), personal ones as rules in the inventory's rules tab. Nothing is recorded without the candidate's confirmation.
8. **Fallback.** Where the session cannot start subagents, the coordinator performs the writer and recruiter steps in sequence, each from the briefing and the role's instructions, and keeps the order: review before showing.

This rests on hypothesis H14: a separate review before the candidate sees the drafts reduces rework.

## Alternatives considered

- **Keep one session, add rules to the skill** — least effort, but leaves the crowded context and the late relevance check; the candidate's rework so far did not shrink with more rules.
- **Recruiter questions shown together with the drafts** — fewer waits, but the candidate would read drafts that are known to be incomplete and decide while reading.
- **Writer agent edits the documents directly** — fewer steps, but every agent would need the storage connector and formatting would be mixed with writing; the coordinator already does the document steps reliably.
- **Separate drafting program through the API** — considered in ADR-0025 and still not needed; the dialogue with the candidate stays in the session.

## Consequences

- The candidate confirms the core requirements once at the start and answers the recruiter's questions before seeing the drafts; afterwards fewer feedback rounds are expected.
- Drafting takes a few minutes longer while the agents run.
- Two instruction files join the skill and fall under the same rule as prompts: changes must pass the evaluation set.
- Rework time per application is the measure for H14; the candidate states it after each application.
- Related: P1, P4, P8, ADR-0025, hypothesis H14, #208.
