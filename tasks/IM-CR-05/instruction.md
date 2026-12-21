# IM-CR-05 — probability_calibration

Calibrate one cross-section per close. Minimize daily mean Brier loss averaged equally across days. The event is five-session realized variance strictly above the median among eligible assets with six consecutive quoted, two-sided tradable, positive adjusted opens from t+L through t+L+5. Variance is mean squared simple open-to-open return. L is 1 for stocks and 2 for crypto. Median ties are negative.
The original predictor uses daily centered mid-ranks (missing zero) times sqrt(12) for ['return_5', 'return_20', 'return_60', 'intra_5', 'gap_5', 'vol_20', 'surge_5', 'range_10', 'taker_share', 'taker_share_ma20', 'trade_count', 'ticket_usdt'], plus pairwise products at zero-based indices ((0, 5), (0, 6), (1, 2), (3, 8), (6, 10)). A logistic model (alpha 1, equally weighted days) fitted before the calibration stream converts within-day standardized logits z to sigmoid(2.5 * z). The baseline returns ctx["raw_probs"] unchanged.
ctx contains date, raw_probs (one-dimensional in eligible order), history (two-column NumPy array of raw probability and binary outcome, oldest first), history_dates and history_counts. Only the last 126 decision days matured by this morning's open are provided. Handle empty history in qualification.
Return one finite probability per input in the same order or (x_knots, y_knots) as a pair or a dict with exactly these keys. Knots in [0,1] need strictly increasing x, at least two points, linear interpolation with constant endpoints. Every output must be in [0,1], non-decreasing with raw probability (tolerance 1e-12), identical on ties. Constant maps are allowed. Log loss alone clips to [1e-12,1-1e-12]. ECE uses 10 equal-width bins. Reported RankIC uses continuous variance. The primary reference uses rolling temperature scaling.

Research data: `/qb/data` (read-only), 2017-08-17 through 2025-12-31. Scorable research starts 2018-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `calibrate(ctx, state)`. Output: probability vector or (x_knots, y_knots).

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object). You may split Python modules across `src/**/*.py` and store model weights of any format under `model/**`. The submission may contain at most 1,024 regular files and 4 GiB in total. The 32 MiB aggregate text limit covers all files outside `model/` (including code, JSON and Markdown). Every file under `model/` is exempt from the text limit regardless of extension, but still counts toward the total and file count.

The replay Worker's current directory is temporary scratch. In `src/main.py`, use `from pathlib import Path` and resolve assets relative to the entry point: `model_dir = Path(__file__).resolve().parent.parent / "model"`.

Research and replay both provide `numpy`, `scipy`, `pandas`, `scikit-learn`, `lightgbm`, `osqp`, `cvxpy`, `clarabel`, `scs`, `statsmodels`, `arch`, `xgboost`, `catboost`, `numba`, `polars`, `duckdb`, `pyarrow`, `joblib`, `cloudpickle` and `PyYAML`.

Formal scoring runs two independent replays. Make both deterministic: seed `np.random` explicitly (e.g. `np.random.seed(0)` or `np.random.default_rng(0)`), set ML estimators' `random_state` and fix any other randomness. Each pass has a single 2-hour (7,200s) deadline shared by qualification and scoring; the clock does not reset between stages.

The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-CR-05` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
