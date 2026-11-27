# Disclosure Radar

Read PROJECT_SCOPE.md and docs/STATUS.md first. Keep this application factual, simple and low-cost.

- Never label quarterly position changes as real-time buys or infer true trader profits from 13F values.
- Keep holdings dates, filing dates, retrieval dates and performance periods separate.
- Source every real record. Synthetic tests must not become real investor data.
- Compare returns only within identical periods, currency, fee basis and metric groups.
- Partial reference excerpts cannot produce inferred additions/exits or full-portfolio consensus claims.
- Respect source access limits; no proxy or user-agent impersonation to bypass SEC blocks.
- Run python3 -m unittest discover -s tests -v and node --check web/app.js for code changes.
- Use simple lowercase commit messages and push each completed milestone.
