# FX-CR-06 — spot_weights

Allocate one unit of NAV among tradable members with strictly positive signals
(positive part of the close return). Each round distributes the residual proportionally to signals
of uncapped names. Fix all binding weights at cap and repeat until no cap binds or the pool runs out.
Keep unallocatable capital as cash, including the entire budget when no signal qualifies. Return zero
weight for every excluded pair. concentrate=True increases the first signal to one plus the original
sum. restrict=True makes the first pair unavailable.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: weight cash ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/allocation.py::allocate.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
