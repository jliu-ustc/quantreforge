"""Construct one offline synthetic build; publication is not reference certification."""

from pathlib import Path

from .cache import new_cache
from .contracts import DATASET, PROTOCOL, TRACK, load_contract
from .manifests import write_json, write_layer, write_snapshot, write_task_manifest
from .synthetic import generate_raw, normalize
from .views.factor import build_factor_view


def build_synthetic(project: Path, dest: Path | None = None) -> tuple[Path, str]:
    contract = load_contract(project)
    cache = new_cache(dest, project)
    provenance = cache / "provenance"
    provenance.mkdir()
    recipe_pin = write_json(
        provenance / "recipe.json",
        {
            "track": TRACK,
            "protocol_version": PROTOCOL,
            "dataset_id": DATASET,
            "tasks": contract.tasks,
            "windows_version": contract.windows_version,
            "recipe": contract.recipe,
        },
    )
    versions = {
        "data_version": f"{PROTOCOL}-synthetic-{recipe_pin[:16]}",
        "windows_version": contract.windows_version,
    }
    root = cache / "snapshot"
    root.mkdir()
    tasks = {}
    for task in contract.tasks:
        name, market = task["source_task_id"], task["market"]
        window = contract.windows[name]
        raw = generate_raw(market, window, contract.recipe)
        raw_pin = write_layer(cache, "raw", market, raw, recipe_pin)
        panel = normalize(raw, market, contract.recipe)
        canonical_pin = write_layer(cache, "canonical", market, panel, raw_pin)
        view = root / name
        build_factor_view(cache, view, task, window, contract.recipe, canonical_pin)
        tasks[name] = write_task_manifest(view, window, versions)
    # No index is created until *both* research views pass their semantic audits.
    pin = write_snapshot(root, tasks, versions)
    write_json(
        provenance / "output.json",
        {
            "track": TRACK,
            "source": "synthetic",
            "dataset_id": DATASET,
            "protocol_version": PROTOCOL,
            "recipe_sha256": recipe_pin,
            "snapshot_sha256": pin,
            "tasks": tasks,
            **versions,
        },
    )
    return root, pin
