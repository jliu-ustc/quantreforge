# FX-CR-03 — spot_momentum

For each UTC day report close / close five days earlier minus one. Require all six
consecutive sessions including today, complete and with one pair identity. Session counts calendar
days from the first row. Report null and valid=false otherwise. gap=True deletes row five,
unfinished=True marks it incomplete, reset_pair=True changes identity from that row and flat=True
fixes all prices at the first quote. Historical series include only original observations.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: valid momentum coverage ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/daily_bars.py::observed, modules/momentum.py::window.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
