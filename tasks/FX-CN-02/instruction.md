# FX-CN-02 — statement_factor

Reconstruct one historical issuer, period and statement at a time. Versions are in disclosure order.
Use the most recent publication strictly before each decision close. Each subsequent version supersedes
the same key on the next trading session. Until publication source and factor are null. The factor is
the published item in original units. A positive value for a member gets a 5% target, otherwise zero.
Override delay=True to postpone the last disclosure to delay_until.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2016-01-04 through 2025-12-31 (2430 sessions).

Entry: `test_name(harness)`. Output: source factor weight ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/availability.py::select_version.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
