"""Re-export a verified public checkout without Git history or local artifacts."""

import argparse
import hashlib
import tempfile
from pathlib import Path

from quantreforge.prepare import TASK_IDS, pinned, sha_file

INVENTORY = "release-manifest.json"
SCHEMA = "quantreforge/public-v1"
TASK_FILES = (
    "task.toml",
    "instruction.md",
    "environment/docker-compose.yaml",
    "tests/Dockerfile",
    "tests/check.py",
    "tests/test.sh",
    "tests/docker-compose.yaml",
)
PUBLIC = (
    ".env.example",
    ".gitignore",
    "README.md",
    "pyproject.toml",
    "quantreforge.yaml",
    "scripts/export_public_release.py",
    "tasks/catalog.csv",
    "tasks/repositories.csv",
    "scripts/public_check.py",
    "src/quantreforge/fx.py",
    "tasks/research-windows.csv",
    "src/quantreforge/__init__.py",
    "src/quantreforge/prepare.py",
    "src/quantreforge/check_submission.py",
    "src/quantreforge/protocol.py",
    "src/quantreforge/gateway.py",
    "src/quantreforge/offline_pi.py",
    "src/quantreforge/data/__init__.py",
    "src/quantreforge/data/__main__.py",
    "src/quantreforge/data/build.py",
    "src/quantreforge/data/cache.py",
    "src/quantreforge/data/contracts.py",
    "src/quantreforge/data/manifests.py",
    "src/quantreforge/data/synthetic.py",
    "src/quantreforge/data/views/__init__.py",
    "src/quantreforge/data/views/factor.py",
    "src/quantreforge/public/__init__.py",
    "src/quantreforge/public/__main__.py",
    "src/quantreforge/public/replay.py",
    "src/quantreforge/public/submission.py",
    "public-track/README.md",
    "public-track/baseline/src/main.py",
    "public-track/catalog.json",
    "public-track/dataset-v1.json",
    "public-track/schemas/layer.schema.json",
    "public-track/schemas/output.schema.json",
    "docker/runtime/Dockerfile",
    "docker/runtime/Dockerfile.dockerignore",
    "docker/runtime/wheelhouse/requirements.txt",
    "tests/test_prepare.py",
    "tests/test_check_submission.py",
    "tests/test_gateway.py",
    "tests/test_offline_pi.py",
    "tests/test_public_data_snapshot.py",
    "tests/test_public_replay.py",
)


def allowlist():
    return set(PUBLIC) | {
        f"tasks/{task}/{name}" for task in TASK_IDS for name in TASK_FILES
    }


def export(root: Path, dest: Path, pin: str):
    root = root.resolve(strict=True)
    source = root / INVENTORY
    manifest = pinned(source, pin)
    if manifest.get("schema") != SCHEMA or manifest["files"].keys() != allowlist():
        raise ValueError("unexpected public release inventory")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("choose a new release directory")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "release"
        stage.mkdir()
        for rel, digest in {**manifest["files"], INVENTORY: pin}.items():
            path = root / rel
            if path.resolve() != path or not path.is_file():
                raise ValueError(f"missing or linked file: {rel}")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"release hash mismatch: {rel}")
            out = stage / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            out.chmod(0o755 if rel.endswith("/tests/test.sh") else 0o644)
        stage.rename(dest)
    return sha_file(dest / INVENTORY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument(
        "--sha256", required=True, help="independent release manifest pin"
    )
    args = parser.parse_args()
    print(export(Path(__file__).resolve().parents[1], args.dest, args.sha256))
