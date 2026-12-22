"""Public v1 is a separate two-task protocol, not an alternative formal data pin."""

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path

from quantreforge.prepare import MARKET_TASK_IDS, unique, validate_window

TRACK = "public"
PROTOCOL = "public-v1"
DATASET = "qb-public-cncr-eod-v1"
LAGS = {"AR-CN-03": 1, "AR-CR-03": 2}
SUPPORTED_MARKETS = {
    "CN": {
        "timezone": "Asia/Shanghai",
        "calendar": "synthetic-weekdays-qualification-aligned",
        "universe": "previous-month-end-effective-next-month",
        "adjustment": "identity",
        "currency": "CNY",
    },
    "CR": {
        "timezone": "UTC",
        "calendar": "daily",
        "universe": "prior-30-complete-days-quote-volume-desc-symbol-asc",
        "adjustment": "identity",
        "currency": "USDT",
    },
}


@dataclass(frozen=True)
class Contract:
    recipe: dict
    tasks: tuple[dict, ...]
    windows: dict[str, dict]
    windows_version: str


def load_contract(root: Path) -> Contract:
    def read(name):
        return json.loads(
            (root / "public-track" / name).read_bytes(), object_pairs_hook=unique
        )

    catalog = read("catalog.json")
    tasks = tuple(
        {
            "public_task_id": f"{PROTOCOL}/{task}",
            "source_task_id": task,
            "market": task[3:5],
            "lag": lag,
        }
        for task, lag in LAGS.items()
    )
    if catalog != {
        "track": TRACK,
        "protocol_version": PROTOCOL,
        "dataset_id": DATASET,
        "tasks": list(tasks),
    }:
        raise ValueError("unexpected public task mapping")
    recipe = read("dataset-v1.json")
    if (
        recipe["dataset_id"] != DATASET
        or recipe["source"] != "synthetic"
        or recipe["generator"] != "integer-bars-v1"
        or recipe["frequency"] != "1d"
        or (recipe["warmup_sessions"], recipe["training_sessions"], recipe["horizon"])
        != (140, 126, 5)
        or not 3 <= recipe["members"] < recipe["symbols"] <= 100
        or recipe["markets"] != SUPPORTED_MARKETS
    ):
        raise ValueError("unsupported synthetic recipe")
    # Hash exactly the bytes parsed, including the other 43 market windows.
    raw = (root / "tasks/research-windows.csv").read_bytes()
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))
    table = {row.pop("task"): row for row in rows}
    if len(table) != len(rows) or table.keys() != MARKET_TASK_IDS:
        raise ValueError("invalid window catalog")
    for row in table.values():
        row["sessions"] = int(row["sessions"])
        validate_window(row)
    windows = {task: table[task] for task in LAGS}
    return Contract(recipe, tasks, windows, hashlib.sha256(raw).hexdigest())
