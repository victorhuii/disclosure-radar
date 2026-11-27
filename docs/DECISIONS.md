# Design choices

Disclosure Radar — implementation rationale and tradeoffs.

| Choice | Why it fits this project | Cost or boundary |
| --- | --- | --- |
| Separate reporting, filing and retrieval dates | Represent the delay between an economic position and a public observation. | A filing is not a real-time purchase feed. |
| Compare returns only within compatible groups | Keep period, currency and measurement-basis differences visible. | Incomplete reported performance cannot identify the most profitable trader. |
| Partial excerpts with source links | Make a small reproducible local example inspectable. | Missing rows cannot imply full-portfolio exits, additions or consensus. |

## Evidence and scope

Sourced partial excerpts; disclosure delays and missing dates remain visible. Delayed and partial public disclosures; no inferred real-time trades or verified personal profits.

Ownership: **Original implementation**. Attribution and source notices remain in the [README](../README.md).

See [architecture](ARCHITECTURE.md) and [portfolio notes](PORTFOLIO.md) for implementation details and existing evidence. This documentation update does not add a new benchmark or training run.
