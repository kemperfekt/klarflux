# Synthetic test candidate

- **Purpose:** The fictional candidate that tests, examples and demos use instead of real data.
- **Status:** Current
- **Date:** 2026-12-08 (last change)

Tests, examples and demos use this fictional candidate only (ADR-0011). All people, employers and places are invented; web addresses use reserved example domains (`example.com`, `.example`). Real personal data never appears in the repository.

## Candidate

| Attribute | Value |
| --- | --- |
| Name | Mara Beispiel |
| Target role | Product manager or product owner in B2B software, including head-of-product roles |
| Location | Lives in Musterstadt; does not want to work in Fernstadt |
| Work model | Prefers remote or hybrid; on-site in Musterstadt is acceptable |
| Excluded | Internships and working-student positions |

## Fixtures

The fixture files in [`tests/fixtures/synthetic/`](../../tests/fixtures/synthetic/) describe her search in the shape of the [sheet contract](../architecture/sheet-contract.md):

| File | Content |
| --- | --- |
| `sources.json` | Source register: an alert label, an ATS board, a career page and a portal that is not supported yet |
| `rules.json` | Coarse qualification rules derived from the attributes above, plus one proposed rule that is not applied |
| `findings.json` | Postings as found per source, with the text used for rule matching; one posting is found in two sources |
| `postings.json` | The expected posting inventory after deduplication and coarse qualification |
| `alerts/` | Alert buffer files: two LinkedIn job alerts (one posting appears in both), a message from an unsupported sender and a LinkedIn message without postings |

## Cases covered

| Posting | Case | Expected outcome |
| --- | --- | --- |
| `p01` | Fits, mentions hybrid work | passed, marked by `remote-or-hybrid` |
| `p02` | Fits, location unknown | passed, marked by `remote-or-hybrid` (unknown information never filters, P9) |
| `p03` | Internship | filtered by `no-internship` |
| `p04` | Not a product role | filtered by `product-role` |
| `p05` | Fits, matches only the proposed rule | passed, not marked (proposed rules are not applied) |
| `p06` | Located in Fernstadt | filtered by `not-fernstadt` |
| `p07` | Fits, on-site only | passed, not marked |
| `p08` | Found in two sources | stored once, passed |
| `p09` | Working-student position with a product title | filtered by `no-internship` |
| `p10` | Head-of-product role | passed |

How rules match text (for example whole words or case) is defined by the coarse qualification story; the fixtures avoid borderline matches until then.
