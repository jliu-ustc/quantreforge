# FX-CR-02 — exchange_clock

At the UTC decision_us instant (integer microseconds since epoch), process the ordered bars
in one extract. Admit a bar only if complete and its exchange close_time in the stated unit (ms or us)
is at or before the decision. Report admitted IDs and the most recently admitted close as signal,
null until available. Boolean overrides ms and us convert record units, earlier and later shift the
decision by one input tick. revise_open_bar doubles the close on unfinished bars.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: usable bars signal ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/bar_clock.py::ended, modules/bar_signal.py::usable.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
