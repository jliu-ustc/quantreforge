"""Public-v1 teaching metric: causal daily factor decisions and delayed RankIC."""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from .submission import Submission, SubmissionError

MIN_USABLE = 60


def ranks(values):
    """Centered midranks scaled to [-1, 1]; neutral for missing controls."""
    valid = np.isfinite(values)
    x = values[valid]
    result = np.zeros(len(values))
    if len(x) > 1:
        diff = (x[:, None] > x).sum(axis=1) - (x[:, None] < x).sum(axis=1)
        result[valid] = diff / (len(x) - 1)
    return result


def rank_ic(prediction, target):
    x, y = ranks(prediction), ranks(target)
    scale = math.sqrt(float(x @ x) * float(y @ y))
    return round(float(x @ y) / scale, 12) if scale else None


def _controls(bars, t, idx):
    # Five close-to-close moves, all known by today's close. Missing history
    # yields a neutral control rank, never a backfill from the next quote.
    close = bars["close"][t - 5 : t + 1, idx]
    amount = bars["amount"][t - 5 : t + 1, idx]
    moves = close[1:] / close[:-1] - 1
    local = (
        bars["turnover_pct"][t, idx]
        if "turnover_pct" in bars
        else amount[-1] / amount[:-1].mean(axis=0)
    )
    return [close[-1], bars["volume"][t, idx], moves[-1], moves.std(axis=0), local]


def _predict(history, features):
    x = np.concatenate([row[1] for row in history])
    y = np.concatenate([row[2] for row in history])

    def ridge(k):
        design = x[:, :k]
        gram = design.T @ design + np.eye(k)
        beta = np.linalg.solve(gram, design.T @ y)
        return np.round(features[:, :k] @ beta, 12)

    width = features.shape[1]
    return ridge(width - 1), ridge(width)


@dataclass
class Decision:
    t: int
    idx: np.ndarray
    factor: np.ndarray
    features: np.ndarray
    predictions: tuple | None


def _settle(bars, decision, lag, today, history):
    """First access to either endpoint for this decision. Never edit an earlier row."""
    t, idx = decision.t, decision.idx
    entry = t + lag
    event = {
        "signal_date": str(bars["dates"][t]),
        "entry_date": str(bars["dates"][entry]),
        "warmup": decision.predictions is None,
    }
    mask = bars["quoted"][entry, idx] & bars["quoted"][today, idx]
    entry_open, exit_open = bars["open"][entry, idx], bars["open"][today, idx]
    mask &= np.isfinite(entry_open) & (entry_open > 0)
    mask &= np.isfinite(exit_open) & (exit_open > 0)
    target = np.full(len(idx), np.nan)
    with np.errstate(over="ignore"):
        target[mask] = exit_open[mask] / entry_open[mask] - 1
    mask = np.isfinite(target)
    target = target[mask]
    event["pairs"] = len(target)
    event["trainable"] = len(target) >= 3 and bool(np.ptp(target) > 0)
    if not event["trainable"]:
        return event
    history.append((event["signal_date"], decision.features[mask], ranks(target)))
    if decision.predictions is not None:
        base, augmented = decision.predictions
        standalone_ic = rank_ic(decision.factor[mask], target)
        base_ic = rank_ic(base[mask], target)
        augmented_ic = rank_ic(augmented[mask], target)
        delta = (
            None
            if base_ic is None or augmented_ic is None
            else round(augmented_ic - base_ic, 12)
        )
        event.update(
            standalone_rank_ic=standalone_ic,
            baseline_rank_ic=base_ic,
            augmented_rank_ic=augmented_ic,
            delta_rank_ic=delta,
        )
    return event


def _summarize(ledger):
    matured = [
        event for row in ledger if (event := row["settlement"]) and not event["warmup"]
    ]
    metrics = (
        "standalone_rank_ic",
        "baseline_rank_ic",
        "augmented_rank_ic",
        "delta_rank_ic",
    )
    usable = [
        event for event in matured if all(event.get(k) is not None for k in metrics)
    ]
    sessions = sum(not row["warmup"] for row in ledger)
    return {
        "qualification_sessions": sessions,
        "matured_days": len(matured),
        "pending_days": sessions - len(matured),
        "usable_days": len(usable),
        **{
            k: round(math.fsum(day[k] for day in usable) / len(usable), 12)
            if usable
            else None
            for k in metrics
        },
    }


def replay(bars, task, window, recipe, submission: Submission):
    """Replay an audited view with fresh state. Only plain current values cross into decide."""
    lag = task["lag"]
    delay = lag + recipe["horizon"]
    dates = bars["dates"]
    first = len(dates) - window["sessions"]
    start = first - recipe["warmup_sessions"]
    if start < 5:
        raise ValueError("insufficient control history")
    submission = submission.fresh()
    history = deque(maxlen=recipe["training_sessions"])
    pending = deque()
    ledger = []
    for t in range(start, len(dates)):
        date = str(dates[t])
        warmup = t < first
        event = None
        if len(pending) == delay:
            event = _settle(bars, pending.popleft(), lag, t, history)
        idx = np.flatnonzero(bars["eligible"][t])
        symbols = bars["symbols"][idx].tolist()
        ctx = {"date": date, "warmup": warmup, "universe": symbols.copy()}
        for key in ("close", "amount", "turnover_pct"):
            if key in bars:
                ctx[key] = dict(zip(symbols, bars[key][t, idx].tolist(), strict=True))
        try:
            factors = submission.factors(ctx)
        except SubmissionError as exc:
            raise SubmissionError(f"{date}: {exc}") from exc
        # Preserve Python's exact int/float ordering before NumPy can merge large ints.
        order = {v: i for i, v in enumerate(sorted(set(factors.values())))}
        factor = np.array([order[v] for v in factors.values()])
        features = np.column_stack(
            [ranks(x) for x in (*_controls(bars, t, idx), factor)]
        )
        predictions = None
        row = {
            "date": date,
            "warmup": warmup,
            "factors": factors,
            "training_sessions": len(history),
            "latest_training_signal": history[-1][0] if history else None,
            "settlement": event,
        }
        if not warmup:
            if len(history) != history.maxlen:
                raise ValueError("insufficient mature ridge history")
            predictions = _predict(history, features)
            for key, scores in zip(("baseline", "augmented"), predictions, strict=True):
                row[key] = dict(zip(symbols, scores.tolist(), strict=True))
        pending.append(Decision(t, idx, factor, features, predictions))
        ledger.append(row)
    return _summarize(ledger), ledger
