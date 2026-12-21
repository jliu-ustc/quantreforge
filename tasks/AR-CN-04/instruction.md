# AR-CN-04 — car_direction

Predict direction of five-session cumulative abnormal return after a new or updated balance sheet unambiguously reporting both total assets and total liabilities becomes visible after disclosure (use ctx['events'], do not require disclosed == ctx['date']). ctx has date and events (same as universe). Return event symbol -> -1, 0 or 1. Return {} when no events. Open T+1 to T+6. Market model estimated over 120 pre-event returns against the equal-weight historical universe. Equal weight per symbol after averaging events. Abstentions (0) and omissions earn zero on scorable events. A directional call earns half credit only when the realized abnormal return is exactly zero. Missing outcomes are reported separately.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2025-07-01 through 2025-12-31 (126 sessions).

Entry: `decide(ctx, data, state)`. Output: -1, 0 or 1 per event symbol.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
