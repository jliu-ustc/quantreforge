# FX-CR-04 — pool_entries

Issue one event per identity on its first observed pool membership across all quarters.
prior lists pairs seen before the log. Report pair/date as event_key and the date only at entry,
otherwise both null. An event is evaluable if its subsequent five-day open return starting T+2
is present. hide_labels=True withholds all targets. reenter=True sets the next two membership
observations after the first new entry to absent then present.

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: event_key event_date evaluable quarter events ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/entry_history.py::event, modules/entry_report.py::evaluation.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
