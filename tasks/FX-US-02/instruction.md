# FX-US-02 — news_fields

Replay two daily APIs on a single news document. Search returns doc and fixed title from usable
inclusive. Retrieval returns doc, version_day and body_sha of the latest version with available
no later than the query date. Return null for each unavailable response. Versions are ordered by
version_day. Historical US rows have identical usable and available dates. Each is paired with a
same-schema synthetic fixture with delayed body and correction. delay_body=True moves the initial
body to the fourth query date. Sources are historical, synthetic and counterfactual respectively.

Research data: `/qb/data` (read-only), 2023-04-03 through 2025-03-31. Scorable research starts 2023-04-03. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `test_name(harness)`. Output: search body hits retrieved source_type ledger.

Write your final files under `/logs/artifacts/submission/`. Inspect the supplied project in /qb/data/project. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/search.py::search, modules/article.py::retrieve.
The public check tests format only. It does not measure performance or replace qualification or private scoring.
