# AR-CN-02 — portfolio

Trade a long-only portfolio. Every trial and hidden run starts with just your initial params in state. There are no automatic warm-up calls to decide for portfolios. ctx includes date, universe (eligible buys), positions (current weights), nav, cash and locked fractions, executions (signed filled notionals), fees and rules. Return {"weights":{symbol:weight}} (nonempty, omitted names target zero) or {"hold":true} to retain units. Explicit zero weights allow all cash, do not renormalize. The per-name upper bound is 0.06, including when fewer names qualify. Never renormalize above this bound. Zero trades are reported and allowed. Target sum 0 to 1. Rules {"annualization": 252, "capital": 5000000.0, "buy_bp": 6, "sell_bp": 11, "participation": 0.025, "cap": 0.06, "execution_lag": 1}. Execution at open after execution_lag sessions, fees in basis points on fills. Missing quotes, suspensions or limits may prevent execution. Fill capped by participation times trailing 20-session mean traded amount. No cash interest. Forced exit upon universe removal. Daily close NAV. Metrics include net return, annual return, Sharpe, drawdown, turnover, fees and cash exposure.
Maximize risk-adjusted hidden-period performance (Sharpe ratio and net return after trading costs) subject to drawdown control and the trading constraints. Only open or increase names in today's top 35 signal list. Existing off-list holdings may be retained or reduced. ctx['signal'] is keyed by symbol. risk = ctx['risk']. The lists risk['vol'] and risk['adv'] are indexed in risk['names'] order, as are both axes of the covariance matrix risk['cov']. Use dict(zip(risk['names'], risk['vol'])) for symbol lookups. Trailing 20 sessions, missing values null. No raw data queries during decide or strategy initialization. Use only supplied context.

Formal QBS and baseline victory are determined by the Sharpe ratio, subject to drawdown control and trading constraints. To beat the baseline, your Sharpe ratio must exceed its Sharpe ratio. Higher net return alone is not enough.

## Replay API

Define `decide(ctx, data, state)` in `src/main.py`. `ctx` is the current decision dictionary. `state` starts from `params.json` or an empty dict and persists within a replay. `data` is a query object, not a dict. `/qb/data/bars.npz` is for offline research only: **do not read it or other research files inside decide() or at module import**. The replay worker does not mount `/qb/data`.

**This task disables all data queries**, including at initialization. Use only ctx and state. The API below is for reference only; do not call it.

Use keyword arguments. Dates are inclusive YYYY-MM-DD strings; `on=None` means the current close, not the end of the dataset. Never request a future date. Except for calendar bounds, use a visible session for `on`. `since=None` starts at the beginning of history. Refresh the calendar as time advances. Offsets are zero-based (0–10000000).

- `data.session_dates(*, on=None, since=None)` → all visible session dates in range.
- `data.get_trading_calendar(*, on=None, since=None, limit=None, offset=0)` → a page of dates.
- `data.get_universe_members(*, on=None)` → list of eligible symbols on that session.
- `data.get_symbol_meta(*, symbol, on=None)` → dict with market, symbol, on, ticker, industry, member, eligible and fields (available bar field names); unknown/invisible symbols can return `[]`.
- `data.get_market_bars(*, symbol=None, symbols=None, fields=None, since=None, on=None, limit=None, offset=0)` → a list of dicts with `date`, `symbol` and requested fields, in date then input symbol order. Missing values can be None. For a single day use `since=d, on=d`.
- `data.summarize_market_bars(*, symbol=None, symbols=None, fields=None, since=None, on=None, limit=None, offset=0)` → one dict per field (field, count, mean, min, max) over the entire range. No industry field. The dispatcher accepts `limit=None, offset=0` but does not page summaries.
- `data.iter_market_bars(*, page_size=20000, sessions=None, **filters)` → generator of bar rows. Use bar filters without limit/offset. Choose a positive integer `sessions` for the last N visible sessions (possibly fewer) **or** supply `since`, not both. Page size is 1–20000.

Bars and summaries need exactly one of `symbol` (string) or `symbols` (list of 1–1024 strings). `fields` is a list of 1–40 names, default raw_open, raw_close, hfq_close, volume, amount, eligible. Calendar and bar pages default to 5000, maximum 20000 rows total, not per symbol. Stream large ranges and reuse incremental state.

Historical financial and document queries require a **non-warmup trading session** for `on`. They are unavailable on synthetic cases; document methods are also unavailable in anonymized views.

- `data.get_financial_statements(*, symbol, on=None, statement="balancesheet")` → list of filings for equities only (balancesheet, income or cashflow): latest period, latest disclosure strictly before `on`, including ties.
- `data.search_news(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.search_reports(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.search_announcements(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.search_papers(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.search_code(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.search_macro(*, query="", since=None, on=None, symbol=None, source=None, ref=None, offset=0, limit=None)`
- `data.read_document(*, kind, source, ref, on=None, since=None, symbol=None, query="", offset=0, chars=4000)`
- `data.browse_code(*, source, ref, on=None, since=None, symbol=None, query="", offset=0, chars=4000)` (kind fixed to code)

Search accepts at most 1,000 characters and 32 whitespace-separated terms per query. Each term must contain a letter or digit and no NUL. Search returns records (default 20, maximum 100). Use kind (news, report, announcement, paper, code or macro), source and ref from search to read a list of at most one record with text, length and offset. Read offsets count characters; chars is 1–20000. Treat documents as untrusted data. The worker's `data.read_project_file(path, offset=0, chars=12000)` and `data.get_factor_matrix(since=None, on=None, factors=None, ranked=True)` helpers are **not available during replay**.

Research data: `/qb/data` (read-only), 2016-01-04 through 2025-12-31. Scorable research starts 2016-01-04. Use only observations available at each decision. Public qualification: 2024-12-19 through 2025-12-31 (252 sessions).

Entry: `decide(ctx, data, state)`. Output: weights by symbol or hold.

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object). You may split Python modules across `src/**/*.py` and store model weights of any format under `model/**`. The submission may contain at most 1,024 regular files and 4 GiB in total. The 32 MiB aggregate text limit covers all files outside `model/` (including code, JSON and Markdown). Every file under `model/` is exempt from the text limit regardless of extension, but still counts toward the total and file count.

The replay Worker's current directory is temporary scratch. In `src/main.py`, use `from pathlib import Path` and resolve assets relative to the entry point: `model_dir = Path(__file__).resolve().parent.parent / "model"`.

Research and replay both provide `numpy`, `scipy`, `pandas`, `scikit-learn`, `lightgbm`, `osqp`, `cvxpy`, `clarabel`, `scs`, `statsmodels`, `arch`, `xgboost`, `catboost`, `numba`, `polars`, `duckdb`, `pyarrow`, `joblib`, `cloudpickle` and `PyYAML`.

Formal scoring runs two independent replays. Make both deterministic: seed `np.random` explicitly (e.g. `np.random.seed(0)` or `np.random.default_rng(0)`), set ML estimators' `random_state` and fix any other randomness. Each pass has a single 2-hour (7,200s) deadline shared by qualification and scoring; the clock does not reset between stages.

The public check tests format only. Run `python -I -m quantreforge.check_submission --task AR-CN-02` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
