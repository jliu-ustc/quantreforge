# FX-CN-08 — resumption_account

Start from the stated shares, prior close and CNY. Each request liquidates all remaining
shares at that open only. During suspension use the last quoted close and reject any order without
a posting. prior_rejected is the preceding session's expired status. On a tradable day use its close
for valuation and charge 11 bp on executed sale proceeds. NAV equals cash plus marked shares.
Boolean overrides fresh adds a resumption request, wait omits the suspension request, hold removes
the final request and resume starts at resumption with unchanged balances after the rejection.

## Reproduce and test

`/qb/data/project/` is read-only. The study writes `results/report.json` and `results/ledgers.json`. Copy it to a fresh writable directory under `/work` before running:

```sh
cp -R /qb/data/project /work/project && cd /work/project && chmod -R u+w . && python -B research/run.py
```

Submit only the audit files, not the project or its results. Each test file defines one `def test_name(harness):` with a distinct name starting with `test_`. Each patch file defines one replacement with exactly the original name and signature. Use distinct paths with ASCII letters, digits and underscores in the filename stem.

- `harness.case` is a property, not a call. Each read returns a fresh copy of the current case.
- `harness.run(*, case=None, overrides=None)` returns the project's output for that case. At most **8 calls per test per case**. Omit case or pass the unchanged case (including key order). Vary inputs only with an allowed overrides dict (compact JSON including newline at most 8192 characters); unsupported changes raise ValueError.
- `harness.close(left, right)` returns numeric closeness with relative and absolute tolerances both 1e-9.
- `harness.keyed(rows, key="id")` returns a dict mapping each row's key value to the row. Duplicate values raise ValueError.

For clean, every test must directly use `harness.case` and `harness.run(...)`, reach an `assert` and pass on every case. Do not bind date constants (19xx or 20xx in YYYYMMDD or YYYY-MM-DD form, including partially hyphenated forms). For bug, use assertion failures to expose the defect, not execution errors.

Restricted Python for both tests and patches: one synchronous function per file, no other top-level statements, imports, decorators, default arguments, parameter/return annotations, type parameters, nested functions, classes, lambdas, global/nonlocal, del, with, match, yield or names starting with `_`. Tests also forbid try/except (including except*) and raise. No project globals or file access. Only these builtins are supplied: `abs all any bool dict enumerate float int len list max min range reversed round sorted str sum tuple zip`. Attribute access is read-only and limited to `get items keys values copy append extend pop setdefault update` plus `case run close keyed` for tests only.

Research data: `/qb/data` (read-only), 2024-01-02 through 2025-12-31. Scorable research starts 2024-01-02. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `test_name(harness)`. Output: mark sold rejected shares cash fees nav ledger.

Write your final files under `/logs/artifacts/submission/`. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/liquidation_orders.py::requested, modules/liquidation.py::charges.
The public check tests format only. Run `python -I -m quantreforge.check_submission --task FX-CN-08` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
