# AR-US-03 — incremental_rank_ic

Investigate the current stock price relative to its historical range. Return one finite numeric factor per ctx['universe'] symbol every day. ctx includes date, close and amount keyed by symbol, turnover_pct for CN, and warmup. Up to 140 prior sessions initialize a rolling ridge fit. The target is adjusted open T+1 to T+6. A common 126-matured-session model of price, volume, volatility and market-specific controls is compared with the same model adding only your ranked feature. We report standalone, baseline and augmented daily RankIC and changes. A separate diagnostic compares standalone RankIC signs over the last 126 development sessions and the hidden period, requiring at least 60 usable days and absolute HAC t-statistic of 1.96 or more in each.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2024-09-27 through 2025-03-31 (126 sessions).

Entry: `decide(ctx, data, state)`. Output: finite factor per symbol.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. It does not measure performance or replace qualification or private scoring.
