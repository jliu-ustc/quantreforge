# FX-CN-07 — opening_auction

Audit independent, funded 100-share opening orders on index members. A suspension blocks both sides.
Reject buying at the upper limit and selling at the lower limit, using 0.00001 price tolerance.
The opposite sides remain executable. Use positive shares for buys, negative for sales, unsigned CNY
notional, 6 bp buy and 11 bp sell fees. Full fills only. Subsequent intraday touches cannot affect the
auction. Override flip_touches=True to toggle the later indicators.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: status fills shares amount position fees cash ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/execution.py::match.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
