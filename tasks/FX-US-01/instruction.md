# FX-US-01 — listing_history

Each chronological row includes the security master mapping effective on its date.
Track a price chain per permanent security, across ticker changes. One issuer may have multiple
share classes. Report the previous observation ID and adjusted close / previous adjusted close minus
one, both null on first observation. Count series and linked rows. rename=True changes the first
security's ticker halfway through. On two-class samples reuse=True transfers its retired spelling
to the second security, keeping the first half of one series and the second half of the other.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: security ticker previous return series linked ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/listings.py::identify, modules/price_chain.py::series_key.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
