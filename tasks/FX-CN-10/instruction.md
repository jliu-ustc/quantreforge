# FX-CN-10 — report_signals

Reconstruct issuer research at 15:00 China time. Historical records have day precision,
mapped to the close. The same-schema synthetic companion adds an independent same-title report,
a reprint and a later revision. Use parent when present and source/ref otherwise as the stable event
key. Require both usable date and available timestamp at or before decision. Within each key choose
the greatest (version_day, available), regardless of row order. Publish version_day per key.
Score each selected title -1 if it contains the downgrade marker (U+4E0B followed by U+8C03) and +1 otherwise. Target 100 shares per positive
net point, zero for nonpositive totals. Start flat with 5000000 CNY. Trade to the prior close target
at each unrestricted open with 6 bp buy and 11 bp sell costs. Boolean overrides shuffle_reports,
delay_revision, originals and initial_only reverse rows, defer the revision to 15:01 on session five,
remove reprints or remove revisions respectively. Such paths are marked counterfactual.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: events signal target filled shares fees cash source_type ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/report_events.py::source_key, modules/report_strategy.py::visible.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
