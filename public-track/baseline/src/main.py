def decide(ctx, data, state):
    previous = state.get("previous", {})
    close = ctx["close"]
    liquidity = ctx.get("turnover_pct", ctx["amount"])
    factors = {}
    for symbol in ctx["universe"]:
        old = previous.get(symbol, [close[symbol], liquidity[symbol]])
        ratio = liquidity[symbol] / old[1]
        if "turnover_pct" in ctx:
            factors[symbol] = ratio - 1
        else:
            factors[symbol] = (close[symbol] / old[0] - 1) / ratio
    state["previous"] = {s: [close[s], liquidity[s]] for s in ctx["universe"]}
    return factors
