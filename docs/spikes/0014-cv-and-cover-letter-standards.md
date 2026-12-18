# Spike 0014: What makes a CV and a cover letter fit one posting

- **Issue:** #317
- **Date:** 2026-12-18
- **Status:** Report. The standards below are version 1; they change only through the learning loop at the end.

## Question

What makes a CV and a cover letter fit one posting, and do the candidate's assumptions hold against published evidence, or do they only fit him? The answer becomes the standard the [spec *Application documents*](../specs/application-documents.md) builds and checks against.

## Trigger

The draft of the spec *Application documents* answered each requirement with exactly one inventory entry. The candidate rejected that: relevance comes from more proofs for more important requirements, and the CV must read as a plausible progression. He asked for research instead of his own assumptions before the next application is built.

## Method

Desk research on 2026-12-18. Each source is rated by quality:

- **A**: peer-reviewed study or field experiment without a commercial interest.
- **B**: large survey or experiment by a professional body or public agency.
- **C**: vendor study or career guide (commercial interest in the result; used only where it agrees with A or B, or marked).

No source was found that tests the effect of *several* proofs per requirement on callbacks; that assumption stays a hypothesis (H22).

## Sources

| # | Source | Quality | What it shows |
| --- | --- | --- | --- |
| S1 | SHRM, *Matching Applicants & Roles* (survey and simulated-application experiment, 2022, published 2023), n > 1,030 recruiters | B | In the first screen recruiters look at years of experience (84 %) and type of experience (83 %) far more than at credentials (37 %) or education (35 %). Applies to the first screen only. |
| S2 | Bundesagentur für Arbeit, *Anschreiben* guide | B | Letter structure: opening 3–5 lines on why this job at this company, no stock opener; main part about 8 lines; about 2 lines on fit; closing with request for interview. "Wo gibt es Schnittmengen zwischen deinen Stärken und den geforderten Qualifikationen" and show "wo du diese Kompetenzen erworben und bereits angewendet hast". |
| S3 | StepStone recruiter survey 2025, n = 700 | C | 55 % require a cover letter, 34 % rate it decisive. |
| S4 | ResumeGo field experiment 2019–2020, 7,287 fictitious applications, plus survey of 236 recruiters | C | Tailored letters: 53 % more callbacks than no letter; generic letters far less effect. 87 % of recruiters read letters, 81 % value tailored ones more. |
| S5 | TheLadders eye-tracking 2012, 30 recruiters | C | About 6 s for the first decision; most attention on current and previous title and employer, dates and education; clearly structured CVs rated more usable (6.2 vs 3.9 of 7). |
| S6 | StepStone eye-tracking 2018 (reported by iqb) | C | About 43 s per CV in Germany. |
| S7 | Gisma survey 2024, 68 German companies | C | 56 of 68 require a cover letter. |
| S8 | Recruiter surveys on ATS 2025 (several outlets, e.g. betanews, IT Brief) | C | ATS rarely reject automatically; recruiters filter and read. The "75 % rejected by the machine" claim is not supported. Keywords help recruiters search, they do not open a gate by themselves. |
| S9 | Career guides (karrierebibel, Hays, Randstad, BA brochures) | C | German conventions: tabular, reverse-chronological CV; 2 pages up to ~10 years of experience, up to 3 pages beyond; stations older than ~10 years compressed to 1–2 lines; must-haves named in the posting's words; achievements with figures for relevant stations. |
| S10 | Burns et al., *Effects of applicant personality on resume evaluations*, J. Bus. Psychol. 29 (2014) | A | Recruiters infer personality (conscientiousness) from CV content, and the inference drives hireability ratings. Supports a clean, consistent CV; says nothing about tailoring. |

## Findings

1. **Relevant experience decides the first screen** (S1, S5, S6). Type and recency of experience are what the reader looks for, within seconds to under a minute. The first lines of each station and the titles carry most of the weight.
2. **Tailoring pays** for the letter (S4) and is the consensus for the CV (S2, S9). Generic documents have little effect.
3. **The posting's words matter** for the human reader's search and for ATS search (S8, S9), but no gatekeeping by keywords was found. Use the posting's terms where they are true; do not stuff.
4. **Structure and brevity are judged as character** (S5, S10): a clean, consistent document reads as conscientious.
5. **The cover letter is still expected in Germany** (S3, S7) and works when it is specific (S4). Its accepted structure (S2) is motivation, evidence, fit, closing. A story is not mentioned by B sources; it is consistent with them (the opening's "why this job at this company").
6. **Length** for experienced candidates: up to 3 pages CV (S9), one page letter (S2 line counts).
7. **No evidence either way** for: several proofs per important requirement (H22); a career story read as plausible progression raising callbacks (H19, see register).

## The candidate's assumptions against the evidence

| Assumption (2026-12-18) | Rating | Basis |
| --- | --- | --- |
| The CV's goal is maximum relevance to the posting. | Supported | S1, S4, S9 |
| Requirements are proven by concrete experiences, not claimed. | Supported | S2 ("wo erworben und angewendet"), S9 |
| More important requirements get more proofs, across stations or within one. | Partly | Consistent with S1 (type and amount of experience counts) and S9 (must-haves named); not tested as such. Hypothesis H22. |
| The CV reads fluently and shows a plausible progression; stations build on each other. | Partly | S5/S10 support clarity and consistency; the effect of progression is open (H19). |
| Only facts from the inventory; gaps are discussed, not covered. | Supported | Standard advice; also P5 and spike 0013. |
| The letter is the bridge between posting and CV: prose, drive, a story, CV highlights stressed up front. | Supported in structure, partly in form | S2 structure matches (motivation, evidence, fit); S4 tailoring. A story is the candidate's choice of form, not proven to beat a plain structure (H23). |
| Him touching up the letter is fine; rewriting both documents is a failure. | Not a research question | It is the spec's success measure. |

Result: the assumptions are not specific to the candidate. Two of them are plausible but untested and are recorded as hypotheses.

## Standard: CV (version 1)

1. **Analyse the posting first.** List requirements and weight each: **must** (explicitly required), **core** (central to the daily work, named in the role's summary or repeated), **nice** (optional). The role's core in one sentence.
2. **Proofs by weight.** Each must and core requirement is proven by concrete inventory entries in context → output → outcome form. Musts and the core get at least two proofs, ideally from different stations or from different topics in one station; nice gets at most one. A requirement without a proof is a gap and goes to the candidate as a question, never covered by wording.
3. **Order by relevance within a station.** The first line of each station states the station's role in terms of the posting; the most relevant proofs come first. Stations stay reverse-chronological.
4. **Posting's words where true.** A proof uses the posting's term for the same thing (e.g. "rollout" vs "go-live") when the inventory fact supports it.
5. **Progression.** Read top to bottom, the stations show why the next one followed, related to the posting's core. Lines that break the thread for this posting are dropped, not explained.
6. **Brevity.** Up to 3 pages; stations older than about ten years at 1–2 lines; no line without relevance to this posting except the frame (contact, education, languages).
7. **Sources.** Every line records its source: an inventory entry or the posting. Earlier applications are layout only.

## Standard: cover letter (version 1)

1. **Function: bridge.** The letter connects the posting's core to the CV's strongest proofs and adds what a CV cannot show: why this task, why now, what the employer gains.
2. **Structure** (follows S2): opening with the candidate's motivation for this task at this company, no stock opener and no paraphrase of the posting; two to three highlights from the CV, told as short stories (situation, what he did, result), each tied to a must or core requirement; perspective (what he wants to achieve in the role); closing in the candidate's words.
3. **Form.** One page. Form of address as in the posting. Prose in the candidate's voice (tone-of-voice guide by reference); no lists.
4. **Consistency.** Every fact in the letter is also in the CV or the posting; no new claims.
5. **Room for the candidate.** A personal note added by the candidate is expected and is not counted as rework.

## Relevance rubric (checked before the candidate sees a draft)

| Check | Pass when |
| --- | --- |
| Coverage | Every must and core requirement has at least two proofs, every nice at most one; gaps are listed as questions. |
| Weight | The share of CV lines that prove a must or core requirement is at least half of the experience lines. |
| Order | Within each station, the first two lines prove a must or core requirement where the station has such a proof. |
| Progression | A reader can say in one sentence per station why it leads to the next in terms of the posting's core. |
| Sources | 0 lines without a source; 0 lines from an earlier application. |
| Letter | Opening states motivation, not a paraphrase; each highlight maps to a must or core requirement and appears in the CV; one page. |
| Form | CV up to 3 pages; posting's form of address. |

The rubric is applied by the reviewer step and its result is handed over with the draft.

## Learning loop

1. The draft is frozen as its own file before the candidate edits (spec behaviour 6).
2. After sending, the differences between frozen draft and sent version are sorted into kinds: missing proof, wrong weight, wrong order, progression, wording/voice, fact error, layout.
3. A kind that appears in two of three applications becomes a proposed change to this standard or the rubric, filed with label `intake` and decided in the next spec round.
4. H22 and H23 are reviewed with the spec's three-application measurement.

## Limits

- Most quantitative sources are vendor studies (C) or US-based; German practice rests on the Bundesagentur and career guides.
- No source tests several proofs per requirement or story-led letters directly.
- Callback effects cannot be measured with three applications; the spec measures usability and rework instead, and callbacks are watched over time.

## Related

Spec *Application documents*; spikes 0011 (#290) and 0013 (#301); hypotheses H19, H22, H23; P1, P5.
