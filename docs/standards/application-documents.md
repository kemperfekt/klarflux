# Standard: Application documents

- **Purpose:** How a CV and a cover letter for one posting are built and checked. Binding for the [spec *Application documents*](../specs/application-documents.md).
- **Version:** 1 (2026-12-18)
- **Basis:** [Spike 0014](../research/spikes/0014-cv-and-cover-letter-standards.md) (#317): sources, findings and the candidate's assumptions rated against them.
- **Changes:** only through the learning loop below; each change raises the version and is recorded in `CHANGELOG.md`.

## CV

1. **Analyse the posting first.** List requirements and weight each: **must** (explicitly required), **core** (central to the daily work, named in the role's summary or repeated), **nice** (optional). The role's core in one sentence.
2. **Proofs by weight.** Each must and core requirement is proven by concrete inventory entries in context → output → outcome form. Musts and the core get at least two proofs, ideally from different stations or from different topics in one station; nice gets at most one. A requirement without a proof is a gap and goes to the candidate as a question, never covered by wording.
3. **Order by relevance within a station.** The first line of each station states the station's role in terms of the posting; the most relevant proofs come first. Stations stay reverse-chronological.
4. **Posting's words where true.** A proof uses the posting's term for the same thing (e.g. "rollout" vs "go-live") when the inventory fact supports it.
5. **Progression.** Read top to bottom, the stations show why the next one followed, related to the posting's core. Lines that break the thread for this posting are dropped, not explained.
6. **Brevity.** Up to 3 pages; stations older than about ten years at 1–2 lines; no line without relevance to this posting except the frame (contact, education, languages).
7. **Sources.** Every line records its source: an inventory entry or the posting. Earlier applications are layout only.

## Cover letter

1. **Function: bridge.** The letter connects the posting's core to the CV's strongest proofs and adds what a CV cannot show: why this task, why now, what the employer gains.
2. **Structure** (follows S2): opening with the candidate's motivation for this task at this company, no stock opener and no paraphrase of the posting; two to three highlights from the CV, told as short stories (situation, what he did, result), each tied to a must or core requirement; perspective (what he wants to achieve in the role); closing in the candidate's words.
3. **Form.** One page. Form of address as in the posting. Prose in the candidate's voice (tone-of-voice guide by reference); no lists.
4. **Consistency.** Every fact in the letter is also in the CV or the posting; no new claims.
5. **Room for the candidate.** A personal note added by the candidate is expected and is not counted as rework.

## Relevance check

| Check | Pass when |
| --- | --- |
| Coverage | Every must and core requirement has at least two proofs, every nice at most one; gaps are listed as questions. |
| Weight | The share of CV lines that prove a must or core requirement is at least half of the experience lines. |
| Order | Within each station, the first two lines prove a must or core requirement where the station has such a proof. |
| Progression | A reader can say in one sentence per station why it leads to the next in terms of the posting's core. |
| Sources | 0 lines without a source; 0 lines from an earlier application. |
| Letter | Opening states motivation, not a paraphrase; each highlight maps to a must or core requirement and appears in the CV; one page. |
| Form | CV up to 3 pages; posting's form of address. |

The check is applied by the reviewer step and its result is handed over with the draft.

## Learning loop

1. The draft is frozen as its own file before the candidate edits ([spec](../specs/application-documents.md) behaviour 6).
2. After sending, the differences between frozen draft and sent version are sorted into kinds: missing proof, wrong weight, wrong order, progression, wording/voice, fact error, layout.
3. A kind that appears in two of three applications becomes a proposed change to this standard, filed with label `intake` and decided in the next spec round.
4. H22 and H23 are reviewed with the spec's three-application measurement.
