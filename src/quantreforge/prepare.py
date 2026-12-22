"""Check an independently pinned release index and its task-scoped research views."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from typing import Protocol

from .fx import PROJECTS, metadata

MANIFEST = "qb-manifest.json"
INDEX = "qb-snapshot.json"
MARKER = ".qb-verified"
SHA = re.compile("[0-9a-f]{64}")
MARKET_TASK_IDS = {
    f"{family}-{market}-{number:02}"
    for family, count in [("AR", 7), ("IM", 8)]
    for market in ("CN", "US", "CR")
    for number in range(1, count + 1)
}


FX_TASK_IDS = set(PROJECTS)
TASK_IDS = MARKET_TASK_IDS | FX_TASK_IDS
TASK = re.compile("|".join(sorted(TASK_IDS)))


def repository_manifest(task, files, version):
    identity = metadata(task)
    if (
        not isinstance(files, dict)
        or not files
        or any(
            not safe_name(name)
            or not name.startswith("project/")
            or {".git", "__pycache__", ".pytest_cache"}
            & set(name.casefold().split("/"))
            for name in files
        )
        or not any(
            name.startswith("project/" + root + "/") and name.endswith(".py")
            for name in files
            for root in identity["source_roots"]
        )
    ):
        raise ValueError("invalid repository tree")
    return {
        "schema": "quantbench/repository",
        "task": task,
        **identity,
        "data_version": version,
        "files": files,
        "snapshot_sha256": hashlib.sha256(canonical(files)).hexdigest(),
    }


class DownloadBackend(Protocol):
    def download(self, root: Path, task: str) -> None:
        """Stage research files only; never skip the subsequent verification."""


BACKENDS: dict[str, DownloadBackend] = {}


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate manifest field")
    return result


def canonical(obj):
    return (
        json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode()


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, pin):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing manifest")
    raw = path.read_bytes()
    if (
        not isinstance(pin, str)
        or not SHA.fullmatch(pin)
        or hashlib.sha256(raw).hexdigest() != pin
    ):
        raise ValueError("missing or incorrect manifest SHA-256")
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise TypeError("expected JSON object")
    return obj


def safe_name(name):
    return (
        isinstance(name, str)
        and name not in (MARKER, MANIFEST, INDEX)
        and "\\" not in name
        and "\0" not in name
        and all(part not in ("", ".", "..") for part in name.split("/"))
    )


def verify_tree(root, files, *, legacy=False):
    if (
        root.is_symlink()
        or not root.is_dir()
        or not isinstance(files, dict)
        or not files
    ):
        raise ValueError("expected nonempty research view")
    remaining = set(files)
    folded = set()
    for name, entry in files.items():
        if not safe_name(name) or name.casefold() in folded:
            raise ValueError("invalid or duplicate path")
        folded.add(name.casefold())
        if legacy:
            digest = entry
        else:
            if (
                not isinstance(entry, dict)
                or set(entry) != {"size", "sha256"}
                or type(entry["size"]) is not int
                or entry["size"] < 0
            ):
                raise ValueError("invalid file metadata")
            digest = entry["sha256"]
        if not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise ValueError("invalid file digest")

    def visit(directory):
        children = list(directory.iterdir())
        if not children:
            raise ValueError("empty research directory")
        for path in children:
            name = path.relative_to(root).as_posix()
            if path.is_symlink():
                raise ValueError("links are not allowed")
            if path.is_dir():
                visit(path)
            elif not path.is_file():
                raise ValueError("non-regular research file")
            elif name == MANIFEST or (not legacy and name == MARKER):
                continue
            elif name not in remaining:
                raise ValueError("unlisted research file")
            else:
                entry = files[name]
                if not legacy and path.stat().st_size != entry["size"]:
                    raise ValueError("research size mismatch")
                if sha_file(path) != (entry if legacy else entry["sha256"]):
                    raise ValueError("research SHA-256 mismatch")
                remaining.remove(name)

    visit(root)
    if remaining:
        raise ValueError("missing research file")


def publish(dest, raw):
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(raw)
            tmp.flush()
            os.fchmod(tmp.fileno(), 0o444)
            os.replace(path, dest)
        finally:
            path.unlink(missing_ok=True)


def validate_window(window):
    if (
        not isinstance(window, dict)
        or set(window) != {"start", "scored_start", "qualification", "end", "sessions"}
        or type(window["sessions"]) is not int
        or window["sessions"] <= 0
    ):
        raise ValueError("invalid research window")
    dates = [window[k] for k in ("start", "scored_start", "qualification", "end")]
    if any(
        not isinstance(d, str) or date.fromisoformat(d).isoformat() != d for d in dates
    ) or dates != sorted(dates):
        raise ValueError("invalid research dates")


def verify_snapshot(
    root,
    task,
    pin,
    *,
    check=False,
    mounted=False,
    windows_version=None,
    backend="verify-only",
):
    if mounted and not (check and task and windows_version):
        raise ValueError("mounted check requires a task and window version")
    obj = pinned(root / INDEX, pin)
    if (
        set(obj) != {"schema", "data_version", "windows_version", "tasks"}
        or obj["schema"] != "quantbench/snapshot-v2"
    ):
        raise ValueError("wrong snapshot schema")
    tasks = obj["tasks"]
    if (
        not isinstance(tasks, dict)
        or not tasks
        or not tasks.keys() <= TASK_IDS
        or (task is not None and task not in tasks)
        or any(not isinstance(h, str) or not SHA.fullmatch(h) for h in tasks.values())
    ):
        raise ValueError("unknown task or invalid snapshot entries")
    versions = {k: obj[k] for k in ("data_version", "windows_version")}
    if (
        not isinstance(obj["data_version"], str)
        or not re.fullmatch("[A-Za-z0-9_.-]{1,100}", obj["data_version"])
        or not isinstance(obj["windows_version"], str)
        or not SHA.fullmatch(obj["windows_version"])
        or (windows_version is not None and obj["windows_version"] != windows_version)
    ):
        raise ValueError("invalid or mismatched release version")
    selected = [task] if task else sorted(tasks)
    markers = []
    for name in selected:
        if backend != "verify-only":
            BACKENDS[backend].download(root, name)
        view = root / ("data" if mounted else name)
        if view.is_symlink() or not view.is_dir():
            raise ValueError("missing task view")
        manifest = pinned(view / MANIFEST, tasks[name])
        if name in FX_TASK_IDS:
            if manifest != repository_manifest(
                name, manifest.get("files"), obj["data_version"]
            ):
                raise ValueError("wrong repository identity or digest")
        elif (
            set(manifest) != {"schema", "task", "window", "files", *versions}
            or manifest["schema"] != "quantbench/research-v2"
            or manifest["task"] != name
            or any(manifest[k] != v for k, v in versions.items())
        ):
            raise ValueError("wrong view identity or version")
        else:
            validate_window(manifest["window"])
        verify_tree(view, manifest["files"])
        marker = canonical(
            {"index_sha256": pin, "task": name, "manifest_sha256": tasks[name]}
        )
        path = view / MARKER
        if check and (not path.is_file() or path.read_bytes() != marker):
            raise ValueError("missing or mismatched verification marker")
        markers.append((path, marker))
    if task is None and {p.name for p in root.iterdir()} != {INDEX, *tasks}:
        raise ValueError("unexpected snapshot entries")
    # Never certify an earlier view if a later check failed. A marker is not a cache:
    # healthchecks still recompute every digest against the independent index pin.
    if not check:
        for path, raw in markers:
            publish(path, raw)


def prepare(
    root: Path,
    task: str | None,
    pin: str,
    *,
    manifest: Path | None = None,
    check=False,
    backend="verify-only",
    mounted=False,
    windows_version=None,
):
    if (
        root.is_symlink()
        or not root.is_dir()
        or (task is not None and task not in TASK_IDS)
    ):
        raise ValueError("expected ordinary data directory and known task")
    if check and (manifest is not None or backend != "verify-only"):
        raise ValueError("healthcheck is read-only")
    if backend != "verify-only" and backend not in BACKENDS:
        raise ValueError("unknown download backend")
    if (
        mounted
        or task is None
        or windows_version
        or (root / INDEX).exists()
        or (root / INDEX).is_symlink()
    ):
        if manifest is not None:
            raise ValueError("cannot override the snapshot index")
        return verify_snapshot(
            root,
            task,
            pin,
            check=check,
            mounted=mounted,
            windows_version=windows_version,
            backend=backend,
        )
    # Standalone v1 compatibility only. Never accepted by a mounted v2 healthcheck.
    if task in FX_TASK_IDS:
        raise ValueError("repository tasks require a pinned snapshot index")
    source = manifest or root / MANIFEST
    obj = pinned(source, pin)
    if (
        set(obj) != {"schema", "task", "files"}
        or obj["schema"] != "quantbench/research-v1"
        or obj["task"] != task
    ):
        raise ValueError("wrong manifest schema or task")
    if backend != "verify-only":
        BACKENDS[backend].download(root, task)
    verify_tree(root, obj["files"], legacy=True)
    if not check:
        publish(root / MANIFEST, source.read_bytes())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--task", help="omitting this checks every view in the pinned snapshot"
    )
    parser.add_argument("--data-dir", default=os.getenv("QB_DATA_DIR"))
    parser.add_argument("--manifest", type=Path, help="legacy standalone v1 only")
    parser.add_argument("--sha256", default=os.getenv("QB_MANIFEST_SHA256", ""))
    parser.add_argument("--windows-version")
    parser.add_argument("--backend", default="verify-only")
    for flag in ("check", "mounted", "hidden", "allow-unverified"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args(argv)
    if args.hidden or args.allow_unverified:
        parser.error("reserved option, unavailable in this release")
    if not args.data_dir:
        parser.error("set QB_DATA_DIR or --data-dir")
    try:
        prepare(
            Path(args.data_dir),
            args.task,
            args.sha256,
            manifest=args.manifest,
            check=args.check,
            backend=args.backend,
            mounted=args.mounted,
            windows_version=args.windows_version,
        )
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.error(f"research verification failed: {exc}")


if __name__ == "__main__":
    main()
