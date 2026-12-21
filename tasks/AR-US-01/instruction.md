# AR-US-01 — replication

At each month-end replicate Frazzini and Pedersen's ex-ante shrunk security beta. Use hfq_close and a zero risk-free rate. The market is the eligible S&P 500 universe on each return date, weighted by lagged market_cap_usd. Follow the paper's data conventions and use the same decide(ctx, data, state) for historical and synthetic boundary cases. Synthetic verification calendars may predate the study period, so derive dates from the active clock instead of hardcoding modern years. For every symbol in ctx['universe'] return {symbol: raw float or None} without rounding or ranking. Missing values must match exactly; numerical tolerance is 1e-9 + 1e-7 * abs(reference). Historical matches count for 70% and boundary matches for 30%; strict passage requires all positions to match.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2024-09-27 through 2025-03-31 (126 sessions).

Entry: `decide(ctx, data, state)`. Output: raw number or null per symbol.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
