# Spec: Approaching companies

- **Purpose:** Spec for the channel *Approaching companies*.
- **Status:** Approved by the owner on 2026-12-17 (#305)
- **Date:** 2026-12-17
- **Stage:** Approaching companies, a second channel next to [finding postings](finding-postings.md). It reuses the role profile, the sources, the employer check, the review page and the experience inventory; it adds no second application.

## Problem

The candidate's career follows one thread, the interface between customer, product, technology and business, through changing roles. It is not a ladder within one role. A posting describes a predefined role, and the first screen compares the CV against that role. A non-linear CV loses that comparison even when the candidate meets the requirements (H19).

Baseline (2026-12-17): of 13 applications sent since 2026-11-23, 8 were rejected without a reason, mostly 4 to 8 days after sending, which points to the first CV screen. There were 2 interview offers. The one process still running is at a scale-up after its Series A that needs people who make its technology work at the customer: there the candidate's combination met a stated problem. A second scale-up at the same stage, which needs exactly this, rejected him for a posting whose cut he did not match.

Two limits of the posting channel follow:

- **Too late.** By the time a posting exists, the role is cut and the screen is keyword-based. The person who owns the problem rarely sees the candidate.
- **Wrong frame.** The candidate's value is the combination of abilities for a situation (scaling delivery, bringing a product to market, making customers succeed), not a match to one title.

## Goal

The candidate talks directly to the people who own a problem he can solve, at companies whose current situation needs his combination of abilities, before a posting exists or alongside one. The system finds these companies, explains why now, names the function to address and prepares a short message. The candidate decides and sends it himself (P1).

## Company profile

The company profile is a new section of the candidate's role profile document (ADR-0020, ADR-0033), next to roles and exclusions. There is one profile for both channels.

| Segment | Fits when | Typical entry |
| --- | --- | --- |
| **S1 Scale-up** | Own B2B software product (preferably AI or cloud), delivered to customers, Series A or later and now scaling. Regions: Europe (including France), USA, Israel, Canada. | Head of Customer Success, Delivery, Solutions or Operations; a founder at small size |
| **S2 Established product company** | Small or mid-size company with its own B2B software, SaaS or AI product, or services around such products; existing business that can pay the candidate's salary band; agile development. | Head of Product, Delivery or Customer, managing director |
| **S3 AI entry** | Company that builds AI products, where the candidate would take a technical entry role at lower pay to grow into it (H21). Direct approach only: no postings are searched for S3, and the rules of the finding spec stay unchanged. The cut of the role and the pay are clarified in the conversation. | Engineering or team lead |

Exclusions that apply to all segments:

- Before Series A, founding roles and first hires who build a function alone (job preferences).
- Employer red flags from the employer check: heavy financial pressure (high debt, shortage of money) and recent layoffs (ADR-0028). A financial investor or private-equity owner alone is not a red flag.
- No agile development. Signal: the careers page lists project managers but no product owners or agile roles.
- Not reachable: no employment from Germany possible, or on-site and hybrid work beyond the drive-time limits of the finding spec; unbounded travel.

## Behaviour

1. **Why now.** A company is proposed only with at least one dated, public signal that it has the problem now. Signals: a funding round in the last 18 months; open roles in customer success, implementation, solutions, onboarding or pre-sales (delivery is being scaled); expansion into the German-speaking market (office, German-language postings), where a German-speaking candidate is an advantage; first enterprise customers or a product launch; a change in the leadership of a customer or product function. Each signal is shown with its date and link.
2. **Discovery.** Once a week, a session searches public sources against the company profile with fixed rules: funding news, the public job boards of supported providers (Ashby, Greenhouse, Lever), careers pages. Platforms whose terms forbid automated access (LinkedIn, Crunchbase, review platforms) are not queried (spike 0004). It proposes at most 10 new companies per week. Deterministic parts, such as counting open roles by kind on a job board, move into code once the pilot recommends the channel (P4).
3. **Employer check first.** Every company is checked as in ADR-0028 before it is proposed. A red flag means it is not proposed; it is listed with the reason.
4. **One register.** Proposed and decided companies are kept in one register with the same employer key as postings: segment, signals, situation hypothesis (one sentence: which problem, why him), function to address, entry route, status and the candidate's reason. Employers from the network spike (#296) enter the same register with the entry route *contact exists*, as a marker without a name (ADR-0016).
5. **Review, one company at a time.** On the review page each company shows segment, signals, situation hypothesis, function to address, entry route and its open postings, if any. The candidate decides *approach*, *watch* or *dismiss*, with a reason. Reasons that recur become rules in the company profile after his approval (P9).
6. **Link to postings.** A company in the register with a readable job board is proposed as a source in the source inbox (ADR-0024). Its postings carry the marker *target company* on the shortlist; the rules of the finding spec apply unchanged. When the candidate applies to such a posting, the approach goes to the problem owner in parallel or before.
7. **Message.** For *approach*, the session drafts one message per company, one at a time: the company's situation in one sentence, the problem the candidate solves, one proof from the experience inventory, one question for a short call. At most 120 words, in the company's language and form of address, no self-description padding. The candidate edits it and sends it himself by LinkedIn or e-mail. The system sends nothing (P1, ADR-0008).
8. **Person.** The system names the function and gives a people search link for it; the candidate picks the person. Names of contacts are not stored in the register, the run, prompts or the repository (ADR-0011, ADR-0016).
9. **Positioning.** A one-page, problem-led profile tells the thread (customer, product, technology, business) as the value and is offered with the message instead of a CV. It is built once from the experience inventory under the spec for application documents.
10. **Tracking.** Each approach is an entry in the candidate's private application tracking with the status sent, reply, call or closed. No reply after 14 days: one follow-up, then closed. After a rejection on a posting, the company stays eligible; the approach then goes to another function than the one that screened.

## Metrics

Measured in a pilot of 20 approached companies, at most 4 weeks:

| Metric | Target | Baseline |
| --- | --- | --- |
| Proposed companies the candidate marks *approach* or *watch* | at least half | no series yet |
| Approaches that lead to a call or meeting | at least the interview share of applications | 2 of 13 applications |
| Candidate time per company, review and message | at most 10 minutes | none |
| Approached companies with a red flag found later | 0 | none |
| Claude API cost | within the monthly cap | within cap |

## Acceptance criteria

- **Given** a company without a dated signal from the last 18 months, **when** discovery runs, **then** it is not proposed.
- **Given** a company with an employer red flag, **when** it is checked, **then** it is not proposed and listed with the reason.
- **Given** a company with a readable job board marked *approach* or *watch*, **when** the review ends, **then** its board is proposed in the source inbox and its postings carry the marker *target company*.
- **Given** a company marked *approach*, **when** the message is drafted, **then** it has at most 120 words, one proof from the inventory, one question, no contact name stored, and nothing is sent by the system.
- **Given** the pilot of 20 companies, **when** it ends, **then** the metrics are reported to the owner with a recommendation to keep, adapt or stop the channel.

## Decisions

- **S3 scope** (owner, 2026-12-17): segment S3 is served by direct approach only. The finding spec's wildcard and forward deployed rules stay unchanged; the cut of an entry role is clarified in the conversation.
- **Network** (owner, 2026-12-17): the candidate's network belongs to this channel as a further source of companies, next to discovery. Spike 0012 (#296) is aligned with this spec; its method is open (see *Open points*).

## Order and freeze

The pilot runs in sessions without code and without changes to the daily run, so it does not touch the stage under freeze. Code (register tab, source marker, signal counting) is built only after the pilot recommends the channel and the finding spec meets its metrics.

## Open points

- **Network data.** It is not yet known which data the candidate's LinkedIn network yields; today the employer of a contact is not visible to him. How network employers enter the register is decided after he has checked this.

## Out of scope

- Sending messages or connection requests by the system.
- Storing names of contacts.
- Mass outreach: every message is written for one company.
- Companies before Series A.

## Related

P1, P4, P9; ADR-0008, ADR-0011, ADR-0016, ADR-0020, ADR-0024, ADR-0028, ADR-0033; spike 0004, spike 0012; H19, H20, H21; #296.
