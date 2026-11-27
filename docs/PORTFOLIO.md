# Disclosure Radar

**A local research dashboard that connects institutional stock disclosures with sourced, comparable investment performance.**

[GitHub repository](https://github.com/victorhuii/disclosure-radar) · [Run instructions](../README.md#run-locally) · [Methodology and source links](METHODOLOGY.md)

![Disclosure Radar overview: 4 tracked filers, 20 excerpt positions, 7 reported return records](assets/cover.png)

## Website project card

**Title:** Disclosure Radar

**Description:** Track sourced institutional holdings, inspect reported insider purchases and sales, and compare historical vehicle returns on the same basis. Built with Python, SQLite, and vanilla JavaScript, with clear source dates and visible data gaps.

**Tags:** Python · SQLite · JavaScript · Financial data · Data provenance

**Link:** https://github.com/victorhuii/disclosure-radar

**Cover image:** [cover.png](assets/cover.png), 1280 × 640. [Vector version](assets/cover.svg).

## Problem

Investor trackers often blur the distinction between a disclosed position and an executed trade. They can also compare fund returns, stock returns, and personal profits as though they were the same measurement. I wanted a small research tool that makes those boundaries visible while keeping the workflow simple.

## What I built

The app has three views: Investors, Disclosures, and Sources & import. Select a reporting group, inspect a filer, search its available positions, and save a local watchlist. The disclosures view separates adjacent-quarter share changes from reported Form 4 purchases and sales. The source view shows connector errors and accepts downloaded XML or a sourced performance CSV.

The initial dataset tracks Berkshire Hathaway, Pershing Square, Greenlight Capital, and Third Point. It contains twenty attributed partial reference positions and seven annual performance observations. The figures below use those checked-in records. They are generated evidence graphics, not browser screenshots.

## Compare returns without mixing measurements

A ranking uses an exact period, currency, fee basis, and metric. The default 2025 net USD fund NAV group covers two vehicles: Pershing Square Holdings at 20.9% and Greenlight Capital Partnerships at 9.0%. Berkshire's share-price return stays in a separate group. Missing observations remain missing. This is a comparison within a small sourced sample, not a claim to identify the most profitable people worldwide.

![2025 reported fund NAV returns: Pershing Square Holdings 20.9%, Greenlight Capital Partnerships 9.0%, two of four tracked filers covered](assets/reported-returns.png)

[PNG](assets/reported-returns.png) · [SVG](assets/reported-returns.svg). Generated from [performance.json](../data/performance.json), which includes each report or investor letter and its scope note. Manager-reported returns are not independently audited by this project.

## Make incomplete coverage visible

A secondary source provides at most five attributed holdings per filer. These excerpts are useful for browsing, but they cannot support a complete portfolio reconstruction, cross-manager consensus, or inferred trade feed. The parser keeps original reported weights and labels provider activity separately.

![Reference excerpt row coverage: Berkshire 5 of 30, Greenlight 5 of 45, Pershing 5 of 16, Third Point 5 of 34](assets/excerpt-coverage.png)

[PNG](assets/excerpt-coverage.png) · [SVG](assets/excerpt-coverage.svg). Row counts from [reference-excerpts.json](../data/reference-excerpts.json), with links to the corresponding DATAROMA reference pages. Counts are not portfolio-value coverage.

## Keep dates separate

The app displays the holdings date, filing date, and retrieval time independently. Reference excerpts have no verified filing date, so the UI says “Unavailable.” Retrieving a September snapshot in November does not establish a November purchase.

![September 30 holdings date, unavailable filing date, and November 27 retrieval date shown separately](assets/disclosure-timing.png)

[PNG](assets/disclosure-timing.png) · [SVG](assets/disclosure-timing.svg). The 58-day interval describes these saved records; it is not a benchmark for SEC filing delay. Execution dates and cost basis remain unknown.

## Engineering decisions

- **No runtime dependencies or paid APIs.** Python's standard library handles HTTP, XML, Decimal arithmetic, and SQLite. The frontend uses plain HTML, CSS, and JavaScript.
- **Conservative comparisons.** Only adjacent complete 13F share tables can generate changes. Partial excerpts and ambiguous amendments cannot. Corporate actions remain a caveat even for eligible comparisons.
- **Failure-aware refresh.** Background jobs retain last-known snapshots, show source errors, space requests, and stop SEC retries for an hour after 403/429 responses.
- **Explicit provenance.** Source URLs, source hashes, retrieval timestamps, reporting periods, and coverage labels travel with records. Manual imports remain labeled user-supplied.
- **Low operating cost.** One local process and database, no AI calls, no broker account, and no hosted infrastructure required. The scheduled job runs only while the app is running.

```mermaid
flowchart LR
    SEC[SEC submissions and XML] --> Parse[Validate and normalize]
    Ref[Small reference excerpts] --> Parse
    Import[User XML and CSV imports] --> Parse
    Parse --> DB[(SQLite snapshots and provenance)]
    DB --> Groups[Comparable return groups]
    DB --> UI[Local three-view dashboard]
    Groups --> UI
```

## Validation and practical limits

18 Python tests cover parsers, source handling, grouping, persistence, amendments, imports, and local HTTP behavior. Four JavaScript tests check rendering, search/watch filters, escaping, and failure recovery. JavaScript syntax checks also pass. Test fixtures are fictional and separate from the real seed records.

The live connector check on November 27, 2026 reached all four reference pages. SEC returned HTTP 403, and its circuit breaker activated as designed. That confirms the reference fallback path; successful live SEC ingestion remains unverified from this environment. The SEC parsing/discovery checks use fixtures and mocked responses. Browser access was unavailable, so there are no verified app screenshots or browser visual-QA claims. See [verification details](STATUS.md) and [the live source record](live-verification.json).

This app cannot expose actual real-time expert trading, true personal gains, short books, or complete portfolios. It does not place trades or recommend stocks. The useful result is a traceable research workflow with explicit limits on what the data can prove.

## Two-minute demo

1. Run `python3 -m radar.server --offline` and open `http://127.0.0.1:8767`.
2. On Investors, review the 2025 net USD fund NAV group. Switch to 2024 to see a different covered sample.
3. Select a filer and show its date labels, partial coverage, source link, and saved holdings excerpt.
4. Search a stock, save it to the watchlist, and enable the watched-only filter.
5. Open Disclosures to explain why partial data creates no inferred trade events. Open Sources & import to show the XML and CSV workflows. Restart without `--offline` to check current source availability.

## Resume copy

Built a Python and SQLite investment research dashboard with sourced holdings, comparable reported returns, persistent watchlists, and XML/CSV ingestion. Added rate-limited connectors, amendment safeguards, explicit data provenance, and 22 automated tests.

## Asset and reuse notes

All four figures are available as PNG and SVG under `docs/assets/`. Recreate them with `python3 scripts/portfolio_assets.py` after installing `requirements-assets.txt` in a development environment. Matplotlib is only needed to regenerate figures; the app itself needs no packages.

Keep the captions and source attribution when reusing financial figures on a portfolio site. Third-party data keeps its original ownership. The reference excerpts follow [DATAROMA's small-portion attribution terms](https://www.dataroma.com/m/inc/tos.php); the project does not grant a license to redistribute entire source datasets.
