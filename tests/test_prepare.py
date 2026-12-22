import hashlib
import json

import pytest

from quantreforge.prepare import BACKENDS, MANIFEST, main, prepare

TASK = "AR-CN-03"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "data"
    (root / "project").mkdir(parents=True)
    (root / "project/test").write_bytes(b"fixture")
    source = tmp_path / "trusted.json"
    source.write_text(
        json.dumps(
            {
                "schema": "quantbench/research-v1",
                "task": TASK,
                "files": {"project/test": sha(b"fixture")},
            }
        )
    )
    return root, source, sha(source.read_bytes())


def test_cli_verify_and_read_only_healthcheck(tree, monkeypatch):
    root, source, pin = tree
    monkeypatch.setenv("QB_DATA_DIR", str(root))
    monkeypatch.setenv("QB_MANIFEST_SHA256", pin)
    args = ["--task", TASK]
    with pytest.raises(SystemExit):
        main([*args, "--check"])
    main([*args, "--manifest", str(source)])
    manifest = root / MANIFEST
    assert manifest.read_bytes() == source.read_bytes()
    before = manifest.stat()
    main([*args, "--check"])
    assert before == manifest.stat()


@pytest.mark.parametrize("flag", ["--hidden", "--allow-unverified"])
def test_reserved(tree, flag):
    root, source, pin = tree
    with pytest.raises(SystemExit):
        main(
            [
                "--task",
                TASK,
                "--data-dir",
                str(root),
                "--manifest",
                str(source),
                "--sha256",
                pin,
                flag,
            ]
        )
    assert not (root / MANIFEST).exists()


@pytest.mark.parametrize(
    "change",
    ["extra", "symlink", "missing", "changed", "pin", "task", "manifest", "linkdir"],
)
def test_drift(tree, change):
    root, source, pin = tree
    prepare(root, TASK, pin, manifest=source)
    file = root / "project/test"
    task = TASK
    if change == "extra":
        (root / "extra").touch()
    elif change == "symlink":
        file.unlink()
        file.symlink_to(source)
    elif change == "linkdir":
        (root / "dir").symlink_to(root)
    elif change == "missing":
        file.unlink()
    elif change == "changed":
        file.write_text("other")
    elif change == "pin":
        pin = ""
    elif change == "task":
        task = "IM-CR-01"
    else:
        (root / MANIFEST).unlink()
        (root / MANIFEST).write_bytes(b"{}")
    with pytest.raises(ValueError):
        prepare(root, task, pin, check=True)


@pytest.mark.parametrize(
    "files",
    [
        {},
        {"/abs": "0" * 64},
        {"../x": "0" * 64},
        {"x//y": "0" * 64},
        {"project/test": "bad"},
        {"project/test": "0" * 64},
        {MANIFEST: "0" * 64},
    ],
)
def test_bad_inventory_is_not_published(tree, files):
    root, source, _ = tree
    source.write_text(
        json.dumps({"schema": "quantbench/research-v1", "task": TASK, "files": files})
    )
    with pytest.raises(ValueError):
        prepare(root, TASK, sha(source.read_bytes()), manifest=source)
    assert not (root / MANIFEST).exists()


def test_duplicate_json(tree):
    root, source, _ = tree
    source.write_text('{"files":{},"files":{}}')
    with pytest.raises(ValueError, match="duplicate"):
        prepare(root, TASK, sha(source.read_bytes()), manifest=source)


def test_backend_cannot_bypass_check(tree, monkeypatch):
    root, source, pin = tree

    class Stub:
        def download(self, directory, task):
            (directory / "project/test").write_text("corrupted")

    monkeypatch.setitem(BACKENDS, "stub", Stub())
    with pytest.raises(ValueError, match="unknown"):
        prepare(root, TASK, pin, manifest=source, backend="unknown")
    with pytest.raises(ValueError, match="mismatch"):
        prepare(root, TASK, pin, manifest=source, backend="stub")
    assert not (root / MANIFEST).exists()
