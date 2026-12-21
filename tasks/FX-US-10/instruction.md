# FX-US-10 — paired_forecasts

Score probabilities of a positive next-session return by squared error. Match the baseline
and candidate separately by ID to the fixed rows roster. Preserve every sample in roster order.
Assign unit loss to every missing candidate response. Report mean losses and the mean paired difference
(candidate minus baseline) even on coverage_failure. Coverage is answers divided by roster size and
status is ok at or above threshold. Boolean overrides shuffle_pairs reorders both tables, drop_one
and drop_hard omit the one or two largest candidate errors (largest IDs first for ties), and
no_answers removes all candidate forecasts.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: denominator coverage status baseline candidate difference answered ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/comparison_sample.py::pair, modules/comparison.py::averages.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
