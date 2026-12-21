# FX-CR-01 — pair_universe

At each UTC day start the keys of amounts identify listed pairs. Exclude a pair from its
stop date inclusive. Count consecutive prior daily observations per identity within the extract,
starting at zero. Rank active pairs with at least three such observations by descending sum of
their previous three USDT amounts, ties by ID ascending, ranks from one. Report the top two and
active list sorted by ID. Each day's turnover arrives at the close. Boolean overrides cancel_stop,
advance_stop, turnover and reset_pair respectively cancel the scheduled stop, move it to the last
day, multiply last-day turnover by 100 or replace a pair identity halfway through.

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

Research data: `/qb/data` (read-only), 2024-01-01 through 2025-12-31. Scorable research starts 2024-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `test_name(harness)`. Output: active history rank pool decisions selected ledger.

Write your final files under `/logs/artifacts/submission/`. Submit `audit.json` with exactly `verdict` (clean or bug), `tests` (1–4 distinct tests/test_*.py paths, each defining test_name(harness)), and `patches` (empty for clean; for bug map 1–2 editable keys to patches/*.py replacements with unchanged signatures). Editable: modules/pair_history.py::active_pairs, modules/liquidity.py::ranks.
The public check tests format only. Run `python -I -m quantreforge.check_submission --task FX-CR-01` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
