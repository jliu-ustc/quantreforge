# FX-CR-09 — utc_performance

Report net UTC close returns for a spot account including weekends and scheduled cash days.
Retain zeros and omit only nulls. With n valid days annualize compounded gross growth to power 365/n
then subtract one. Volatility is sample standard deviation times sqrt(365), zero for n=1. Sharpe uses
arithmetic daily mean times sqrt(365) divided by daily deviation, null for deviation <= 1e-14.
With no observations all three metrics are null. missing_day=True omits the second return,
one_day=True keeps only the first, empty_returns=True removes all and steady=True sets all to 0.001.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: valid net valid_days annual_return volatility sharpe ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/return_days.py::include, modules/performance.py::metrics.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
