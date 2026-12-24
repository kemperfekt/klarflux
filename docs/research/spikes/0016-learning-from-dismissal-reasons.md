# Spike 0016: Learning from the candidate's dismissals

- **Purpose:** Research record: whether Klarflux can learn from the candidate's decisions and reasons, and what that would save and lose.
- **Issues:** #178 (learn from verdict reasons), #340 (title-only role fit against the title triage)
- **Date:** 2026-12-24
- **Status:** Measured on past decisions. The owner approved the shadow test (recommendation 3) on 2026-12-24; it runs with #340 and changes nothing the candidate sees.

## Question

Can the candidate's dismissals and their reasons be used to show fewer unfitting postings, without losing postings the candidate would have kept? The owner's yardstick (2026-12-24): a little less manual work at the price of lost postings is not worth it. Work saved and postings lost are therefore reported separately and never merged into one score.

## Short answer

- **Do not let the system sort out by what it learned from past decisions.** Every automatic method that saved a noticeable share of the title triage also lost postings the candidate kept.
- **The gain would be small.** A title dismissal takes a median of 7 seconds.
- **The reasons are worth collecting,** as evidence for explicit rules the candidate approves (P1, P9, H4), not as training data for a filter.
- **Whether the AI with today's role profile judges titles well is still unknown.** Only a shadow test can answer it.

## Data

| Set | Decisions | Kept | Note |
| --- | --- | --- | --- |
| Title triage, 2026-12-19 to 12-24 | 145 entries, 144 postings | 14 | Decided by the candidate; no reasons stored |
| Other verdicts since 2026-12-01 | 581 postings | 67 | Partly bulk decisions prepared by a session |
| Review cards, 2026-12-09 to 12-24 | 161 cards | 28 | 116 of 133 dismissals have a reason |

*Kept* means the candidate chose *ask first*, *apply* or the former *review*, or gave a *keep* verdict at any time, even if the posting was dismissed later: it was worth a look.

**Data loss found.** The review page discarded the note when a title was dismissed and stored only `title triage`. Fixed on 2026-12-24: the note is now stored in its own field `note`; the fixed reason stays, because the transfer relies on it. Notes on titles dismissed earlier cannot be recovered.

## What the reasons say

Dismissed review cards, grouped by keywords in the reason (approximate):

| Kind of reason | Cards | Can it be learned? |
| --- | --- | --- |
| Missing experience, too technical, wrong level | 72 | Partly: a missing platform or domain is a stable fact; "not enough experience" depends on the posting text |
| Travel, distance, presence | 20 | Already a rule; needs the text |
| No reason | 17 | No |
| Industry or employer | 8 | Partly; some need an employer check |
| Pay or hours | 6 | Already a rule; needs the figure |
| Expired | 5 | Not a matter of preference |
| Taste ("does not feel right") | 5 | No: too few and too different to generalise |

So most reasons are factual, and taste is rare. But most facts are in the posting text, not in the title.

The keep rate of the cards does not show an improvement over time: 10 of 48 (12-09 to 12-11), 7 of 59 (12-12 to 12-17), 11 of 54 (12-18 to 12-24). The mix of postings changed as well, so this neither proves nor refutes an effect of the profile changes.

## Test on past decisions

Learned methods were tested walk-forward: for each day, they saw only decisions from earlier days. *Saved* counts dismissed postings that would not have been shown, *lost* counts kept postings that would have disappeared.

| Method | Triage: saved | Triage: lost | Other: saved | Other: lost |
| --- | --- | --- | --- | --- |
| Title words dismissed at least 3 times, never kept | 55 of 130 | **6 of 14** | 209 of 514 | **22 of 67** |
| Title words dismissed at least 8 times, never kept | 32 of 130 | **3 of 14** | 81 of 514 | **8 of 67** |
| Statistical text classifier (naive Bayes), cautious threshold | 17 of 130 | **1 of 14** | 68 of 514 | **7 of 67** |
| Exclusions already in the role profile, matched in the title | 23 of 130 | **1 of 14** | 23 of 514 | **2 of 67** |
| All postings of the job agency alerts | 34 of 130 | 0 of 14 | 41 of 514 | **2 of 67** |
| Job agency title that shares no word with any title kept before | 11 of 130 | 0 of 14 | 5 of 514 | 0 of 67 |

The classifier ranks titles hardly better than chance (AUC 0.59 in the triage, 0.53 in the other verdicts; 0.5 is chance).

**The AI on titles alone.** Until 2026-12-19 the daily run judged titles without text. For 50 triage postings such a judgement exists from before the candidate's decision. It said *does not fit* for 43 of the 47 the candidate dismissed, and also for **all 3 the candidate kept**. One of the three became an application; the other two were dismissed after a closer look. Of the 50 judgements, 41 used a role profile older than 2026-12-17, and none of the 3 kept ones was judged with the current profile. This supports the decision of 2026-12-19 that a title alone must not sort out, but it does not measure the AI with today's profile.

## Why titles teach so little

- **Kept and dismissed postings share their words.** The same role names occur on both sides; the difference lies in travel, required years and domain.
- **Taste and targets move.** Words that were only dismissed for weeks appeared in postings the candidate then applied to.
- **The same title gets both answers.** 3 of the 14 kept titles were also dismissed on another occasion, for example because the link was dead. A filter would learn from that wrongly.

## Effort

Between two decisions in the title triage, a dismissal took a median of 7 seconds and an average of 22 (121 dismissals, pauses over 5 minutes left out): about 44 minutes in six days. Even a perfect filter saves about seven minutes a day. One lost posting outweighs that.

## Limits

- 14 kept triage postings are few. Even 0 lost of 14 is compatible with a true loss of up to 19 % (one-sided 95 % bound); 0 of 81 with up to 4 %.
- The last three rows of the table were chosen after seeing the data; they are candidates for a rule, not confirmed ones.
- Earlier verdicts include bulk dismissals without a check per posting; at least one was wrong.
- The stored AI judgements were not made for this test; no new AI judgements were made in this spike.

## Recommendation

1. **No automatic sorting out from learned patterns.** Neither word statistics nor a classifier goes into the daily run.
2. **Turn reasons into proposed rules once a month** (runbook, *Triage pattern report*), now with the notes from the triage and the reasons on the cards. Each proposal shows how many postings it would have saved and which kept ones it would have lost over the whole history. The existing threshold (dismissed three times, never kept) is only a way to find proposals: applied automatically, it would have lost 6 of 14. Nothing applies without the candidate's approval.
3. **Shadow test of the AI on titles** (#340): the AI judges triage titles with the current role profile and past reasons as examples; the candidate still sees every title and not the AI's judgement. The decision rule is fixed before the start:
   - **Stop** as soon as 2 kept postings would have been lost.
   - **Propose use** to the owner only if none of 60 kept postings would have been lost (true loss then below 5 %, one-sided 95 % bound) and at least half of the dismissals would have been saved. With exactly 1 lost, continue to 95 kept postings.
   - At about 2 kept titles a day this takes roughly four weeks.
   - It needs a spec change first: *Finding postings*, behaviour 7, says that the AI never judges a posting without text.
4. **Look at the source before the filter.** The job agency alerts delivered 34 of the 131 triage dismissals and no application so far; of 77 decided postings 2 were kept. Narrower search terms there would save more than any safe filter tested here. To be decided separately.

How often a missing posting text can be found by web search is measured in [spike 0015](0015-posting-texts-by-web-search.md). More texts help more than better guesses from titles, because most reasons are in the text.
