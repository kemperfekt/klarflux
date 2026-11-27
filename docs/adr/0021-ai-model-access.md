# ADR-0021: AI model access

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

ADR-0007 decided on pay-per-use AI with a budget cap and left provider and model choice for later. Role fit (ADR-0020) is the first use of AI in the daily run. Later uses — fine qualification, learnings and application documents — place higher demands, and that is where the choice of model makes a difference.

The candidate's experience so far suggests that models differ by task: Claude seemed stronger at matching requirements to experience, ChatGPT at stylistically appealing writing (hypothesis H6). Klarflux already authenticates to Google Cloud through workload identity federation (ADR-0017), without stored keys.

## Decision

### A provider-neutral interface

The code calls AI through one small interface: a task and its input go in, a validated answer comes out. Provider and model are configuration per task class (P6), so that a provider can be added or replaced without changing the callers.

### Provisional choice for role fit

Role fit uses the current small Claude model (Haiku) through Vertex AI on Google Cloud:

- access through the existing workload identity federation, without a new secret;
- the EU multi-region endpoint, so that processing stays in the EU;
- billing in the candidate's Google Cloud project, with a budget alert there and the system's own cap (ADR-0007).

This choice is provisional: for classifying role fit, current small models of all major providers are expected to be good enough.

### The application-wide choice is made where it matters

The choice of provider for the application as a whole is made when fine qualification and application documents are built, based on a blind comparison on the evaluation set (H6). Using two providers — for example one for matching, one for writing — is allowed if the comparison justifies it.

## Alternatives considered

- **Decide on one provider for everything now** — would fix the most important choice before the use case that decides it is built.
- **OpenAI for role fit now** — needs a new account, an API key as a secret and separate billing, without an advantage for classification.
- **Gemini on Vertex AI** — same infrastructure benefits; a valid alternative, kept open by the provider-neutral interface.

## Consequences

- Google Cloud setup gains three steps: enable the Vertex AI API, enable the Claude model in Model Garden, grant the service account permission to call models.
- Cost per run is recorded in the run log, as ADR-0007 requires.
- Hypothesis H6 is added to the register.
- Related principles: P6, P7, P8; ADR-0007, ADR-0017, ADR-0020.
