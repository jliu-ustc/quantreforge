# AR-US-06 — portfolio

Trade a long-only portfolio. Every trial and hidden run starts with just your initial params in state. There are no automatic warm-up calls to decide for portfolios. ctx includes date, universe (eligible buys), positions (current weights), nav, cash and locked fractions, executions (signed filled notionals), fees and rules. Return {"weights":{symbol:weight}} (nonempty, omitted names target zero) or {"hold":true} to retain units. Explicit zero weights allow all cash, do not renormalize. The per-name upper bound is 0.06, including when fewer names qualify. Never renormalize above this bound. Zero trades are reported and allowed. Target sum 0 to 1. Rules {"annualization": 252, "capital": 10000000.0, "buy_bp": 20, "sell_bp": 20, "participation": 0.025, "cap": 0.06, "execution_lag": 1}. Execution at open after execution_lag sessions, fees in basis points on fills. Missing quotes, suspensions or limits may prevent execution. Fill capped by participation times trailing 20-session mean traded amount. No cash interest. Forced exit upon universe removal. Daily close NAV. Metrics include net return, annual return, Sharpe, drawdown, turnover, fees and cash exposure.
Maximize risk-adjusted hidden-period performance (Sharpe ratio and net return after trading costs) subject to drawdown control and the trading constraints. Aim to beat both cash and the capped equal-weight signal baseline in net return; cash has no defined Sharpe. Choose freely among the eligible symbols. ctx['close'] supplies adjusted closes by symbol. You can query data as of each decision.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2024-03-28 through 2025-03-31 (252 sessions).

Entry: `decide(ctx, data, state)`. Output: weights by symbol or hold.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
