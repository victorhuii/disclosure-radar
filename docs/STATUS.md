# Release status

First release completed November 27, 2026.

- Repository: https://github.com/victorhuii/disclosure-radar
- Desktop checkout: `/Users/vhui/Desktop/disclosure-radar`
- App: `python3 -m radar.server`, then http://127.0.0.1:8767
- Offline demo: `python3 -m radar.server --offline`

## Delivered

- Four tracked filing entities and a bounded add-CIK workflow.
- Twenty real attributed partial reference positions dated September 30, 2026.
- Seven sourced return observations, separated into four comparable groups.
- SEC submissions/XML adapter, 13F share normalization and adjacent-full-quarter comparisons, and original Form 4 non-derivative P/S parsing.
- Three-view frontend with search, profiles, watchlists, source errors, JSON export, XML imports, and performance CSV imports.
- Background refresh, caching, rate limits, SEC circuit breaker, and conservative amendment handling.
- README, methodology, portfolio case study, GitHub copy, and four generated figures in PNG and SVG.

## Verification

- `python3 -m unittest discover -s tests -v`: 18 passed.
- `node --test tests/frontend.test.cjs`: 4 passed.
- `node --check web/app.js`: passed.
- The amendment test starts with an actual eligible quantity change, then verifies suppression and persistence through a later blocked refresh.
- Live refresh: four reference requests succeeded; SEC HTTP 403 activated its one-hour cooldown; existing snapshots remained available. [Recorded results](live-verification.json).
- Generated portfolio figures were visually inspected. They are data graphics, not app screenshots.
- Browser access host unavailable. Browser layout and interactive visual QA remain unverified; frontend tests use a minimal DOM harness.
- CI workflow is configured in `.github/workflows/checks.yml`; consult GitHub Actions for its current remote status.

## Boundaries

This release monitors delayed public disclosures, not actual real-time trades or personal profit. SEC live success could not be verified from this network. Source blocks are visible and are not bypassed. Seeded excerpts are partial; filing dates remain unknown, and no changes or insider transactions are invented. Return coverage is deliberately small and vehicle-specific.

The server is local and single-user. It has no hosted deployment, user accounts, broker execution, paid APIs, AI calls, or always-on jobs after shutdown. Future expansion could add a verified-access SEC integration environment and separately sourced, consistently measured performance observations; those are not required for this bounded release.
