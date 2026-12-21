# FX-CR-07 — delayed_orders

Each UTC close signal is a distinct funded one-unit order (positive buy, negative sell
from inventory). Schedule each ID exactly once at the T+2 UTC open across quarter boundaries.
A blocked or missing open expires it immediately with zero units and null price. Otherwise fill in
full at that open. Log attempts before adding the new close signal. Keep pending IDs in decision order.
The final two sessions allow the queue to drain. block_open=True blocks the third open,
reverse_signal=True negates the second order and single_order=True retains only the first signal.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: orders decision due attempted status filled price attempts pending ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/order_calendar.py::schedule, modules/order_queue.py::enqueue.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
