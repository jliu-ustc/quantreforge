# IM-US-04 — covariance

Minimize annualized sample volatility of daily net portfolio returns. Estimate only the daily covariance matrix. ctx contains date, ordered symbols, returns (20 by 60 NumPy array of simple close returns through today), missing (same shape, true for missing) and rules. Pool order follows descending weighted centered daily percentile ranks {'return_60': 0.5, 'equity_assets': 0.25, 'income_assets': 0.25} with average ties, neutral missing values and stable panel order. Skip names until 60 have 20 finite returns with positive variance. Baseline is np.cov(ctx["returns"], rowvar=False, ddof=1).
Return a finite 60 by 60 matrix in symbol order. Require positive diagonal, max absolute asymmetry <= 1e-8 and smallest eigenvalue >= -1e-8. Permute both axes with the assets. No matrix repair. The host uses OSQP (absolute and relative tolerance 1e-9, polishing) on covariance divided by mean variance plus 1e-5 I. Long-only weights sum to min(1, 60 * cap). Only bound residuals within 1e-8 are absorbed.
Continuous daily execution after execution_lag sessions at the open uses fees in basis points, eligibility, halts and ADV20 capacity. Rules {'annualization': 252, 'capital': 10000000.0, 'buy_bp': 5, 'sell_bp': 5, 'participation': 0.025, 'cap': 0.06, 'risk_aversion': 4.0, 'execution_lag': 1}. Report exposure gap, return, drawdown, position HHI and mean absolute error of unregularized predicted variance against five mean squared open returns at fixed target weights with complete quotes. The primary reference uses Ledoit-Wolf shrinkage.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `estimate_cov(ctx, state)`. Output: daily 60 by 60 covariance matrix.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-US-04` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
