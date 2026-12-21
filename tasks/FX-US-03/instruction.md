# FX-US-03 — year_high

At each decision close use up to 252 consecutive observed session highs ending today,
right aligned with calendar. Use the first observation's share unit. Multiply each raw price by
all split factors through its date including that day (zero-based index into highs). Exclude dividends.
Report adjusted current close, 252-session adjusted maximum high, their ratio and descending rank
(1 plus count strictly higher). With fewer sessions high, ratio and rank are null. split=True inserts
a two-for-one split at index 126 of the first full unsplit history and rebases subsequent raw quotes.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: price sessions high ratio rank coverage ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/price_basis.py::current_price, modules/high_ratio.py::window_high.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
