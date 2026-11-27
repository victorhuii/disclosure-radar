# Disclosure Radar · project scope

Build a local research dashboard for disclosed institutional holdings, reported insider transactions, and sourced historical investment performance. Create a separate GitHub repository and Desktop checkout.

## First release

- Track Berkshire Hathaway, Pershing Square, Greenlight Capital and Third Point as filing entities; distinguish manager identities from personal brokerage activity.
- SEC submissions discovery, 13F XML ingestion and conservative quarter-to-quarter share-count comparisons. Reject ambiguous amendments and do not infer execution dates/cost basis.
- Form 4 XML parsing for reported non-derivative purchases/sales, with transaction date, filing date, ownership identity and source.
- A small cited DATAROMA reference excerpt (at most five positions per manager) as an explicitly secondary, partial source. No quote redistribution, full-table publication or fabricated filing dates.
- Background refresh while the app runs, rate limits, cached last-known results, visible source errors, timestamped activity and exports.
- Sourced manager-reported annual return records, segregated by period/currency/fee basis/metric. No universal best-trader or true dollar-profit claims.
- Plain browser dashboard with searchable holdings, investor profiles, a performance comparison, watchlists, source links and manual XML/CSV import.
- Automated parser, ranking, persistence and HTTP checks; README, data methodology, CI, portfolio Markdown and generated visuals.

## Honest constraints

13F reports are quarterly holdings disclosures, usually due within 45 days of quarter-end. Form 4 is generally due within two business days of a reportable transaction. Public data cannot reveal every trader's current holdings, private gains, cost basis or full strategy. A monitored filing feed is not a real-time trade feed.

SEC programmatic access currently returns HTTP 403 from this environment. The connector must expose that state and stop retrying aggressively. It must never silently replace real data with synthetic holdings. Local manual imports remain usable. Public reference excerpts are limited and attributed.

## Acceptance

The app runs without paid APIs or AI calls. Available public reference lookups work, blocked SEC access is visible, parsers are checked against synthetic fixtures, comparable rankings preserve source/period metadata, and all feature milestones are committed/pushed. Portfolio images are labeled according to provenance.
