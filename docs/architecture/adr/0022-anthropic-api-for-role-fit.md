# ADR-0022: Anthropic API for role fit

- **Status:** Accepted
- **Date:** 2026-11-27
- **Supersedes:** the provisional provider choice for role fit in ADR-0021; the provider-neutral interface and the later application-wide choice (H6) remain.

## Context

ADR-0021 chose Claude Haiku on Vertex AI for role fit, to reuse the existing keyless Google access and keep processing in the EU. In practice, a new Google Cloud project has no quota for partner models: every call returned 429 `RESOURCE_EXHAUSTED`, and a quota request was declined until the project and its billing account have more history.

The candidate already uses Claude directly with Anthropic. For personal use, EU processing is not required, and a key stored as a secret is acceptable.

## Decision

- Role fit calls Claude Haiku through the **Anthropic API**, with the key in the GitHub secret `KLARFLUX_ANTHROPIC_API_KEY`.
- Usage is paid from **prepaid credit** in the Anthropic console; a monthly spend limit there is the hard cost cap, in addition to the cap per run (ADR-0007).
- The provider is configuration (`KLARFLUX_AI_PROVIDER`, default `anthropic`); the Vertex AI adapter stays available.
- The Google Cloud changes made for Vertex AI are rolled back: the model role is removed from the service account, the API is disabled and billing is unlinked from the project.

## Alternatives considered

- **Wait for Vertex AI quota** — keeps ADR-0021 intact, but delays role fit by days with an uncertain outcome.
- **Gemini on Vertex AI** — the probed models were not available to the new project.

## Consequences

- A secret with spending power exists; it is limited by prepaid credit and the monthly limit, and can be rotated in the console.
- Processing is no longer explicitly in the EU; the candidate accepts this for personal use.
- The service account keeps only the access it had before: reading the alert buffer, writing the sheet and reading the target picture.
- Related: ADR-0007, ADR-0020, ADR-0021; hypothesis H6.
