# FX-CR-01 — pair_universe

At each UTC day start the keys of amounts identify listed pairs. Exclude a pair from its
stop date inclusive. Count consecutive prior daily observations per identity within the extract,
starting at zero. Rank active pairs with at least three such observations by descending sum of
their previous three USDT amounts, ties by ID ascending, ranks from one. Report the top two and
active list sorted by ID. Each day's turnover arrives at the close. Boolean overrides cancel_stop,
advance_stop, turnover and reset_pair respectively cancel the scheduled stop, move it to the last
day, multiply last-day turnover by 100 or replace a pair identity halfway through.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: active history rank pool decisions selected ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/pair_history.py::active_pairs, modules/liquidity.py::ranks.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
