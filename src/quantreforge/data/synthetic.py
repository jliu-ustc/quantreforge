"""Deterministic teaching data. No actual securities, exchange calendars or event records."""

import numpy as np


def _calendar(market, window):
    dates = np.arange(
        np.datetime64(window["start"]),
        np.datetime64(window["end"]) + 1,
        dtype="datetime64[D]",
    )
    if market == "CN":
        # Fake trading holidays: retain the endpoints and the exact qualification count.
        days = dates[np.is_busday(dates)]
        start = days.searchsorted(np.datetime64(window["qualification"]))
        n = window["sessions"]
        if n < 2 or len(days) - start < n:
            raise ValueError("insufficient synthetic weekdays")
        indices = start + np.arange(n) * (len(days) - start - 1) // (n - 1)
        dates = np.concatenate((days[:start], days[indices]))
    return dates.astype("<U10")


def generate_raw(market, window, recipe):
    """Integer cents and lots/base units keep the source independent of floating-point RNGs."""
    dates = _calendar(market, window)
    symbols = np.array(
        [f"SIM{market}{j:03}" for j in range(recipe["symbols"])], dtype="<U8"
    )
    t = np.arange(len(dates), dtype="<i8")[:, None]
    j = np.arange(len(symbols), dtype="<i8")[None, :]
    price = 4000 + 211 * j + t // 5 + (t * (j + 7) + j * j) % 431
    close = price + ((t + 3) * (j + 13)) % 97 - 48
    volume = 1000 + ((t + 1) * (j + 33) + j * 47) % 1777
    raw = {
        "dates": dates,
        "symbols": symbols,
        "open_cents": price,
        "close_cents": close,
        "high_cents": np.maximum(price, close) + 9,
        "low_cents": np.minimum(price, close) - 9,
        "quantity": volume,
    }
    if market == "CN":
        # Each month's synthetic roster is determined by the preceding month, not by returns.
        previous = dates.astype("datetime64[M]").astype("<i8")[:, None] - 1
        raw["previous_month_member"] = (j - previous) % len(symbols) < recipe["members"]
        raw["suspended"] = (t + j * 19) % 283 == 0
        raw["turnover_bp"] = 10 + volume % 390
    elif market == "CR":
        raw["complete_bar"] = (t + j * 31) % 487 != 0
    else:
        raise ValueError("unsupported market")
    return raw


def _crypto_members(amount, complete, count):
    # Input symbols are ascending, hence stable ties use the pair identifier.
    windows = np.lib.stride_tricks.sliding_window_view
    scores = windows(amount[:-1], 30, axis=0).sum(axis=-1)
    valid = windows(complete[:-1], 30, axis=0).all(axis=-1)
    order = np.argsort(-np.where(valid, scores, -1), axis=1, kind="stable")
    member = np.zeros_like(complete)
    top = order[:, :count]
    np.put_along_axis(member[30:], top, np.take_along_axis(valid, top, axis=1), axis=1)
    return member


def normalize(raw, market, recipe):
    """Synthetic prices have identity adjustment. Missing quotes stay missing, never zero."""
    quantity = raw["quantity"] * (100 if market == "CN" else 1)
    amount_cents = quantity * raw["close_cents"]
    panel = {"dates": raw["dates"], "symbols": raw["symbols"]}
    if market == "CN":
        member = raw["previous_month_member"]
        quoted = ~raw["suspended"]
        panel["turnover_pct"] = np.where(quoted, raw["turnover_bp"] / 100, np.nan)
    else:
        quoted = raw["complete_bar"]
        member = _crypto_members(amount_cents, quoted, recipe["members"])
        panel["complete_bar"] = quoted
    for name in ("open", "high", "low", "close"):
        panel[name] = np.where(quoted, raw[name + "_cents"] / 100, np.nan)
    panel.update(
        volume=np.where(quoted, quantity, np.nan),
        amount=np.where(quoted, amount_cents / 100, np.nan),
        member=member,
        quoted=quoted,
        eligible=member & quoted,
    )
    return panel
