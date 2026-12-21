"""Public shape checks only. Never import, run or evaluate submitted code."""

import ast
import json
import re
import stat
import symtable
import sys
from pathlib import Path

IM_FUNCTIONS = {
    "02": ("fit", "predict"),
    "03": ("update_schedule",),
    "04": ("estimate_cov",),
    "05": ("calibrate",),
    "06": ("adjust_variance",),
    "07": ("scale_exposure",),
}


def inventory(root):
    # This checker is also shipped standalone in the verifier container.
    if not root.is_dir() or root.resolve() != root.absolute():
        raise ValueError("invalid root")
    files, seen = set(), set()
    total = text = 0
    folders = [root]
    while folders:
        folder = folders.pop()
        entries = list(folder.iterdir())
        if not entries and folder != root:
            raise ValueError("empty directory")
        for path in entries:
            name = path.relative_to(root).as_posix()
            if (
                not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", path.name)
                or len(name) > 512
                or name.count("/") >= 16
                or name.casefold() in seen
            ):
                raise ValueError("invalid or ambiguous path")
            seen.add(name.casefold())
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                folders.append(path)
                continue
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_blocks * 512 < info.st_size
            ):
                raise ValueError("invalid file")
            files.add(name)
            total += info.st_size
            if not name.startswith("model/"):
                text += info.st_size
            if len(files) > 1024 or total > 4 << 30 or text > 32 << 20:
                raise ValueError("submission too large")
    return files


def check(root, task):
    files = inventory(root)

    def read(path):
        if path not in files:
            raise ValueError("missing file")
        return (root / path).read_text(encoding="utf-8")

    def obj(path):
        value = json.loads(read(path))
        if not isinstance(value, dict):
            raise TypeError("expected JSON object")

        def depth(item, level=0):
            if isinstance(item, (list, dict)):
                if level >= 64:
                    raise ValueError("JSON nesting exceeds 64")
                for child in item.values() if isinstance(item, dict) else item:
                    depth(child, level + 1)

        depth(value)
        return value

    def source(path, pattern):
        return re.fullmatch(pattern, path) and any(
            isinstance(node, ast.FunctionDef) for node in ast.parse(read(path)).body
        )

    if "params.json" in files:
        obj("params.json")
    if task.startswith("FX-"):
        audit = obj("audit.json")
        tests, patches = audit["tests"], audit["patches"]
        return (
            set(audit) == {"verdict", "tests", "patches"}
            and isinstance(tests, list)
            and 1 <= len(tests) <= 4
            and len(set(tests)) == len(tests)
            and all(source(path, r"tests/test_\w+\.py") for path in tests)
            and isinstance(patches, dict)
            and (
                (audit["verdict"] == "clean" and not patches)
                or (audit["verdict"] == "bug" and 1 <= len(patches) <= 2)
            )
            and all(source(path, r"patches/\w+\.py") for path in patches.values())
        )
    if task.startswith("IM-") and task.endswith("-01"):
        selection = obj("selection.json")
        ids = selection["factor_ids"]
        return (
            set(selection) == {"factor_ids"}
            and isinstance(ids, list)
            and 1 <= len(ids) <= 10
            and all(isinstance(i, str) and i.strip() for i in ids)
            and len(set(ids)) == len(ids)
        )
    if task.startswith("IM-") and task.endswith("-08"):
        patches = obj("patches.json")
        return (
            isinstance(patches, dict)
            and set(patches) <= {"A", "B", "C"}
            and len(patches) <= 2
            and all(source(path, r"patches/\w+\.py") for path in patches.values())
        )
    main = read("src/main.py")
    symbols = symtable.symtable(main, "src/main.py", "exec")
    names = {
        s.get_name()
        for s in symbols.get_symbols()
        if s.is_assigned() or s.is_imported()
    }
    required = ("decide",) if task.startswith("AR-") else IM_FUNCTIONS[task[-2:]]
    return names.issuperset(required) or any(
        isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names)
        for node in ast.parse(main).body
    )


def grade(logs, task):
    try:
        valid = check(logs / "artifacts/submission", task)
    except (OSError, ValueError, SyntaxError, TypeError, KeyError, RecursionError):
        valid = False
    (logs / "verifier/reward.txt").write_text("1\n" if valid else "0\n")


if __name__ == "__main__":
    grade(Path("/logs"), sys.argv[1])
