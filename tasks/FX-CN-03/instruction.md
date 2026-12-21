# FX-CN-03 — daily_standardization

Standardize daily adjusted returns on the supplied cross-section of unsuspended members
with observed values. Zero is an observation and null encodes NaN. Use population standard deviation.
Report null scores outside the mask, zero scores on a constant sample and null mean and std on an
empty sample. excluded=True changes values of suspended names and nonmembers. constant=True sets
every observed return to 0.125.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: count mean std valid z ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/standardize.py::include.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
