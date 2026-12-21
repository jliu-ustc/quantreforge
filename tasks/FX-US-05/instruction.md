# FX-US-05 — forecast_pipeline

For one stock, forecast next close returns from 20-session risk. Use the first boundary rows
for training, with responses matured by the first forecast close. Fit the median of observed training
features, impute missing values, center by the filled training mean and divide by its population
standard deviation (one if constant). Apply the same transform to validation. Regress training responses
on transformed risk by mean squared error plus 0.02 times squared slope, without intercept. Override
validation=x to replace all holdout features by a finite value in [0, 1000000].

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: median center scale beta transformed forecast ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/features.py::split, modules/validation.py::fit_sample.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
