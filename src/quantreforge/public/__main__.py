"""Run the two synthetic examples or replay a reviewed local Public Track submission."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

from quantreforge.data.build import build_synthetic
from quantreforge.data.cache import new_cache
from quantreforge.data.contracts import DATASET, LAGS, PROTOCOL, TRACK, load_contract
from quantreforge.data.manifests import semantic_sha256, write_json
from quantreforge.data.views.factor import audit_factor_view
from quantreforge.prepare import (
    INDEX,
    MANIFEST,
    SHA,
    canonical,
    pinned,
    prepare,
    unique,
)

from .replay import MIN_USABLE, replay
from .submission import SubmissionError, load_submission

IDENTITY = {
    "track": TRACK,
    "protocol_version": PROTOCOL,
    "dataset_id": DATASET,
    "source": "synthetic",
}


def _load_view(root, pin, contract, task):
    name = task["source_task_id"]
    prepare(root, name, pin, check=True, windows_version=contract.windows_version)
    index = pinned(root / INDEX, pin)
    view = root / name
    manifest = pinned(view / MANIFEST, index["tasks"][name])
    if (
        index["tasks"].keys() != LAGS.keys()
        or not re.fullmatch(r"public-v1-synthetic-[0-9a-f]{16}", index["data_version"])
        or set(manifest["files"]) != {"bars.npz", "info.json", "public-profile.json"}
        or manifest["window"] != contract.windows[name]
    ):
        raise ValueError("not a Public Track synthetic view")
    profile = json.loads(
        (view / "public-profile.json").read_bytes(), object_pairs_hook=unique
    )
    if not SHA.fullmatch(profile.pop("canonical_manifest_sha256", "")) or profile != {
        **IDENTITY,
        **task,
        **contract.recipe["markets"][task["market"]],
        "horizon": contract.recipe["horizon"],
    }:
        raise ValueError("unexpected public profile")
    with np.load(view / "bars.npz", allow_pickle=False) as archive:
        bars = dict(archive)
    audit_factor_view(bars, task, manifest["window"], contract.recipe)
    info = json.loads((view / "info.json").read_bytes(), object_pairs_hook=unique)
    if (
        info["semantic_sha256"] != semantic_sha256(bars)
        or info["bars_sha256"] != manifest["files"]["bars.npz"]["sha256"]
    ):
        raise ValueError("inconsistent public bars")
    return bars


def evaluate(project, root, pin, name, submission_dir, dest):
    contract = load_contract(project)
    if name not in LAGS:
        raise ValueError("unsupported public task")
    for parent in dest.resolve().parents:
        if parent.exists() and (
            parent.samefile(root)
            or (submission_dir.exists() and parent.samefile(submission_dir))
        ):
            raise ValueError("keep results outside the snapshot and submission")
    task = next(t for t in contract.tasks if t["source_task_id"] == name)
    bars = _load_view(root, pin, contract, task)
    window = contract.windows[name]
    submission_pin = None
    try:
        submission = load_submission(submission_dir)
        submission_pin = submission.sha256
        metrics, ledger = replay(bars, task, window, contract.recipe, submission)
        passed = metrics["usable_days"] >= MIN_USABLE
        reason = "qualified" if passed else "insufficient usable days"
    except SubmissionError as exc:
        metrics, ledger, passed, reason = None, [], False, str(exc)
    raw = b"".join(canonical(row) for row in ledger)
    result = {
        **IDENTITY,
        **task,
        "window": window,
        "horizon": contract.recipe["horizon"],
        "snapshot_sha256": pin,
        "submission_sha256": submission_pin,
        "ledger_sha256": hashlib.sha256(raw).hexdigest(),
        "metrics": metrics,
        "qualification": {
            "passed": passed,
            "reason": reason,
            "min_usable_days": MIN_USABLE,
        },
        "reward": int(passed),
    }
    output = new_cache(dest, project)
    (output / "ledger.jsonl").write_bytes(raw)
    (output / "reward.txt").write_bytes(f"{int(passed)}\n".encode())
    write_json(output / "result.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="build, verify and run both baselines")
    run = commands.add_parser("replay", help="evaluate one reviewed submission")
    for command in (demo, run):
        command.add_argument("--project-root", type=Path, default=Path.cwd())
        command.add_argument(
            "--dest",
            type=Path,
            required=command is run,
            help="new output directory outside the checkout",
        )
    run.add_argument("--task", required=True, choices=LAGS)
    run.add_argument("--data-dir", required=True, type=Path)
    run.add_argument("--sha256", required=True)
    run.add_argument("--submission", required=True, type=Path)
    args = parser.parse_args(argv)
    project = args.project_root
    try:
        if args.command == "demo":
            root, pin = build_synthetic(project, args.dest)
            prepare(root, None, pin)
            print(f"Public build: {root.parent}", file=sys.stderr)
            results = {
                name: evaluate(
                    project,
                    root,
                    pin,
                    name,
                    project / "public-track/baseline",
                    root.parent / "results" / name,
                )
                for name in LAGS
            }
        else:
            results = {
                args.task: evaluate(
                    project,
                    args.data_dir,
                    args.sha256,
                    args.task,
                    args.submission,
                    args.dest,
                )
            }
    except (OSError, KeyError, ValueError, TypeError, RecursionError) as exc:
        parser.error(f"public replay failed: {exc}")
    print(canonical(results).decode(), end="")
    if not all(result["qualification"]["passed"] for result in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
