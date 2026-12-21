# FX-US-08 — shareholder_account

Use raw USD closes. Apply each split multiplier to shares on its effective day before
recording that day's ordinary dividend per share. Lock each ex-date claim in dollars. Use the study
payment convention of two trading sessions after ex-date, as the event source has no payment dates.
Carry unpaid claims as receivables, transfer each to cash once and include stock, cash and receivables
in wealth. adjacent=True moves the split to the session immediately after ex-date and rebases intervening
closes by the same ratio.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: shares claim received receivable cash wealth ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/share_history.py::share_factor, modules/distributions.py::credit.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
