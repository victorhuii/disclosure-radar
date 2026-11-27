# Disclosure Radar

<!-- project-navigation:start -->
[Architecture](docs/ARCHITECTURE.md) · [Design choices](docs/DECISIONS.md) · [Portfolio](docs/PORTFOLIO.md) · [Demo and deployment](docs/DEPLOYMENT.md) · [Recorded demo](https://disclosure-radar.pages.dev)
<!-- project-navigation:end -->

![Disclosure Radar — generated result figure](docs/assets/disclosure-timing.png)

*Generated result figure. Existing project evidence; this is not a browser screenshot.*

A local dashboard for institutional stock disclosures, reported insider transactions, and comparable historical investment returns.

[Portfolio case study](docs/PORTFOLIO.md) · [Data methodology](docs/METHODOLOGY.md) · [Verification](docs/STATUS.md)

![Disclosure Radar project overview](docs/assets/cover.png)

Find an investor, inspect a small sourced holdings excerpt, and compare reported vehicle returns within the same period and measurement basis. Every holding keeps its reporting date and source. Missing filing dates stay unknown.

## Run locally

Python 3.11 or newer. The app has no third-party runtime dependencies, API keys, paid services, or AI calls.

```sh
git clone https://github.com/victorhuii/disclosure-radar.git
cd disclosure-radar
python3 -m radar.server
```

Open **http://127.0.0.1:8767**. Stop with Ctrl+C. For a network-free demo:

```sh
python3 -m radar.server --offline
```

SQLite data and your watchlist live in `runtime/radar.db`. Use `--data /path/to/data` for another store, `--port 8768` for another port, or `--interval 1800` for a longer refresh interval. The server binds to loopback and is intended for one local user.

## What works

- Four tracked filers: Berkshire Hathaway, Pershing Square, Greenlight Capital, and Third Point. Add another SEC CIK from the dashboard.
- Twenty attributed reference positions, at most five per filer, from holdings dated September 30, 2026. These are **partial excerpts**.
- Seven sourced annual return records across four comparable groups. Fund NAV returns and Berkshire share-price returns stay separate.
- Search, investor profiles, persistent watchlists, source status, JSON export, XML imports, and performance CSV imports.
- SEC submissions discovery, 13F parsing, conservative adjacent-quarter share comparisons, and Form 4 purchase/sale parsing.
- Background refresh while the process runs, cached last-known data, rate limits, and amendment review flags.

## Data availability

**This is a disclosure monitor. Public filings cannot reveal all current trades or rank people by true personal profits.** 13F reports describe quarter-end holdings and are generally due within 45 days. Form 4 is generally due within two business days. Neither is a real-time brokerage feed. [SEC 13F FAQ](https://www.sec.gov/rules-regulations/staff-guidance/frequently-asked-questions-about-form-13f), [Form 4 instructions](https://www.sec.gov/about/forms/form4.pdf).

During the November 27, 2026 live check, SEC access returned HTTP 403. All four DATAROMA reference requests succeeded. The app exposes the block, retains cached records, and uses small attributed secondary-source excerpts. It does not bypass access restrictions. See [live verification](docs/live-verification.json).

The default 2025 net USD fund NAV comparison covers **two of four tracked filers**: Pershing Square Holdings at 20.9% and Greenlight Capital Partnerships at 9.0%. These are reported vehicle returns, not a global expert ranking. A vehicle's return does not measure the filer's entire disclosed stock book. [Source records](data/performance.json).

## Simple workflow

1. Select a comparison period and basis on **Investors**. Open a filer and inspect the holding dates, coverage, and source.
2. Search holdings or save stocks and filers to your watchlist.
3. Open **Disclosures** for eligible quarter-to-quarter changes and reported Form 4 transactions. The seeded partial excerpts deliberately produce no inferred trades.
4. Use **Sources & import** to review errors, import downloaded XML, or upload a performance CSV. Download the CSV template for the exact format.

Refresh runs at startup and every 15 minutes while the app is open. Manual refresh has a 60-second cooldown. Outbound requests are spaced at least one second apart; SEC 403/429 responses pause SEC attempts for an hour. Browser state polling every 15 seconds reads only the local database.

For SEC identification, optionally set `SEC_USER_AGENT` to your application name and a real contact you are authorized to publish. The default identifies this project and its public issue tracker. Access still depends on SEC policy and network conditions. [SEC fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).

## Verification

```sh
python3 -m unittest discover -s tests -v
node --check web/app.js
node --test tests/frontend.test.cjs
```

18 Python tests and 4 JavaScript tests pass. CI runs these checks without live source requests. Browser-based visual QA was unavailable in the build environment; the frontend tests exercise rendering and handlers with a minimal DOM harness. Portfolio images are generated data figures, not browser screenshots.

## Implementation

Python's HTTP server, SQLite, Decimal arithmetic, XML parsing, and vanilla JavaScript/CSS. Source adapters, parsers, persistence, ranking, and the HTTP/UI layer are separate modules. No package installation is needed to run the dashboard.

```text
radar/           parsers, providers, store, performance groups, local server
web/             three-view dashboard
data/            cited reference excerpts and reported return observations
tests/           fictional parser fixtures, HTTP checks, frontend checks
docs/            methodology, verification, and portfolio materials
scripts/         reference capture and reproducible portfolio figures
```

[DATAROMA](https://www.dataroma.com/) supplies the limited secondary excerpts. Its [terms](https://www.dataroma.com/m/inc/tos.php) permit small attributed portions; this project does not republish full holdings tables or quotes. Third-party data retains its original ownership. This is a research tool, not investment advice or an execution system.
