# FX-CN-09 — daily_rank_ic

Report daily cross-sectional Spearman IC between the rounded close move in percentage
points and next-session realized return. Count complete pairs only. Null represents missing. Use
average ranks for ties on either side. Fewer than two pairs or a constant side gives null IC.
Average valid daily ICs equally or report null if none qualify. Boolean overrides ties and incomplete
introduce tied returns or missing fields on the second day. flat_section makes every factor zero.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: count ic qualified rank_ic ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/rank_sample.py::pairs, modules/rank_report.py::aggregate.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
