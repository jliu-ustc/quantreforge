# Public Track v1 — offline synthetic data

This is a two-task teaching dataset for `AR-CN-03` and `AR-CR-03`. It is not a formal run, a reference pin or a claim of historical equivalence. No download, service token, model, Docker daemon or private package is needed. This stage does not score submissions.

From the source checkout with Python 3.12 and NumPy installed:

```sh
PYTHONPATH=src python -m quantreforge.data synthetic
```

The command creates a new build under `~/.cache/quantreforge/synthetic/`. Alternatively supply `--dest /path/to/new-build` outside the checkout. Existing destinations are refused. Use `--project-root` to locate this checkout when running elsewhere. Use the two values printed by the command to check **local integrity**, not as independent proof of origin:

```sh
export QB_DATA_DIR='<absolute snapshot directory>'
export QB_MANIFEST_SHA256='<snapshot SHA-256>'
PYTHONPATH=src python -m quantreforge.prepare
PYTHONPATH=src python -m quantreforge.prepare --check
```

`raw/` stores synthetic integer prices in cents and quantities (CN lots of 100 shares, CR base units). `canonical/` stores daily matrices with identity adjustment, volume in shares or base units and amount in CNY or USDT. All symbols and prices are invented. Missing quotes are NaN. The CN calendar uses artificial weekdays, subsampled during qualification to preserve the specified session count. CN membership uses a simulated previous month-end roster effective next month, not the formal daily constituents. CR ranks only the preceding 30 complete UTC days, breaking ties by symbol; no reviewed exchange events or settlements are included. Both markets use a deliberately small 10-of-12 universe. Neither calendar nor membership represents real vendor records.

`provenance/recipe.json` pins the recipe, mappings and full `tasks/research-windows.csv` digest. Each raw record binds that recipe, each canonical record binds its raw record, and each `public-profile.json` binds its canonical record. Logical hashes use sorted column names, little-endian dtype, shape and C-order bytes with normalized NaNs and signed zero. `provenance/output.json` records the final v2 task and root pins. `prepare` verifies only `snapshot/`, not the external cache or provenance files. Only mount the selected task's view and the root index for research; never mount the entire build.

`bars.npz` has `dates`, `symbols`, daily `[date, symbol]` matrices for `open`, `high`, `low`, `close`, `volume`, `amount`, `member`, `quoted`, `eligible`, and `turnover_pct` (CN, percent) or `complete_bar` (CR). No labels are exported. The history allows 140 warm-up sessions, 126 mature training sessions and a 126-session qualification window. Five-session outcomes mature at T+6 (CN) or T+7 (CR). A future replay must enforce that clock; access to a whole DEV file alone does not enforce it.
