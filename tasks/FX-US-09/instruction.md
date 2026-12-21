# FX-US-09 — account_report

A buy-and-hold account holds one adjusted unit of a continuously eligible stock. Start at the
preceding close. Drawdown is one minus current NAV divided by the running maximum including initial NAV
and today. Report the largest daily drawdown and final NAV divided by initial NAV minus one. Keep
the daily return chain intact through calendar quarters. Override cuts with any increasing list of
internal prefix lengths, including [] for a single report interval.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: drawdown max_drawdown net_return return nav cuts ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/events.py::boundaries, modules/reporting.py::drawdowns.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
