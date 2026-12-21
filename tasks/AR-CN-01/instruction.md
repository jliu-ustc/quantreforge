# AR-CN-01 — replication

At each month-end replicate Da, Gurun and Warachka's benchmark Information Discreteness (ID). Use hfq_close and ignore suspended or missing sessions. Follow the paper's data conventions and use the same decide(ctx, data, state) for historical and synthetic boundary cases. Synthetic verification calendars may predate the study period, so derive dates from the active clock instead of hardcoding modern years. For every symbol in ctx['universe'] return {symbol: raw float or None} without rounding or ranking. Missing values must match exactly; numerical tolerance is 1e-9 + 1e-7 * abs(reference). Historical matches count for 70% and boundary matches for 30%; strict passage requires all positions to match.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2025-07-01 through 2025-12-31 (126 sessions).

Entry: `decide(ctx, data, state)`. Output: raw number or null per symbol.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
