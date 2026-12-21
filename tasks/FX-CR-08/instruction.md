# FX-CR-08 — token_account

Reconcile one Binance conversion. Historical stop, mark, pair, ratio and open prices come from
the exchange record. The 10-unit starting position, pool exit, account credit messages and partial sale
requests are controlled fixtures. No wallet release is inferred from a quote. Convert once at
new_per_old, preserving pending claims outside the pool. Credit all pending units on the first credit
message before sales. Later messages are idempotent. Sell up to available units and charge 15 bp
on USDT proceeds. Override delay_credit=True to suppress the first posting in a full journal.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: pending available old sold active cash fees ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/settlement.py::post.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
