# Spike 0015: Posting texts by web search

- **Purpose:** Research record: whether a web search finds the texts of title-only postings.
- **Issue:** #351
- **Date:** 2026-12-24
- **Status:** Report (closed). The defect it found is fixed in #352; the web search is not built.

## Question

Does a web search for a posting on the employer's own site find the text of postings that reach the title triage without one, and does that save the candidate work?

## Trigger

LinkedIn and job agency alerts carry no posting text, and their pages are never read (vision, non-goals). The job board lookup (#216) finds few of the texts (H15, refuted). The candidate therefore decides these postings by hand.

## Method

- **Sample:** 30 postings drawn at random (fixed seed, proportional by source) from the 84 different postings that entered the title triage from 2026-12-19 to 2026-12-24: 26 from LinkedIn, 4 from the job agency.
- **Search:** one web search per posting with employer and title, with the LinkedIn and job agency sites excluded. The best matching result was read.
- **Official:** the employer's page or its applicant tracking system carries the posting. A copy that names one of these as its source counts as official.
- **Copy only:** another job site shows the full text, but no official source was found.
- **Comparison:** the result of the existing lookup for the same postings (tab `alert_lookups`).

The postings themselves are not listed here (P8).

## Results

### What one web search finds

| Result | Postings | Share |
| --- | --- | --- |
| Full text, official source | 12 | 40 % |
| Full text, copy only | 7 | 23 % |
| Teaser only, cut off | 2 | 7 % |
| Nothing | 9 | 30 % |

Copies are not a source to build on. At least two of the seven came from an aggregator that names LinkedIn as its origin, so using them would bypass the rule not to read LinkedIn.

### What the existing lookup already knows

| Existing lookup | Postings |
| --- | --- |
| Text found | 4 |
| Ambiguous: several board postings with the same title | 4 |
| No board, or not looked up | 22 |

So 8 of the 30 postings (27 %) were already located without a web search. The web search adds 7 official texts (23 %); its other 5 official hits are among those 8.

In all 98 triage postings found since 2026-12-17, the lookup had located 24: 14 found and 10 ambiguous.

### Why found texts still reached the title triage

A defect delays them (#352). The must-have step records a check without text for each new alert posting, and the alert text step then treats the posting as already handled that day. Since 2026-12-20 no text found for a newly alerted posting was judged on the day it was found. With the triage shown the same day, the candidate decides first.

For ambiguous results, one case was checked: the board lists the same title for two countries. Resolving by place looks possible there; how many of the ten it would resolve was not measured.

### Effect on the candidate's work

- Of the 7 texts only the web search adds, 5 name a core requirement the role profile excludes, 1 is borderline and 1 is a posting the candidate kept. This is the session's reading, not a run of the role fit prompt.
- About 14 postings enter the triage per day. Five of 30 sorted out means about 2 fewer per day.
- Four of the 30 postings were kept by the candidate. The web search found an official text for 2 of them.

### Cost

Web search on the Claude API costs 10 USD per 1,000 searches plus tokens ([pricing](https://platform.claude.com/docs/en/about-claude/pricing), read 2026-12-24). At about 420 searches a month that is roughly 4 to 5 USD, against a monthly budget of 15 EUR.

## Limits

- 30 postings give a rough figure: the 40 % official share has a 95 % interval of about 25 to 58 %.
- The search was run in a session, not through the API the daily run would use.
- Several pages were read as stored copies up to three months old. For one official hit the stored employer page said the position was filled, and the text was read from a copy. Whether every posting is still open was not checked.
- Whether a title alone shows that a posting does not fit is measured separately (#340).

## Recommendation

1. **First fix the defect (#352)** and resolve ambiguous results by place. It needs no new service and reaches up to 27 % of the sample, more than the web search adds.
2. **Do not build the web search now.** It adds a new external service and a running cost for about 2 postings a day.
3. **Measure again** two weeks after the fix. If the triage still takes noticeable time, search once per employer for its official job board instead of once per posting, and store the result (ADR-0019). That keeps the matching in code (P4) and lowers the number of searches.
