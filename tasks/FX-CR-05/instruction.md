# FX-CR-05 — rolling_fits

In a fresh per-log cache, fit once per distinct symbol, [start,stop) history, feature and
model version. Assign fit IDs from one in first-use order. Reuse the actual fit on repeat requests.
Predict next close return (move) from move or 20-day risk. Train on data indices start through
stop-1 paired with next-day move, forecast on stop. ridge minimizes mean squared error plus 0.02
times squared slope without intercept. damped halves that slope. Boolean overrides change_width,
change_feature, change_model and roll replay only the first two requests, modifying the second by
advancing start one day, using move, using damped, or shifting both endpoints one day respectively.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: hit fit_id prediction fit_count ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/rolling_sample.py::sample_key, modules/rolling_fit.py::fit_key.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
