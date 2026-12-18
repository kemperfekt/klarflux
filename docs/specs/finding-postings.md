# Spec: Finding postings

- **Purpose:** Spec for the stage *Finding postings*.
- **Status:** Approved (2026-12-17, PR #304; implemented in #308)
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
7. **Postings without text** first get the text from the employer's public job board (#216). If none is found, the title is judged against the search profile; a title alone never makes a posting *fits*, and a clear conflict sorts it out.
8. **Location.** On-site and hybrid postings have separate drive-time limits, set in the tab `no_gos`.
9. **Nothing missed.** The recall probe runs every 14 days; a weekly sample of `sorted_out` is checked. A wrongly sorted-out posting is traced to its cause in the rules or the profile, not patched as a single case.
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

## Acceptance criteria

- **Given** a posting whose text states a core requirement the abilities section names as lacking, **when** the daily run judges it, **then** it is in `sorted_out` with that reason and not on the shortlist.
- **Given** a technical role with Senior, Lead, Staff or Principal in the title, **when** the run judges it, **then** it is in `sorted_out` with the level reason.
- **Given** a forward deployed role without text, **when** the run ends, **then** it is not on the shortlist and waits for its text.
- **Given** a role without coding core at a company that builds AI products, **when** the run judges it, **then** it is on the shortlist labelled as wildcard, unless another exclusion applies.
- **Given** a step that delivered nothing it should have delivered, **when** the run ends, **then** the run log shows it and the session reports it the same day.
- **Given** two weeks of reviews after the build, **when** the metrics are measured, **then** they meet the targets above, or the deviation and its cause are reported to the owner.

## Out of scope

- Application documents (own spec).
- New sources and the network spike (#296), deferred until both stage specs meet their metrics.

## Related

P1, P4, P9; ADR-0020, ADR-0032, ADR-0033, ADR-0034, ADR-0035; #215, #216, #295.
