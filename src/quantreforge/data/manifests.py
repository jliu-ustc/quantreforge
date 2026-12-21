"""Keep source lineage outside the strict prepare v2 root; bind it via each public profile."""

import hashlib
from pathlib import Path

import numpy as np

from quantreforge.prepare import INDEX, MANIFEST, canonical, sha_file


def write_json(path: Path, obj: dict) -> str:
    with path.open("xb") as stream:
        stream.write(canonical(obj))
    return sha_file(path)


def semantic_sha256(arrays: dict[str, np.ndarray]) -> str:
    """Hash the logical columns in sorted order, independent of NPZ container metadata."""
    digest = hashlib.sha256()
    for key, column in sorted(arrays.items()):
        if column.dtype.kind not in "biUf":
            raise ValueError("unsupported public column dtype")
        data = column.astype(column.dtype.newbyteorder("<"), copy=False)
        if data.dtype.kind == "f":
            data = data.copy()
            data[np.isnan(data)] = np.nan
            data[data == 0] = 0.0
        digest.update(canonical([key, data.dtype.str, data.shape]))
        digest.update(data.tobytes(order="C"))
    return digest.hexdigest()


def write_layer(cache, layer, market, arrays, parent_sha256):
    path = cache / layer / f"{market}.npz"
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as stream:
        np.savez(stream, **dict(sorted(arrays.items())))
    record = {
        "schema": "quantbench/public-layer-v1",
        "layer": layer,
        "market": market,
        "parent_sha256": parent_sha256,
        "file": path.relative_to(cache).as_posix(),
        "size": path.stat().st_size,
        "sha256": sha_file(path),
        "semantic_sha256": semantic_sha256(arrays),
        "sessions": len(arrays["dates"]),
        "symbols": len(arrays["symbols"]),
    }
    return write_json(cache / "provenance" / f"{market}-{layer}.json", record)


def write_task_manifest(view, window, versions):
    files = {}
    for name in ("bars.npz", "info.json", "public-profile.json"):
        path = view / name
        files[name] = {"size": path.stat().st_size, "sha256": sha_file(path)}
    return write_json(
        view / MANIFEST,
        dict(
            schema="quantbench/research-v2",
            task=view.name,
            window=window,
            files=files,
            **versions,
        ),
    )


def write_snapshot(root, tasks, versions):
    return write_json(
        root / INDEX, dict(schema="quantbench/snapshot-v2", tasks=tasks, **versions)
    )
