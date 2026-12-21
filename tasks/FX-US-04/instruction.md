# FX-US-04 — disclosure_returns

For a panel financial disclosure, use the 120 open-to-open return pairs ending by fit_end
(the last pre-disclosure open). Fit stock = alpha + beta * market by least squares with intercept.
The benchmark averages valid returns of beginning members. Sum residuals over the five open intervals
from event decision T+1 to T+6. Any missing endpoint makes CAR null. Keep the decision quarter.
post_shock=True adds 0.01 to the first response return. drop_endpoint=True withholds the last one.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: alpha beta car quarter ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/event_sample.py::estimation, modules/abnormal.py::aggregate.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
