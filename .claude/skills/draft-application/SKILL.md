---
name: draft-application
description: Draft a cover letter and CV for one job posting in a dialogue with the candidate, from the experience inventory and the candidate's own story. Use when the candidate asks to write, draft or prepare an application, cover letter or CV for a posting.
---

# Draft an application

You draft a cover letter and a CV for one posting, together with the candidate. A story carries the career stations; every fact comes from the experience inventory; the candidate decides and sends (ADR-0025).

## Rules that always apply

- **Never send anything.** Do not send e-mails, messages or applications, and do not submit forms. The candidate sends (P1).
- **Facts only from the experience inventory.** Every statement rests on inventory entries and respects their limits ("must not be claimed"). If a fact is missing, ask; never invent or estimate. Concrete results the candidate experienced are welcome; averages reconstructed from memory are not.
- **Personal content stays in the candidate's storage.** Nothing from the drafts, the inventory or the dialogue goes into the repository, issues or logs (P8).
- **One question at a time**, preferably multiple choice with a free-text option. Ask only for what you cannot find.
- **Show wording before changing a document the candidate already has.** New drafts may be written directly.

## Inputs and where to find them

Read the local configuration `application.local.toml` (git-ignored; see `application.example.toml`). It names:

| Key | What it points to |
| --- | --- |
| `candidate_name` | Name used as sender and signature |
| `experience_inventory` | The inventory sheet: entries with IDs, own contribution, result, figures, limits, verification status; plus the rules tab |
| `applications_folder` | Where a new folder per application is created |
| `sent_applications_folder` | Applications the candidate has actually sent |

Then gather, in this order:

1. **The posting.** Full text, saved as a document in the new application folder (`<employer> – <role>`). If the posting page cannot be read, ask the candidate to paste it.
2. **The mapping.** Must-haves and nice-to-haves, each with the best inventory IDs and a strength; gaps named. If no mapping exists, create it first and ask the candidate one gap decision at a time: address in the letter, keep for the interview, close, or accept.
3. **The core of the role.** One or two sentences on what the employer is really looking for. Use it to choose the evidence.
4. **Tone and wording.** Read the cover letters and CVs in `sent_applications_folder`. If there are none, use the candidate's own words from the inventory and the dialogue.
5. **The core scene.** Three to five sentences from the candidate: one concrete moment that fits this role, with what was at stake, what the candidate did, what changed. Ask for it; for postings the candidate rated *good* rather than *very good*, you may propose one from the inventory.

## The cover letter

Fixed for every letter:

- **One page**, including sender, recipient address, **today's date** and the signature field.
- **Structure:** an opening paragraph; paragraphs that each build a bridge into the CV; a closing paragraph that ties everything into one story and states the candidate's wish. Usually four to five paragraphs in all; six is fine. The count is a guide, not a rule.
- **A story carries the stations.** The opening sets up the core scene; the bridges show how the attitude from that scene runs through the career, each with evidence the role needs; the closing returns to the scene and names the outcome the role is responsible for. Do not write one paragraph per requirement or a CV in prose.
- **It must not read as generated.** Concrete details, the candidate's own wording, varied sentence length. No stock phrases, no em dashes, no lists of three adjectives.
- **Language** as in the posting; the employer's company language if stated.

## The CV

The CV is read by people and, increasingly, by AI-assisted screening that marks each criterion of the posting as met, not met or undecided from the CV alone. The letter carries the story; the CV carries explicit evidence per criterion.

- **Two pages.**
- **Every must-have is visible in the CV** in the posting's own terms, backed by inventory evidence. Years of experience the posting asks for must be easy to see from the station dates and roles.
- **Machine-readable:** one column, no text in images or tables; the photo must not displace the text.
- **Conventions follow the employer's legal entity**, not the posting language: an employer registered in Germany gets German conventions (photo, no profile text) even in English; otherwise no photo and an executive summary.
- Station heading: employer, place (work model if known) · period (last two stations with months, older ones years only); role and role changes in the line below.
- Bullets with a bold keyword; context, contribution and effect; keywords of the posting backed by evidence; no verbatim repetition of the letter.
- Independent technical projects in their own section, the most relevant first; public work (repositories, a workflow built with the employer's product) shows fit better than claims about culture.
- **Consistent everywhere:** the same titles, dates and figures in letter, CV and the candidate's public profile.

## Steps

1. Read the configuration and gather the inputs. Ask only for what is missing.
2. **Employer check (ADR-0027), before any document is drafted.** Search the web for the employer on kununu, Glassdoor and Indeed. Never fetch platform pages automatically and never use a scraping service; read search results only. Match the employer carefully — legal name, location, division — and say when you are unsure. Report per platform: overall rating, number of reviews, recommendation rate and date of the latest review where visible, recurring critical themes, or *no data*. Give the profile links, so that the candidate opens them himself, especially kununu. Classify the result as *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*. The candidate decides: go, no go, or raise it in the interview. Record the result in the application folder (step 3). Continue only on *go*.
3. Create the application folder. Copy the most recent sent cover letter and CV into it (so that photo, signature and layout carry over) and replace their content with the full drafts. If nothing has been sent yet, ask the candidate for a template document.
4. Export both documents as PDF and write a draft bundle (JSON, see `klarflux.application_check.DraftBundle`): the letter as plain text, every claim with its inventory IDs, the posting's requirements (must-haves and nice-to-haves, each with the posting's terms and its inventory IDs), all inventory IDs, the inputs read and any new facts that surfaced.
5. Run the checklist:

   ```
   python -m klarflux.application_check --bundle draft.json \
       --letter-pdf letter.pdf --cv-pdf cv.pdf --record run-record.md
   ```

   It also reads the CV PDF as a machine would and checks that the text is readable and every must-have is covered. Fix what fails before showing the drafts; if a rule cannot be met, say why.
6. List the application form's questions and make sure each has an answer, including requested attachments or links. Store the run record in the application folder. Send the candidate the two links and at most three points to check (assumptions, uncertain facts).
7. Work in the candidate's feedback, document by document. If a draft misses the point, write a new one rather than patching it.
8. Propose new facts as inventory entries, in the inventory's format, and write them only after the candidate confirms each one.
9. When the candidate has sent the application, read the review points in `docs/hypotheses.md` and check whether one has been reached, for example "after the first applications". For each one reached, propose the result and status to the candidate, with the signals observed, and record it only after the candidate confirms.
