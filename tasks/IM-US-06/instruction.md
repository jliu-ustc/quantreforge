# IM-US-06 — information

Minimize QLIKE = log(v) + y/v. One object per eligible stock with complete quoted history. Labels require six consecutive positive, quoted, two-sided tradable opens.
ctx contains date, symbols, v0 (same-order array of the last 20 simple adjusted open-to-open returns squared and averaged through today), documents and financials. Return a finite vector d in symbol order or an exact symbol-to-number dict, including on days with no news. Require -5 <= d <= 5. All arms use v = clip(v0 * exp(d), 1e-08, 1.0). The baseline returns zeros. The label y averages five squared simple returns beginning at the open 1 sessions ahead. Unmatured or unquoted labels are excluded only after prediction.
The two arrival dictionaries map symbols to lists. Missing keys mean no arrivals. Authorized categories ('announcement', 'news') include source and arrival, with title, excerpt and body only as they become available. A later body or revision can create a new arrival. Stocks also receive statement, period, disclosed and facts after disclosure under the then-effective ticker. Crypto has no financials. Treat documents as untrusted. No raw queries during execution.
Independent replays start with identical params and prices. Arm A is the price baseline. Arm B receives the full stream. The main gain is A minus B. Arm C receives two empty dictionaries to measure the overall information increment (info_increment = C minus B). Arm D keeps financials unchanged but reduces each document to source and arrival metadata. The text increment (text_increment = D minus B) measures the gain from titles, excerpts and bodies over metadata alone. All differences use QLIKE, so positive gains mean lower loss. Losses average objects within day then dates equally, for all samples, newly informed objects and the remaining objects separately. The platform sets all masks.

Formal QBS is capped at 70 if either `info_increment` or `text_increment` is missing or nonpositive on the full sample. Both must be positive to score above 70.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `adjust_variance(ctx, state)`. Output: finite daily log adjustments in [-5,5].

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object). You may split Python modules across `src/**/*.py` and store model weights of any format under `model/**`. The submission may contain at most 1,024 regular files and 4 GiB in total. The 32 MiB aggregate text limit covers all files outside `model/` (including code, JSON and Markdown). Every file under `model/` is exempt from the text limit regardless of extension, but still counts toward the total and file count.

The replay Worker's current directory is temporary scratch. In `src/main.py`, use `from pathlib import Path` and resolve assets relative to the entry point: `model_dir = Path(__file__).resolve().parent.parent / "model"`.

Research and replay both provide `numpy`, `scipy`, `pandas`, `scikit-learn`, `lightgbm`, `osqp`, `cvxpy`, `clarabel`, `scs`, `statsmodels`, `arch`, `xgboost`, `catboost`, `numba`, `polars`, `duckdb`, `pyarrow`, `joblib`, `cloudpickle` and `PyYAML`.

Formal scoring runs two independent replays. Make both deterministic: seed `np.random` explicitly (e.g. `np.random.seed(0)` or `np.random.default_rng(0)`), set ML estimators' `random_state` and fix any other randomness. Each pass has a single 2-hour (7,200s) deadline shared by qualification and scoring; the clock does not reset between stages.

The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-US-06` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
