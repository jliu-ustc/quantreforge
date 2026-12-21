# FX-CN-01 — index_roster

Replay the CSI 300 June review at each requested close. Start with the full initial roster.
Apply additions and removals together starting on the effective trading day. The announcement is a
notice only. Report sorted member IDs and, separately, members excluding that day's suspended IDs.
insert_session=True inserts the supplied intermediate decision. cancel_review=True cancels both lists.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: members tradable decisions tradable_counts ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/index_changes.py::constituents, modules/roster.py::classify.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
