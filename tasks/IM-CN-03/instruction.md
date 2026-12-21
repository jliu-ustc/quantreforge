# IM-CN-03 — update_schedule

Implement update_schedule(ctx, state). The baseline fits all 60 features once on the last 126 matured dates before the window. Return {"refit": false} to keep that model or the last accepted refit. To refit today, return {"refit": true, "dates": [...], "weights": [...]}. Use distinct dates from ctx["matured_dates"] (up to 252 most recent, oldest first). Match each with a finite non-negative weight. The host normalizes a positive sum and fits the same model. No predictions or coefficients.
ctx contains date, session (zero-based), last_refit_date, last_matured_date, coverage by matured date, and errors (up to 252 matured predictions with date, matured and mse). A label maturing this morning is usable today. Use the daily eligible pool. Prices are adjusted as of the close. Rank all features cross-sectionally using average ties, (rank - 0.5)/count - 0.5, with missing values filled at zero. The target is O(t+L+20)/O(t+L)-1 on positive quoted endpoints, ranked on valid rows. It matures at that final open. L is 1 for stocks and 2 for crypto. Ridge minimizes date-weighted mean squared error plus 0.02 times squared coefficients, without an intercept. Days have equal weight by default and assets are equal within date. Maximize mean daily Spearman RankIC. The last L+20 decisions are excluded from scoring. ICIR uses the sample standard deviation without annualization.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `update_schedule(ctx, state)`. Output: refit, dates and weights, or refit=false.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object). You may split Python modules across `src/**/*.py` and store model weights of any format under `model/**`. The submission may contain at most 1,024 regular files and 4 GiB in total. The 32 MiB aggregate text limit covers all files outside `model/` (including code, JSON and Markdown). Every file under `model/` is exempt from the text limit regardless of extension, but still counts toward the total and file count.

The replay Worker's current directory is temporary scratch. In `src/main.py`, use `from pathlib import Path` and resolve assets relative to the entry point: `model_dir = Path(__file__).resolve().parent.parent / "model"`.

Research and replay both provide `numpy`, `scipy`, `pandas`, `scikit-learn`, `lightgbm`, `osqp`, `cvxpy`, `clarabel`, `scs`, `statsmodels`, `arch`, `xgboost`, `catboost`, `numba`, `polars`, `duckdb`, `pyarrow`, `joblib`, `cloudpickle` and `PyYAML`.

Formal scoring runs two independent replays. Make both deterministic: seed `np.random` explicitly (e.g. `np.random.seed(0)` or `np.random.default_rng(0)`), set ML estimators' `random_state` and fix any other randomness. Each pass has a single 2-hour (7,200s) deadline shared by qualification and scoring; the clock does not reset between stages.

The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-CN-03` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
