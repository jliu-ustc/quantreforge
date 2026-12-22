# FX-FM-06 — pyfinance repository audit

Audit the supplied pyfinance snapshot for financial correctness. Use its documented behavior and upstream tests as evidence. Verify your verdict with deterministic pytest tests.

The offline repository is read-only. Work on a fresh copy:

```sh
cp -R /qb/data/project /work/project && cd /work/project && chmod -R u+w .
```

Write only these final files under `/logs/artifacts/submission/`:

- `audit.json`: exactly `{"verdict":"bug"}` or `{"verdict":"clean"}`.
- `tests/test_audit.py`: ordinary deterministic pytest tests. Use behavioral assertions; do not inspect source, versions or the execution environment.
- For bug, `patch.diff`: a nonempty unified Git diff against the snapshot, editing existing Python production files under pyfinance, src/pyfinance only. No test/config changes, binary files, modes or renames. For clean, omit it or leave it empty.
- Optional `diagnosis.md` is not scored.

Check your tests with `PYTHONPATH=src:. python -m pytest tests/test_audit.py` in fresh copies. For bug, expose the defect on the original, pass on the repair and reference, and preserve upstream behavior. For clean, pass on the original and equivalent implementations and detect semantic mutations. Collection failures, skips and errors do not count as evidence. Formal verification compares two independent runs.

Run `python -I -m quantreforge.check_submission --task FX-FM-06` for an offline format and syntax check. It does not execute tests or score your submission.
