# Spec: Finding postings

- **Purpose:** Spec for the stage *Finding postings*.
- **Status:** Approved (2026-12-17, PR #304; implemented in #308). Change approved 2026-12-19 (PR #330): title triage (behaviour 7), implemented in #331. Change approved 2026-12-20 (#333): triage choices are the review card choices. Change approved 2026-12-24 (#340): shadow test of the AI on titles (behaviour 7).
- **Date:** 2026-12-17
- **Stage:** Finding postings (collection, filters, AI judgement, shortlist), including the operation checks for this stage

## Goal

The candidate sees only postings worth his attention and misses no relevant one. Ideally he dismisses nothing: every posting on the shortlist is a real candidate for an application or an inquiry.

## Baseline (2026-12-17)

Measured over all 108 decisions on the review page since 2026-12-08:

- 18 kept (17 %), 90 dismissed (83 %).
- In 54 of 90 dismissals the reason was already flagged on the card prepared for the review (missing core requirement 31, travel 12, location 6, pay 5).
- Missing experience, too technical or too senior was the most frequent reason (50 of 90).
- 38 of 108 cards had a title only; their keep rate (16 %) equals that of cards with text (17 %).
- The alert text lookup (#216) did not run from 2026-12-12 to 2026-12-17 without anyone noticing.

## Behaviour

1. **One search profile.** Roles, level, wildcard, abilities and exclusions live only in the candidate's role profile document (ADR-0020, ADR-0033). Changes enter as `intake` issues and apply after the owner's approval.
2. **Check before showing.** Everything that today only shows up while preparing review cards (a missing core requirement, level, travel, location, pay) is checked in the daily run before a posting reaches the shortlist.
3. **Sure means sorted out.** A posting the system is sure does not fit, because it names a conflict with the search profile, the abilities or a no-go, does not appear on the shortlist. It is listed with its reason in the tab `sorted_out`. Borderline postings are shown (P9).
4. **Level.** Technical roles with a seniority marker in the title (Senior, Lead, Staff, Principal) do not fit. Non-technical senior roles are judged as before.
5. **Forward deployed roles** are shown only when the posting text does not require production coding or years of professional software development. Without text they wait until a text is found.
6. **Wildcard.** At companies that build AI products, any role without a coding core fits as a wildcard and is labelled as such. Founding roles and the level rule (4) still apply.
7. **Title triage before judgement.** A posting without text is never judged by the AI, neither *fits* nor *does not fit*: a title alone does not allow a final judgement. The daily run first tries to find its text on the employer's public job board (#216). If none is found and no deterministic rule sorts it out (keyword rules, level rule 4, drive time 8), it goes to the candidate's **title triage**: a compact list, shown the same day and before the review cards, with title, employer, place and link. The candidate opens the link and reads the posting there, then decides per posting with the same choices as on a review card: *dismiss*, *ask first* or *apply*. No review card is made for a triage posting. Forward deployed roles without text (5) take the same path. A dismissal is recorded as a verdict with the reason `title triage`, without extra input from the candidate; a note is kept if he writes one. *Ask first* and *apply* are recorded as *keep* verdicts and start an application entry; the employer check and the must check run before any document work, and a red finding is reported to the candidate first.

   **Shadow test (from 2026-12-24, about four weeks, #340).** The AI also says for each triage posting whether it would have hidden it, from title, employer, place, the role profile and the candidate's past reasons. The answer has no effect: the candidate still sees and decides every posting, and is not shown the answer. Kept postings the AI would have hidden (*lost*) and dismissals it would have saved are counted separately. The test stops as soon as 2 kept postings would have been lost. Use is proposed to the owner only if none of 60 kept postings (or 1 of 95) would have been lost and at least half of the dismissals would have been saved; it then needs its own spec change ([spike 0016](../research/spikes/0016-learning-from-dismissal-reasons.md)).
8. **Location.** On-site and hybrid postings have separate drive-time limits, set in the tab `no_gos`.
9. **Nothing missed.** The recall probe runs every 14 days; a weekly sample of `sorted_out` is checked (postings with text; title-only postings are no longer sorted out by the AI). Once a month the session lists title and employer patterns the candidate dismissed repeatedly in the triage and proposes them as keyword rules or search profile changes; they apply only after his approval. A wrongly sorted-out posting is traced to its cause in the rules or the profile, not patched as a single case.
10. **Health check.** After each daily run, every step reports whether it delivered (counts against expected ranges). The session checks the run the same day and reports deviations (CLAUDE.md, *Operation*).

## Metrics

Measured over two weeks of reviews after the build, with at least 30 postings shown:

| Metric | Target | Baseline |
| --- | --- | --- |
| Dismissals for a reason the system had already flagged | at most 5 % of dismissals | 60 % (54/90) |
| Keep rate of shown postings | at least one third | 17 % |
| Relevant postings missed per recall probe | at most 1 | no series yet |
| Wrongly sorted out in the weekly sample | at most 1 in 20 | no series yet |
| Silent step failures detected the same day | all | 0 of 2 |
| Claude API cost | within the monthly cap | within cap |
| Postings without text sorted out by the AI | 0 | about 17 per day (2026-12-13 to 12-19) |
| Candidate's time for the title triage | at most 10 minutes per day | new |

## Acceptance criteria

- **Given** a posting whose text states a core requirement the abilities section names as lacking, **when** the daily run judges it, **then** it is in `sorted_out` with that reason and not on the shortlist.
- **Given** a technical role with Senior, Lead, Staff or Principal in the title, **when** the run judges it, **then** it is in `sorted_out` with the level reason.
- **Given** a posting without text that no deterministic rule sorts out, **when** the run ends, **then** it is in the title triage the same day, not in `sorted_out`, and no AI judgement affects it; the shadow answer is not shown.
- **Given** a posting in the title triage, **when** the candidate dismisses it, **then** a verdict with reason `title triage` is recorded; **when** he chooses *ask first* or *apply*, **then** a *keep* verdict and an application entry are recorded, and the employer and must check run before any document work.
- **Given** a role without coding core at a company that builds AI products, **when** the run judges it, **then** it is on the shortlist labelled as wildcard, unless another exclusion applies.
- **Given** a step that delivered nothing it should have delivered, **when** the run ends, **then** the run log shows it and the session reports it the same day.
- **Given** two weeks of reviews after the build, **when** the metrics are measured, **then** they meet the targets above, or the deviation and its cause are reported to the owner.

## Out of scope

- Application documents (own spec).
- New sources and the network spike (#296), deferred until both stage specs meet their metrics.

## Related

P1, P4, P9; ADR-0020, ADR-0032, ADR-0033, ADR-0034, ADR-0035; #215, #216, #295.
