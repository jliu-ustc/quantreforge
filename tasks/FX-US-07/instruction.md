# FX-US-07 — child_orders

Process funded buy orders in input order. For each member and trading day allow
floor(participation times preceding ADV20 in USD divided by the common opening price) shares in total.
Use 2.5% participation and 5 bp fees. Report each child's filled shares and unused shares, resetting
capacity at the next open. whole=True combines each day's same-symbol orders at their first position.
small=True reduces each request to one share.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: filled remaining amount fees shares cash ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/universe.py::eligible, modules/participation.py::remaining.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
