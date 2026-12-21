# FX-US-06 — risk_sleeve

Allocate a two-stock sleeve using daily sample covariance and expected returns over 20
sessions. Both matrix axes and forecasts have independent ID orders. Report them in symbols order.
Require exactly two unique IDs and one entry per ID on every axis and in forecasts. Otherwise return
rejected with null metrics. For accepted inputs maximize mean return minus twice variance with
nonnegative weights summing to one. Report risk as portfolio variance. Boolean overrides swap_rows,
swap_columns and swap_returns permute the respective labelled inputs. duplicate_id repeats a row
identifier and missing_id removes one forecast.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: status matrix means weights risk ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/risk_inputs.py::align, modules/risk_weights.py::optimize.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
