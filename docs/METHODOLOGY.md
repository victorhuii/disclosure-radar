# Data methodology

## Identity and time

A manager label identifies a filing entity, not a person's brokerage account. Berkshire is an institutional book; Pershing, Greenlight, and Third Point may aggregate multiple vehicles. Vehicle-level annual returns are separately sourced and cannot be assigned to a filer's complete 13F book.

Each snapshot keeps `period_end`, `filing_date`, and `retrieved_at`. Reference pages do not provide verified filing dates, so those values remain null. A fresh retrieval does not turn September holdings into November trades. Source URLs and SHA-256 source hashes provide attribution and change evidence; a hash does not authenticate the source's factual accuracy.

## Source priority and coverage

The SEC adapter discovers recent filings through the submissions API and retrieves XML from the filing index. It considers two distinct original 13F periods and up to three recent original Form 4 filings per filer. This is a bounded recent feed, not a complete historical transaction archive. Form 4 owners must match the selected CIK; adding a fund does not automatically discover every executive's personal CIK. [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces).

When official snapshots are unavailable, a DATAROMA adapter saves at most five attributed positions per filer: the first three holdings and up to two additional positions showing provider activity. This selection is biased and intentionally incomplete. The original reported weights are retained; excerpt weights are not normalized to 100%. The app excludes quote columns and does not store full HTML or publish full source tables. [DATAROMA terms](https://www.dataroma.com/m/inc/tos.php), [help notes](https://www.dataroma.com/m/inc/help_notes.php).

The seeded reference excerpts cover September 30, 2026. They contain 5 of 30 reported Berkshire positions, 5 of 16 Pershing positions, 5 of 45 Greenlight positions, and 5 of 34 Third Point positions. These are counts of disclosed rows, not fractions of total portfolio value. They cannot establish full-portfolio consensus, concentration, exits, or total purchases.

The adapter labels provider activity separately. Provider `Buy` becomes “Provider: newly disclosed.” It is not an execution confirmation. A reference excerpt cannot trigger the app's inferred changes feed.

## 13F normalization and comparison

Only comparable long-share positions are included. Put/call rows and principal-amount rows are excluded. Duplicate CUSIP and share-class rows are aggregated using Decimal arithmetic. Modern XML values are treated as dollars; filings dated before January 3, 2023 use the historical thousands-of-dollars basis. Quantity and value remain decimal strings in storage to avoid binary rounding and JavaScript integer loss.

Two snapshots can produce a change only when they share the filer, both declare full comparable coverage, and their reporting dates are adjacent quarter ends. Share increases, reductions, newly disclosed positions, and no-longer-disclosed positions are descriptions of the snapshots. Splits, mergers, identifier changes, amendments, or reporting scope changes can explain those differences. They are not verified purchases/sales and do not establish price, execution date, realized profit, or cost basis.

Known 13F amendments are withheld and mark cached holdings as requiring review. Derived changes stay hidden while that flag persists through later source failures. An eligible successful SEC refresh can clear the flag. The app does not merge ambiguous amendment tables. [SEC 13F FAQ](https://www.sec.gov/rules-regulations/staff-guidance/frequently-asked-questions-about-form-13f).

## Form 4

Only original Form 4 non-derivative P/S transactions with matching acquisition/disposition codes are included. Awards, gifts, derivative transactions, and amendments are not presented as purchases/sales. Reported prices can be absent or refer to footnotes; quantity times reported price is a reported transaction value, never a gain. Footnote identifiers are retained, but the application does not interpret their full legal context. Check the filing source.

A detected Form 4 amendment suppresses the affected owner's cached transaction feed pending an eligible successful refresh. This conservative behavior can omit valid activity. [Form 4 instructions](https://www.sec.gov/about/forms/form4.pdf).

## Return comparisons

Records group on exact start date, end date, metric, currency, and fee basis. Rankings sort only the covered records inside that group. Missing observations are absent, never zero. Net-of-fee fund NAV returns are separate from gross returns and from public-company share-price returns. Greenlight observations cite manager-authored letters on third-party mirrors; no independent audit is claimed.

The seed has seven annual observations and four groups. The 2024 fund NAV group covers three vehicles; the 2025 group covers two. Berkshire has separate 2024 and 2025 share-price groups. Do not describe a group leader as the world's most profitable trader or claim the app discovered the underlying trading strategy. All seven sources and scope notes appear below and in `data/performance.json`.

## Access, failures, and cost

Requests are spaced by at least one second; bodies are capped at 8 MB with a 12-second network timeout. A SEC 403/429 activates a one-hour SEC circuit breaker. Reference results are cached in memory for 15 minutes; persistent snapshots survive restarts and source failures. There are no paid APIs, AI calls, broker integrations, push notifications, or unattended refresh after process shutdown.

November 27, 2026 verification: SEC HTTP 403; four successful reference requests; no refresh-level error. This demonstrates the fallback path, not successful live SEC ingestion. SEC parsing/discovery are checked with fictional fixtures and mocked HTTP responses. Browser access was unavailable. [Verification record](live-verification.json).

## Manual imports

The dashboard accepts a single original 13F information-table XML or original Form 4 ownership XML. The user supplies the source URL and filing date; 13F also requires quarter end and full/partial coverage. Manual records are labeled user-imported and are not independently source-authenticated. Only declare full coverage when the complete comparable table is present. XML declarations containing DTDs/entities are rejected, and input sizes and numeric fields are bounded.

Performance CSV columns must exactly match this order:

```csv
manager_id,vehicle,start_date,end_date,return_pct,metric,currency,fee_basis,source_url,source_note
```

Use a tracked manager ID, ISO dates, a completed period, an uppercase three-letter currency, an HTTPS source, and a finite percentage. `metric` is `fund_nav_return` with `net` or `gross` fees, or `share_price_return` with `not_applicable` fees. Imports validate all rows before writing, reject duplicate keys and more than 200 records, and update matching period/vehicle records. The template downloads existing sourced records; imported rows receive a user-imported note.

## Local security and retention

The app binds to 127.0.0.1, validates Host and write origins, requires JSON writes, and sends a restrictive content security policy. It serves only three fixed frontend files. Source downloads use an explicit host/path allowlist. This is a local single-user application without accounts or internet-facing authentication. Do not expose the server publicly without a separate deployment/security design.

SQLite stores snapshots, reported transactions, returns, source status, and watchlists under `runtime/`, which Git ignores. Export includes the current research state. Raw public HTML is not retained; XML source hashes are retained with parsed records. Source data and user-imported content are not covered by a blanket redistribution license.

## Reported return sources

- [Pershing Square Holdings NAV, 2024: 10.2%](https://pershingsquareholdings.com/wp-content/uploads/2025/07/Pershing-Square-Holdings-Ltd.-2024-Annual-Report-1.pdf). Manager-published annual NAV per-share return, including dividends and net of fees. Filer scope differs from this vehicle.

- [Pershing Square Holdings NAV, 2025: 20.9%](https://assets.pershingsquareholdings.com/wp-content/uploads/2026/02/18175039/Pershing-Square-Holdings-Ltd.-2025-Annual-Report.pdf). Manager-published annual NAV per-share return, including dividends and net of fees. Filer scope differs from this vehicle.

- [Greenlight Capital Partnerships, 2024: 7.2%](https://imonkey-files.s3-us-west-1.amazonaws.com/Greenlight%20Capital%20Q4%202024%20Letter.pdf). Manager-authored investor letter hosted on a third-party mirror. Net of fees and expenses; not independently audited here.

- [Greenlight Capital Partnerships, 2025: 9.0%](https://imonkey-files.s3-us-west-1.amazonaws.com/2025-24-Greenlight%20Qlet.pdf). Manager-authored investor letter hosted on a third-party mirror. Net of fees and expenses; not independently audited here.

- [Third Point Offshore Fund, 2024: 24.2%](https://assets.thirdpointlimited.com/f/166217/x/bc70b1b6dc/third-point-q4-2024-investor-letter_tpil.pdf). Manager-published full-year net return. No verified full-year 2025 figure seeded.

- [Berkshire Hathaway per-share market value, 2024: 25.5%](https://www.berkshirehathaway.com/2025ar/2025ar.pdf). Annual change in Berkshire per-share market value. Not investment-book returns or personal profits; kept separate from fund NAV rankings.

- [Berkshire Hathaway per-share market value, 2025: 10.9%](https://www.berkshirehathaway.com/2025ar/2025ar.pdf). Annual change in Berkshire per-share market value. Not investment-book returns or personal profits; kept separate from fund NAV rankings.
