# FX-CN-04 — open_labels

At each T close record the scheduled T+1 and T+6 opens from the market calendar (holidays
excluded). Report adjusted exit / entry minus one, maturing at the exit open in local ISO format
YYYY-MM-DDT09:30:00+08:00. If either open is unavailable keep the dates but set valid=false and
return and maturity to null. drop_entry=True or drop_exit=True suspends the first decision's
specified endpoint.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: entry exit valid return maturity coverage ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/open_dates.py::endpoints, modules/open_return.py::outcome.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
