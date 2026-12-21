# Public Track v1 — offline synthetic factor replay

Only `AR-CN-03` and `AR-CR-03` are supported. This teaching protocol grades local submissions on invented DEV data. It is **not** an official score, historical reproduction or independent reference pin. It needs Python 3.12 and NumPy 2.2+ (<3), not Docker, Harbor, a model, credentials, network access or a private package.

## One-command acceptance run

From the checkout root:

```sh
PYTHONPATH=src python -m quantreforge.public demo
```

This builds both views, runs `prepare`, rechecks the pins, and evaluates `public-track/baseline/` once per task. The build directory is printed on stderr; stdout is a deterministic JSON object keyed by task. Use `--dest /path/to/new-build` to choose a fresh directory outside the checkout. Each `results/<task>/` contains:

- `result.json`: public identity, window, snapshot/submission/ledger SHA-256, metrics, qualification and binary reward. The submission digest hashes a canonical JSON map of relative file paths to their byte digests.
- `ledger.jsonl`: one row per session, including 140 warm-up and 126 qualification decisions. Each row records factors, training count, latest training signal, any settlement **on this date**, and, during qualification, both predictions. Earlier rows are never backfilled.
- `reward.txt`: `1` for a qualified public replay, `0` otherwise. The CLI exits 0 for success, 1 for a rejected submission or insufficient coverage, and 2 for invalid arguments, snapshot or output errors. Invalid decisions discard partial metrics and ledger rather than rewarding a valid prefix.

For the bundled baseline expect 120 usable CN sessions and 119 CR sessions. Compare the three files across fresh runs in the same Python/NumPy environment; no path or wall-clock values enter them. Run the offline tests with `PYTHONPATH=src python -m pytest -q tests/test_public_data_snapshot.py tests/test_public_replay.py`.

## Build or reuse a snapshot

```sh
PYTHONPATH=src python -m quantreforge.data synthetic
```

The command creates a new build under `~/.cache/quantreforge/synthetic/`. Alternatively supply `--dest /path/to/new-build` outside the checkout. Existing destinations are refused. Use `--project-root` to locate this checkout when running elsewhere. Use the two values printed by the command to check **local integrity**, not as independent proof of origin:

```sh
export QB_DATA_DIR='<absolute snapshot directory>'
export QB_MANIFEST_SHA256='<snapshot SHA-256>'
PYTHONPATH=src python -m quantreforge.prepare
PYTHONPATH=src python -m quantreforge.prepare --check
PYTHONPATH=src python -m quantreforge.public replay \
  --task AR-CN-03 --data-dir "$QB_DATA_DIR" --sha256 "$QB_MANIFEST_SHA256" \
  --submission public-track/baseline --dest /path/to/new-result
```

Use `AR-CR-03` and another new output directory for crypto. `replay` checks the selected prepared view, public profile and window before loading a submission. Keep outputs outside the checkout, snapshot and submission. A digest checks local integrity, not who created a build; use trusted synthetic inputs only.

`raw/` stores synthetic integer prices in cents and quantities (CN lots of 100 shares, CR base units). `canonical/` stores daily matrices with identity adjustment, volume in shares or base units and amount in CNY or USDT. All symbols and prices are invented. Missing quotes are NaN. The CN calendar uses artificial weekdays, subsampled during qualification to preserve the specified session count. CN membership uses a simulated previous month-end roster effective next month, not the formal daily constituents. CR ranks only the preceding 30 complete UTC days, breaking ties by symbol; no reviewed exchange events or settlements are included. Both markets use a deliberately small 10-of-12 universe. Neither calendar nor membership represents real vendor records.

`provenance/recipe.json` pins the recipe, mappings and full `tasks/research-windows.csv` digest. Each raw record binds that recipe, each canonical record binds its raw record, and each `public-profile.json` binds its canonical record. Logical hashes use sorted column names, little-endian dtype, shape and C-order bytes with normalized NaNs and signed zero. `provenance/output.json` records the final v2 task and root pins. `prepare` verifies only `snapshot/`, not the external cache or provenance files. Only mount the selected task's view and the root index for research; never mount the entire build.

`bars.npz` has `dates`, `symbols`, daily `[date, symbol]` matrices for `open`, `high`, `low`, `close`, `volume`, `amount`, `member`, `quoted`, `eligible`, and `turnover_pct` (CN, percent) or `complete_bar` (CR). No labels are exported. The history allows 140 warm-up sessions, 126 mature training sessions and a 126-session qualification window. Five-session outcomes mature at T+6 (CN) or T+7 (CR). A whole DEV file alone does not enforce that clock.

## Local submission contract

Use exactly `src/main.py` and optionally `params.json` (a finite JSON object), ordinary UTF-8 files up to 64 KiB each, without links or extra files. The source must contain just `def decide(ctx, data, state): ...`, with no decorators, annotations or defaults. The loader checks the Python AST before execution. Use only:

- Plain assignment (`=`), `if`/`else`, `for`, `return` and conditional expressions. No `+=`, `while`, `break`, `continue`, imports or helper functions.
- Constants, names not starting with `_`, lists, tuples, dicts, list/dict comprehensions and single-item indexing such as `prices[s]`. Slices (`prices[-5:]`), sets and generator expressions are unsupported.
- Arithmetic `+`, `-`, `*`, `/` and unary `+`/`-`; comparisons `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not in`; logic `and`, `or`, `not`. No `**`, `//`, `%`, bitwise operators or `is`.
- Positional calls to `abs`, `float`, `len`, `max`, `min`, `round`, `sum` and `.get()`. No other attributes, keyword arguments or file access.

**Run only reviewed submissions**: these checks constrain data flow, not CPU or memory, and are not a hostile-code sandbox.

At the close of each session `ctx` carries `date`, `warmup`, a sorted list `universe` of that day's eligible symbols and plain `close`, `amount`, and (CN only) `turnover_pct` dictionaries for those symbols. `data` is a fresh empty dict. `state` starts as a fresh copy of the params object or `{}` for each replay and persists across warm-up and qualification. Return a dict with exactly those symbols and finite int/float values (no booleans; integers must be within finite float range but are ranked without rounding), even during warm-up and on the unscored tail. The baseline uses turnover change for CN and one-day price change divided by relative traded amount for CR. It carries only the preceding observation, defaulting to today's values for newly seen names.

## Public metric and clock

1. A signal at session T uses only current and earlier observations. With L=1 for CN and L=2 for CR, its target is `open[T+L+5] / open[T+L] - 1`. Settlement happens at T+6 or T+7 **in session indices**, before that day's close decision. Keep T's eligible names only when both endpoints are quoted, both opens are finite and strictly positive, and the return is finite. Do not require later membership. The final six or seven signals remain pending, never assigned zero or read beyond DEV.
2. Training retains the last 126 matured cross-sections with at least three pairs and nonconstant returns, including any settlement today. Predict centered ranks of returns using pooled ridge (unit penalty, no intercept). The five controls are close, volume, one-session return, standard deviation of five close-to-close returns and CN turnover or CR amount relative to the preceding five-session mean. The augmented fit adds only the submitted factor. Features use centered cross-sectional midranks scaled to `[-1, 1]` on the signal day, with missing controls neutral. Targets are ranked on the paired names at maturity. Predictions are rounded to 12 decimals before ranking.
3. On each matured qualification signal compute Spearman RankIC with average ties for the standalone factor, baseline and augmented predictions versus the return. A constant input makes the correlation undefined. Report equal-weight means on the same usable dates (all three defined), and mean daily `augmented - baseline`, rounded to 12 decimals. Warm-up outcomes can train the model but never enter the reported means.
4. Public qualification requires every decision to be valid and at least **60 usable qualification dates**. It tests coverage, not positive performance or significance. The synthetic metric makes no hidden-period comparison or formal sign/HAC judgment. There are no private data, private scorer calls or official grading dependencies. The separate Harbor tasks retain their non-executing format checks; their reward is not this replay's reward.
