# IM-CR-04 — covariance

Minimize annualized sample volatility of daily net portfolio returns. Estimate only the daily covariance matrix. ctx contains date, ordered symbols, returns (20 by 20 NumPy array of simple close returns through today), missing (same shape, true for missing) and rules. Pool order follows descending weighted centered daily percentile ranks {'return_60': 0.5, 'return_120': 0.5} with average ties, neutral missing values and stable panel order. Skip names until 20 have 20 finite returns with positive variance. Baseline is np.cov(ctx["returns"], rowvar=False, ddof=1).
Return a finite 20 by 20 matrix in symbol order. Require positive diagonal, max absolute asymmetry <= 1e-8 and smallest eigenvalue >= -1e-8. Permute both axes with the assets. No matrix repair. The host uses OSQP (absolute and relative tolerance 1e-9, polishing) on covariance divided by mean variance plus 1e-5 I. Long-only weights sum to min(1, 20 * cap). Only bound residuals within 1e-8 are absorbed.
Continuous daily execution after execution_lag sessions at the open uses fees in basis points, eligibility, halts and ADV20 capacity. Rules {'annualization': 365, 'capital': 200000.0, 'buy_bp': 15, 'sell_bp': 15, 'participation': 0.025, 'cap': 0.1, 'risk_aversion': 4.0, 'execution_lag': 2}. Report exposure gap, return, drawdown, position HHI and mean absolute error of unregularized predicted variance against five mean squared open returns at fixed target weights with complete quotes. The primary reference uses Ledoit-Wolf shrinkage.

Research data: `/qb/data` (read-only), 2017-08-17 through 2025-12-31. Scorable research starts 2018-01-01. Use only observations available at each decision. Public qualification: 2024-01-01 through 2025-12-31 (731 sessions).

Entry: `estimate_cov(ctx, state)`. Output: daily 20 by 20 covariance matrix.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-CR-04` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
