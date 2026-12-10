# ADR-0033: Role fit judges ability as well as wish

- **Status:** Accepted (by the owner on 2026-12-10)
- **Date:** 2026-12-10
- **Supersedes:** in ADR-0020, the leniency of role fit ("when in doubt, *unsure*") and its judgement against the role profile alone. Drivers, role profile, career interview and the other parts of ADR-0020 remain.

## Context

ADR-0020 lets a small model judge whether a role roughly fits the role profile, from title, employer and location and, where a source provides it, the posting text. It is lenient by design, and it asks only whether the candidate *wants* the role.

The candidate's verdicts show that this barely separates postings worth a look from the rest (counts from the candidate's sheet, 2026-12-10):

- Of postings rated *fits* from the title alone, the candidate kept 6 %; of those rated *unsure* from the title alone, 12 %; of those rated *fits* with text, 14 %.
- The most frequent reasons for dismissing a *fits* posting were missing experience or skills, location, travel and a missing domain. Location and travel are covered by the must-have check (ADR-0032); experience, skills and domain are not judged anywhere.
- A title that resembles an example in the role profile, such as *Solutions Consultant*, was rated *fits* although nothing about the requirements was known.

## Decision

1. **Wish and ability.** Role fit asks two questions: does the candidate want the role (role profile), and can the candidate do it? For the second, the profile document gains an **abilities section**: what the candidate can do, what the candidate is building up, and what the candidate lacks. It is derived from the experience inventory (ADR-0003) in plain words, holds no inventory IDs or figures, and takes effect only after the candidate's approval (ADR-0008), like the role profile. It lives in the same document as drivers and role profile, so no new secret or source is needed.
2. **A lacking core requirement does not fit.** A posting whose text makes a requirement mandatory and central to the role that the abilities section names as lacking, such as years of professional experience in a skill, platform or domain, or a required degree, is *does not fit*. Nice-to-haves and what can be learned on the job never are.
3. **No fit from a title alone.** A posting without text is never *fits*; code enforces this after the model's answer (P4). Without text, *does not fit* remains possible only when the title alone clearly conflicts with the role profile, as before. Postings without text are therefore *unsure* unless they clearly conflict, and the candidate sees from the label how much is known.
4. **Unsure means open.** *Unsure* is used for postings without text and for genuine borderline cases, and its reason names what is open (#215).

The full experience inventory is not passed to the model.

## Alternatives considered

- **Pass the full experience inventory** — about 70,000 characters per batch: higher cost per run, more personal detail in every request, and entries whose limits ("must not be claimed") the model would have to interpret. A short, approved abilities section is cheaper and reviewable.
- **More no-gos in the must-have check (ADR-0032)** — no-gos are general limits the candidate sets; which skills and domains the candidate has is a profile of the candidate, which changes as the candidate learns. Both checks stay: the must-have check for limits, role fit for wish and ability.
- **Only label title-only postings honestly** — makes the shortlist more honest, but does not recognise the most frequent dismissal reasons.

## Consequences

- Role fit becomes stricter: more postings with text are *does not fit* and leave the shortlist unless the candidate keeps them. Their reasons stay in the tab `role_fit`; listing them in the tab `sorted_out` is left to #215. A wrongly sorted-out posting costs more than a wrongly kept one (P9), so the abilities section names only what clearly lacks.
- Fewer postings are *fits*; postings without text move to *unsure*. Better ranking of postings without text needs their texts (#216).
- The evaluation set gains an abilities section for the synthetic candidate and cases for lacking requirements; its baseline is measured anew.
- The glossary gains *Abilities section*.
- Related principles: P1, P4, P8, P9; ADR-0003, ADR-0008, ADR-0013, ADR-0020, ADR-0032.
