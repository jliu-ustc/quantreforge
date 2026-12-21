# FX-CR-10 — checkpoint_replay

Replay one continuously eligible pair with 200000 USDT and 15 bp per fill, capped at 2.5% of
trailing 20-session mean traded amount. Starting at index zero, predict the mean close so far in each
four-session block. At the last close of each block target 8% if close meets or exceeds that mean,
2% otherwise, then clear the buffer. Hold between decisions. Attempt once at the open two sessions
later. A cut after N completed sessions restores the account before open index N. Every pending
instruction and every observation in the current block must survive. Override cuts with any strictly
increasing list of internal prefix lengths, including [] for an uninterrupted replay.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: prediction pending history order fills positions fees cash nav ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/checkpoint.py::restore_orders, modules/integrity.py::restore_history.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
