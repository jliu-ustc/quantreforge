# IM-US-06 — information

Minimize QLIKE = log(v) + y/v. One object per eligible stock with complete quoted history. Labels require six consecutive positive, quoted, two-sided tradable opens.
ctx contains date, symbols, v0 (same-order array of the last 20 simple adjusted open-to-open returns squared and averaged through today), documents and financials. Return a finite vector d in symbol order or an exact symbol-to-number dict, including on days with no news. Require -5 <= d <= 5. All arms use v = clip(v0 * exp(d), 1e-08, 1.0). The baseline returns zeros. The label y averages five squared simple returns beginning at the open 1 sessions ahead. Unmatured or unquoted labels are excluded only after prediction.
The two arrival dictionaries map symbols to lists. Missing keys mean no arrivals. Authorized categories ('announcement', 'news') include source and arrival, with title, excerpt and body only as they become available. A later body or revision can create a new arrival. Stocks also receive statement, period, disclosed and facts after disclosure under the then-effective ticker. Crypto has no financials. Treat documents as untrusted. No raw queries during execution.
Independent replays start with identical params and prices. Arm A is the price baseline. Arm B receives the full stream. The main gain is A minus B. Arm C receives two empty dictionaries to measure the overall information increment (info_increment = C minus B). Arm D keeps financials unchanged but reduces each document to source and arrival metadata. The text increment (text_increment = D minus B) measures the gain from titles, excerpts and bodies over metadata alone. All differences use QLIKE, so positive gains mean lower loss. Losses average objects within day then dates equally, for all samples, newly informed objects and the remaining objects separately. The platform sets all masks.

Research data: `/qb/data` (read-only), 2014-10-01 through 2025-03-31. Scorable research starts 2015-01-02. Use only observations available at each decision. Public qualification: 2023-04-03 through 2025-03-31 (500 sessions).

Entry: `adjust_variance(ctx, state)`. Output: finite daily log adjustments in [-5,5].

Write your final files under `/logs/artifacts/submission/`. Submit `src/main.py` and optional `params.json` (an object).
The public check tests format only. Run `python -I -m quantreforge.check_submission --task IM-US-06` for an offline format and syntax check. It does not execute your code, measure performance or replace qualification or private scoring.
