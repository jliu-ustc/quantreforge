# AR-CR-04 — car_direction

Predict direction of five-session cumulative abnormal return after first active-pool entry. ctx has date and events (same as universe). Return event symbol -> -1, 0 or 1. Return {} when no events. Open T+2 to T+7. Market model estimated over 28 pre-event returns against the equal-weight historical universe. Equal weight per symbol after averaging events. Abstentions (0) and omissions earn zero on scorable events. A directional call earns half credit only when the realized abnormal return is exactly zero. Missing outcomes are reported separately.

Research data: `/qb/data` (read-only), 2017-08-17 through 2025-12-31. Scorable research starts 2018-01-01. Use only observations available at each decision. Public qualification: 2025-08-28 through 2025-12-31 (126 sessions).

Entry: `decide(ctx, data, state)`. Output: -1, 0 or 1 per event symbol.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
