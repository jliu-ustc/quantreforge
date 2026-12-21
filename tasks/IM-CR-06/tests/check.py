"""Public shape checks only. Never import, run or evaluate submitted code."""

import ast
import json
import re
import sys
from pathlib import Path


def check(root, task):
    def read(path):
        file = root / path
        if (
            root.is_symlink()
            or file.is_symlink()
            or file.parent.is_symlink()
            or not file.is_file()
            or file.stat().st_size > 4 << 20
        ):
            raise ValueError("invalid file")
        return file.read_text(encoding="utf-8")

    def source(path, pattern):
        return re.fullmatch(pattern, path) and any(
            isinstance(node, ast.FunctionDef) for node in ast.parse(read(path)).body
        )

    if task.startswith("FX-"):
        obj = json.loads(read("audit.json"))
        tests, patches = obj["tests"], obj["patches"]
        return (
            set(obj) == {"verdict", "tests", "patches"}
            and isinstance(tests, list)
            and 1 <= len(tests) <= 4
            and len(set(tests)) == len(tests)
            and all(source(path, r"tests/test_\w+\.py") for path in tests)
            and isinstance(patches, dict)
            and (
                (obj["verdict"] == "clean" and not patches)
                or (obj["verdict"] == "bug" and 1 <= len(patches) <= 2)
            )
            and all(source(path, r"patches/\w+\.py") for path in patches.values())
        )
    if task.startswith("IM-") and task.endswith("-01"):
        obj = json.loads(read("selection.json"))
        ids = obj["factor_ids"]
        return (
            set(obj) == {"factor_ids"}
            and isinstance(ids, list)
            and 1 <= len(ids) <= 10
            and all(isinstance(i, str) and i.strip() for i in ids)
            and len(set(ids)) == len(ids)
        )
    if task.startswith("IM-") and task.endswith("-08"):
        patches = json.loads(read("patches.json"))
        return (
            isinstance(patches, dict)
            and set(patches) <= {"A", "B", "C"}
            and len(patches) <= 2
            and all(source(path, r"patches/\w+\.py") for path in patches.values())
        )
    return source("src/main.py", r"src/main\.py")


def grade(logs, task):
    try:
        valid = check(logs / "artifacts/submission", task)
    except (OSError, ValueError, SyntaxError, TypeError, KeyError, RecursionError):
        valid = False
    (logs / "verifier/reward.txt").write_text("1\n" if valid else "0\n")


if __name__ == "__main__":
    grade(Path("/logs"), sys.argv[1])
