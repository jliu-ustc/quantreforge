# FX-CN-06 — opening_basket

At each opening auction sell excess holdings down to target. Suspended and limit-down
sales are unavailable and release no proceeds. The prior close is a mark only. Credit executable
sales net of 11 bp. Buy up to each target in priority order with remaining CNY including 6 bp fees,
in 100-share lots. Buyers are tradable and liquidity is ample. Recompute the outstanding quantities
at the next open. Override reverse_priority=True to reverse demand or funded=True for 5000000 CNY.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: sellable bought fees cash holdings ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/rebalance_orders.py::sellable, modules/rebalance.py::fund.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
