# ADR-0008: Human approval for decisions

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

Candidate feedback should continuously improve the assessment. Rules, however, determine what the candidate gets to see at all; automatically learned rules risk silently narrowing the search. Actions with external effect (applications, contacts) must never happen without the candidate.

## Decision

The agent turns feedback into **rule proposals**. A rule takes effect only after the candidate approves it; approved rules are visible in the sheet. Rules are classified as *hard exclusion* or *soft weighting*.

The agent has no capability for external actions: it cannot send applications or messages. Permissions are limited to what is needed (P1).

To prevent over-filtering (P9), a small, labelled share of suggestions lies outside current rules, and the system warns when the number of suggestions drops significantly, naming the rules that exclude most.

## Alternatives considered

- **Automatic rule adoption with later correction** — silent narrowing.
- **Weekly batched rule proposals** — slower learning without added safety.

## Consequences

Learning is slower but controlled and traceable. Rule history becomes part of the data model.
