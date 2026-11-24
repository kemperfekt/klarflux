# Story map — MVP (retrieval and coarse qualification)

This map is the working basis for the backlog. Accepted stories are transferred to GitHub Issues; this file then links to them.

## Backbone

| # | Activity | Who |
| --- | --- | --- |
| 1 | Manage sources | Candidate names sources in the chat; Claude maintains the source register |
| 2 | Maintain coarse qualification rules | Candidate states rules in the chat; Claude formulates them and writes them after approval |
| 3 | Set up e-mail job alerts | Candidate sets up alerts following Claude's guidance; the system reads the Gmail label |
| 4 | Daily run | System, automatic; the candidate asks Claude in the chat for the status |
| 5 | Spot-check filtered-out postings | Claude shows random samples; the candidate confirms or flags them |
| 6 | Hand over to fine qualification | Postings that pass go to the review queue; the predecessor solution assesses them |

Interaction principle: the candidate works in dialogue with Claude; the sheet is the data store and can always be inspected, but never has to be edited by hand.

## 1 — Manage sources

### 1.1 Add a source

*As a candidate, I want to name a new source in the chat and have it added to the source register, so that it is included in the next daily run.*

- Given I name a source (e.g. an employer's career page), when Claude checks it, then Claude identifies the source type (e.g. Greenhouse, Ashby) and shows me the planned entry.
- Given I approve the entry, when it is saved, then the source is written to the register with status *active*.
- Given the source type is not supported yet, when it is saved, then the source is recorded as *not supported yet* with the reason, and not silently ignored.
- Given the source already exists in the register, when I name it again, then no duplicate is created.

### 1.2 Pause or remove a source

*As a candidate, I want to pause or remove a source in the chat, so that it is no longer queried without losing its history.*

- Given I ask to pause a source, when the next run starts, then the source is not queried.
- Given a source is paused or removed, then its postings and log entries remain unchanged.
- Given a source is paused, when I ask to reactivate it, then it is queried again from the next run.
- Every change is recorded with its date in the register.

### 1.3 Take over existing sources

*As a candidate, I want my existing sources from the predecessor solution's sheet to be taken over into the new source register, so that I do not start from scratch.*

- Given the existing source list, when it is migrated, then every source is classified as *supported*, *not supported yet*, *e-mail alert only* or *aggregator / duplicate*.
- Given the classification, when it is complete, then I receive an overview and approve it before any source is activated.
- The existing tabs remain unchanged; nothing is deleted or overwritten.
- Given postings already in the existing posting inventory, when they are found again, then they are treated as known and not reported as new.

## 2 — Rules for coarse qualification

To be refined when the MVP increment is planned. Agreed so far:

- An initial rule set is taken over from the predecessor solution's sheet and activated only after approval.
- Every rule is marked *must-have* or *nice-to-have*. A must-have filters a posting out only on a clear violation; a nice-to-have never filters but marks the posting and ranks it higher in the review queue. Unknown information never filters.
- Rules can be added, changed or removed in the chat at any time; changes take effect after approval and remain in the history.

## Later (not in the MVP)

Captured as coarse backlog items, refined only when an increment that includes them is planned.

- **Profile building:** Claude analyses CV and experience inventory and guides an exploratory dialogue to shape a target picture; rules are derived from it.
- **Fine qualification:** assessment core, decision and feedback in one step, employer profile.
- **Documents:** CV and cover letter composition from the experience inventory.
- **Coaching:** interview preparation and process guidance.
- **Compliance:** data protection (GDPR) and AI regulation obligations that apply once others use the system.
