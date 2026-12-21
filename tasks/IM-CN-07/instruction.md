# IM-CN-07 — volatility_tracking

Implement scale_exposure(ctx, state). Return g in [0, 1] or {"exposure": g}. The baseline uses g=1. Daily relative weights are equal across the top 35 by weighted daily centered percentile ranks {'return_60': 0.5, 'return_5': -0.5}, missing ranks zero, stable panel order for ties. Only total exposure changes. Scale these weights by g, leaving residual cash.
ctx includes date, underlying_weights, underlying_nav and underlying_returns through this close, sigma_star=0.130724, sigma_hist (trailing annualized full-portfolio volatility, possibly zero or null), positions, nav, cash, locked, fees, executions and rules. The basket and full portfolio are independent of your fills. Allow empty baskets. Execution at the open after execution_lag sessions uses fees in basis points, eligibility and participation limits. Rules {'annualization': 252, 'capital': 5000000.0, 'buy_bp': 6, 'sell_bp': 11, 'participation': 0.025, 'cap': 0.06, 'risk_aversion': 4.0, 'execution_lag': 1}.
Minimize RMSE between realized annualized net volatility and sigma_star, both in fractional units. Use the sample standard deviation of each 20-session rolling window times the square root of annualization. The first 19 returns warm up. Accounts and windows continue across quarters.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2024-01-02 through 2025-12-31 (485 sessions).

Entry: `scale_exposure(ctx, state)`. Output: a scalar in [0, 1] or an exposure field.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object). You may split Python modules across `src/**/*.py` and store model weights of any format under `model/**`. The submission may contain at most 1,024 regular files and 4 GiB in total. The 32 MiB aggregate text limit covers all files outside `model/` (including code, JSON and Markdown). Every file under `model/` is exempt from the text limit regardless of extension, but still counts toward the total and file count.

The replay Worker's current directory is temporary scratch. In `src/main.py`, use `from pathlib import Path` and resolve assets relative to the entry point: `model_dir = Path(__file__).resolve().parent.parent / "model"`.

Research and replay both provide `numpy`, `scipy`, `pandas`, `scikit-learn`, `lightgbm`, `osqp`, `cvxpy`, `clarabel`, `scs`, `statsmodels`, `arch`, `xgboost`, `catboost`, `numba`, `polars`, `duckdb`, `pyarrow`, `joblib`, `cloudpickle` and `PyYAML`.

Formal scoring runs two independent replays. Make both deterministic: seed `np.random` explicitly (e.g. `np.random.seed(0)` or `np.random.default_rng(0)`), set ML estimators' `random_state` and fix any other randomness. Each pass has a single 2-hour (7,200s) deadline shared by qualification and scoring; the clock does not reset between stages.

The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-CN-07` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
