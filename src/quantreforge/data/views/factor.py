"""Whitelisted public AR-03 inputs only. No research database or precomputed targets."""

import shutil

import numpy as np

from quantreforge.prepare import sha_file

from ..contracts import DATASET, PROTOCOL, TRACK
from ..manifests import semantic_sha256, write_json

COMMON = {
    "dates",
    "symbols",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "member",
    "eligible",
    "quoted",
}
EXTRA = {"CN": "turnover_pct", "CR": "complete_bar"}


def audit_factor_view(bars, task, window, recipe):
    market = task["market"]
    if set(bars) != COMMON | {EXTRA[market]}:
        raise ValueError("unexpected public factor fields")
    dates, symbols = bars["dates"].tolist(), bars["symbols"].tolist()
    n = window["sessions"]
    if (
        len(dates) < n + recipe["warmup_sessions"] + 63
        or dates != sorted(set(dates))
        or dates[0] != window["start"]
        or dates[-1] != window["end"]
        or dates[-n] != window["qualification"]
        or window["scored_start"] not in dates
        or symbols != sorted(set(symbols))
        or len(symbols) != recipe["symbols"]
    ):
        raise ValueError("invalid public calendar or symbols")
    flags = {"member", "eligible", "quoted", "complete_bar"}
    for name in set(bars) - {"dates", "symbols"}:
        values = bars[name]
        dtype = np.bool_ if name in flags else np.float64
        if values.shape != (len(dates), len(symbols)) or values.dtype != dtype:
            raise ValueError("invalid factor matrix")
        if name not in flags and not np.array_equal(
            np.isfinite(values), bars["quoted"]
        ):
            raise ValueError("inconsistent public quote mask")
    if not np.array_equal(bars["eligible"], bars["member"] & bars["quoted"]):
        raise ValueError("invalid public eligibility")
    if market == "CR" and not np.array_equal(bars["complete_bar"], bars["quoted"]):
        raise ValueError("incomplete public crypto quote")
    # Ensure there are enough quoted endpoints for a mature rolling history before scoring.
    lag, horizon = task["lag"], recipe["horizon"]
    start = len(dates) - n - recipe["warmup_sessions"]
    end = len(dates) - lag - horizon
    usable = (
        bars["eligible"][start:end]
        & bars["quoted"][start + lag : end + lag]
        & bars["quoted"][start + lag + horizon :]
    ).sum(axis=1) >= 3
    before = recipe["warmup_sessions"] - lag - horizon
    if (
        usable[:before].sum() < recipe["training_sessions"]
        or not usable[recipe["warmup_sessions"] :].any()
    ):
        raise ValueError("insufficient mature synthetic cross-sections")


def build_factor_view(cache, view, task, window, recipe, canonical_pin):
    market = task["market"]
    view.mkdir()
    path = view / "bars.npz"
    shutil.copyfile(cache / "canonical" / f"{market}.npz", path)
    with np.load(path, allow_pickle=False) as archive:
        bars = dict(archive)
    audit_factor_view(bars, task, window, recipe)
    write_json(
        view / "info.json",
        {
            "market": market,
            "start": window["start"],
            "end": window["end"],
            "fields": sorted(bars),
            "bars_sha256": sha_file(path),
            "semantic_sha256": semantic_sha256(bars),
        },
    )
    write_json(
        view / "public-profile.json",
        {
            "track": TRACK,
            "protocol_version": PROTOCOL,
            "dataset_id": DATASET,
            "source": "synthetic",
            "canonical_manifest_sha256": canonical_pin,
            "horizon": recipe["horizon"],
            **task,
            **recipe["markets"][market],
        },
    )
