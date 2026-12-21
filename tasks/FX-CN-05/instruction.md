# FX-CN-05 — date_folds

Fit an expanding ridge regression at each fold's first validation open. Use decision dates
as groups. Include every past sample whose five-session T+1 to T+6 open return has matured strictly
before the fit date. Validate from date through end inclusive. Report sample IDs in input order,
slope and holdout forecasts. Regress response on close return feature, no intercept, minimizing mean
squared error plus 0.02 times squared slope. validation_shock=True adds 0.5 to validation responses.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: cutoff train validation slope forecast folds ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/fold_dates.py::partition, modules/fold_model.py::training.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
