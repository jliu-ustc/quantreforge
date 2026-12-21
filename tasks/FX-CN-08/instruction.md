# FX-CN-08 — resumption_account

Start from the stated shares, prior close and CNY. Each request liquidates all remaining
shares at that open only. During suspension use the last quoted close and reject any order without
a posting. prior_rejected is the preceding session's expired status. On a tradable day use its close
for valuation and charge 11 bp on executed sale proceeds. NAV equals cash plus marked shares.
Boolean overrides fresh adds a resumption request, wait omits the suspension request, hold removes
the final request and resume starts at resumption with unchanged balances after the rejection.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: mark sold rejected shares cash fees nav ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/liquidation_orders.py::requested, modules/liquidation.py::charges.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
