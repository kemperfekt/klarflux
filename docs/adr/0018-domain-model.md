# ADR-0018: Domain model

- **Status:** Accepted
- **Date:** 2026-11-26

## Context

Klarflux supports two questions in a job search:

1. **Does the job fit me?** The posting is checked against the candidate's search criteria. The answer decides whether to apply.
2. **Do I fit the job?** The posting's requirements are matched against the candidate's knowledge, experience and interests. The answer shapes the application documents.

The glossary names most of the parts, but the code so far knows only what retrieval needs: a posting with title, employer, location and link. Job alerts, the only source so far, deliver exactly that. Neither question can be answered from it.

Without an explicit model, two failure modes are likely:

- a posting with too little information is assessed anyway, and the result looks more certain than it is;
- the posting record grows with every later step until every step depends on every field.

The model must make such errors impossible by structure rather than by care, and it must allow a posting to be completed over time from further sources.

## Decision

### Entities

```mermaid
flowchart LR
    posting["Posting<br/>listing → complete"]
    target["Target picture<br/>search criteria"]
    inventory["Experience inventory<br/>knowledge, experience, interests"]
    jobfit["Job fit<br/>does the job fit me?"]
    mapping["Requirement mapping<br/>do I fit the job?"]
    application["Application<br/>CV + cover letter"]
    posting --> jobfit
    target --> jobfit
    posting --> mapping
    inventory --> mapping
    jobfit -- decision to apply --> application
    mapping --> application
```

| Entity | Holds |
| --- | --- |
| **Posting** | What the posting says, and nothing about what the candidate thinks of it |
| **Target picture** | The candidate's search criteria: role hypotheses, limits and preferences |
| **Experience inventory** | The candidate's knowledge, experience and interests: career stations and experience entries with verification status (ADR-0003) |
| **Job fit** | One posting checked against one state of the target picture: which limits and preferences are met, violated or unknown, red flags, reasoning |
| **Requirement mapping** | One posting's requirements matched against one state of the experience inventory: evidence and gaps per requirement |
| **Application** | Refers to the job fit and the requirement mapping it is based on; consists of a **CV** and a **cover letter**, each its own entity |

Job fit and requirement mapping together form the **assessment** of a posting.

Each entity is its own record and refers to others by identifier. No entity embeds another. Process records that already exist, such as the review queue and the run log, follow the same pattern.

### The posting consists of information groups

A posting's content is organised in groups, each answering one kind of question:

| Group | Examples | Used by |
| --- | --- | --- |
| **Role** | Title, tasks, responsibilities, seniority | Job fit, requirement mapping |
| **Requirements** | Knowledge and skills, experience, languages, qualifications | Requirement mapping |
| **Working conditions** | Location, work model, workload, compensation, travel requirements, contract type | Job fit |
| **Work environment** | Company culture, leadership style, hierarchy, way of working (e.g. agility) | Job fit |
| **Employer** | Name, industry, size, employer profile (ADR-0014) | Job fit |

Every value in a group records its source (alert, posting text, employer website, answer from the employer, candidate) and the date it was added.

### A posting has two levels of completeness

| Level | Contains | Enough for |
| --- | --- | --- |
| **Listing** | Source, posting key, title, employer, location, link, dates | Coarse qualification |
| **Complete posting** | Every information group needed for job fit and requirement mapping is filled, or explicitly marked as *not stated* after it was looked for | Fine qualification, application |

The two levels are separate types. Fine qualification and application accept only a complete posting, so a listing cannot be assessed or applied to by mistake.

A listing is completed from the posting text and, where needed, from further research: the employer's website, an answer from the employer to the candidate's question, or the candidate's own knowledge. Klarflux may prepare a question to the employer; sending it is the candidate's action (P1).

### Completion adds, it does not overwrite

- Information from one source is not silently replaced by another. If sources contradict each other, both values are kept and the contradiction is visible.
- Unknown stays unknown: a missing value is empty, never guessed or defaulted. Unknown information never filters (P9); in a job fit it lowers coverage, not the score.

### Matching is judgement, and it learns

Job fit and requirement mapping are not keyword matching. They require an understanding of the requirement domain and the candidate's competence domain: which experience substantiates a requirement even in different words, which gaps are acceptable, which are not, and which conditions are red flags. This is the AI's part of the work (P4), and every result states its reasoning so that the candidate can check it.

The judgement improves from application to application:

- The candidate's feedback on a job fit or requirement mapping, and later the outcome of an application, are recorded with the result they refer to.
- From this, the AI proposes explicit learnings: acceptable gaps, red flags, equivalences between requirements and experience, weightings of criteria.
- A learning takes effect only after the candidate's approval (ADR-0008) and is stored as a readable record, so that what Klarflux has learned is visible, traceable and reversible. Nothing is learned implicitly.

### Results are tied to what they were based on

A job fit and a requirement mapping record which state of the posting and of the target picture or experience inventory they are based on. If either changes later, the result is marked as outdated rather than silently kept or silently recalculated.

### Rules come from the target picture

Coarse qualification rules (ADR-0013) translate limits and preferences of the target picture into keywords. A rule refers to the limit or preference it implements, so that a filtered posting can be traced back to a statement of the candidate.

### Validation at every boundary

Every record is validated by its model when it is written and when it is read (see the sheet contract). An invalid record is rejected as a whole, never used in part.

### Out of scope

- How the posting text is obtained: a separate decision (next ADR).
- Which information groups are required for completeness, in detail: decided by the stories that build fine qualification.
- The inner structure of CV and cover letter: decided when applications are built.
- Storage of the experience inventory: it stays where it is (ADR-0003).

## Alternatives considered

- **One growing posting record** with optional fields for text, assessment and application status — simple at first, but nothing prevents assessing a posting without information, and every step depends on every other.
- **One assessment for both questions** — mixes the decision whether to apply with the preparation of documents; a strong requirement match could hide a violated limit, and vice versa.
- **Completeness defined by the presence of a posting text** — a text can still lack essential information, such as compensation or work model, and information can come from other sources than the text.
- **Implicit learning** (fine-tuning or hidden memory of the AI) — the candidate could not see or correct what was learned, contrary to P1 and ADR-0008.
- **Defer the model until fine qualification is built** — coarse qualification rules and completion would be designed without knowing where they lead, and would likely be rebuilt.

## Consequences

- Retrieval and coarse qualification keep working with listings; the existing `Posting` model becomes the listing level.
- Fine qualification requires a complete posting, so obtaining posting texts becomes a prerequisite and the subject of the next ADR.
- In the glossary, *Assessment* now consists of *Job fit* and *Requirement mapping*; the glossary gains *Listing*, *Complete posting*, *Information group*, *Job fit*, *Work environment* and *Learning*.
- Learnings become an entity of their own, alongside rules; how they are stored is decided when fine qualification is built.
- The rule model gains a reference to the target picture once the target picture exists in the system; until then, rules carry their statement in plain words.
- Results can be repeated after the profile grows, and old results stay traceable.
- The sheet contract changes only when a story needs it.
- The model is a starting point: it is refined as fine qualification and applications are built, and a changed decision supersedes this record.
- Related principles: P1, P8, P9; ADR-0003, ADR-0008, ADR-0013, ADR-0014.
