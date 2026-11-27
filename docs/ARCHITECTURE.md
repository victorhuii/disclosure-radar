# Architecture

Source-aware institutional and insider disclosure research with explicit reporting dates and comparable return groups.

## Data flow

```mermaid
flowchart TD
    n0["Public reference sources or cached excerpts"]
    n1["Date and coverage normalization"]
    n2["SQLite research records"]
    n3["Comparable-period return groups"]
    n4["Local watchlist and source-linked UI"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
    n3 --> n4
```

## Source map

- [radar/providers.py](../radar/providers.py)
- [radar/parsers.py](../radar/parsers.py)
- [radar/store.py](../radar/store.py)
- [radar/performance.py](../radar/performance.py)
- [radar/server.py](../radar/server.py)
- [web/app.js](../web/app.js)

## Evidence and boundaries

Sourced partial excerpts; disclosure delays and missing dates remain visible. Delayed and partial public disclosures; no inferred real-time trades or verified personal profits.

See [setup and recorded results](../README.md), [design choices](DECISIONS.md), and [portfolio notes](PORTFOLIO.md).
