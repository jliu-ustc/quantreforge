"""Offline repository-audit contract. No imports from participant repositories."""

import io
import json
import re
from pathlib import PurePosixPath

# Only public identities and source roots belong here. No route, issue or truth.
REPOSITORIES = {
    "QS": ("QSTrader", "qstrader"),
    "BA": ("Basana", "basana"),
    "AL": ("Alphalens", "alphalens"),
    "PFN": ("pyfinance", "pyfinance"),
    "PR": ("precise", "precise"),
    "FQ": ("FinQuant", "finquant"),
    "PY": ("pyfolio", "pyfolio"),
    "OI": ("OIPD", "oipd"),
}
DOMAINS = {
    "BT": "QS BA QS BA QS BA",
    "FM": "AL PFN AL AL AL PFN AL AL",
    "PO": "PR FQ PR PFN FQ PR FQ PR",
    "PA": "PY OI PY PY OI PY OI PY",
}
PROJECTS = {
    f"FX-{domain}-{i:02d}": code
    for domain, codes in DOMAINS.items()
    for i, code in enumerate(codes.split(), 1)
}


def metadata(task):
    code = PROJECTS[task]
    name, package = REPOSITORIES[code]
    return {
        "domain": task[3:5],
        "repository": name,
        "source_roots": [package, "src/" + package],
        "profile": "fx-charts" if code in ("BA", "FQ") else "fx",
    }


def source_path(name, roots):
    path = PurePosixPath(name)
    parts = [part.lower() for part in path.parts]
    if (
        not re.fullmatch(
            r"(?:[A-Za-z0-9_][A-Za-z0-9_-]*/)+[A-Za-z0-9_][A-Za-z0-9_-]*\.py", name
        )
        or not any(path.is_relative_to(root) for root in roots)
        or any(p in {"test", "tests", "testing", "config", "configs"} for p in parts)
        or parts[-1].startswith(("test_", "config_"))
        or parts[-1].endswith(("_test.py", "_config.py"))
        or parts[-1]
        in {
            "tests.py",
            "test.py",
            "config.py",
            "settings.py",
            "setup.py",
            "conftest.py",
        }
    ):
        raise ValueError(f"not an approved production path: {name}")


HEADER = re.compile(r"diff --git a/(\S+) b/\1")
INDEX = re.compile(r"index [0-9a-f]+\.\.[0-9a-f]+(?: 100(?:644|755))?")
HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?")


def parse_patch(text, roots):
    """Parse the same conservative Git subset for checking and application.

    Only edits of existing text files; no modes, links, renames, copies or binary
    sections. Hunk counts delimit content, including header-like source lines.
    """
    if not text or "\x00" in text or "\r" in text:
        raise ValueError("expected non-empty UTF-8 Git diff with LF endings")
    lines = text.removesuffix("\n").split("\n")
    i = 0
    edits = {}
    while i < len(lines):
        header = HEADER.fullmatch(lines[i])
        if not header or header[1] in edits:
            raise ValueError("expected distinct diff --git headers")
        name = header[1]
        source_path(name, roots)
        i += 1
        if i < len(lines) and INDEX.fullmatch(lines[i]):
            i += 1
        if lines[i : i + 2] != ["--- a/" + name, "+++ b/" + name]:
            raise ValueError("missing or inconsistent diff paths")
        i += 2
        hunks = []
        while i < len(lines) and (h := HUNK.fullmatch(lines[i])):
            i += 1
            removed, added = int(h[2] or 1), int(h[4] or 1)
            start = int(h[1]) - int(removed > 0)
            dest = int(h[3]) - int(added > 0)
            old, new = [], []
            while i < len(lines) and lines[i].startswith((" ", "+", "-")):
                tag, line = lines[i][0], lines[i][1:] + "\n"
                i += 1
                if i < len(lines) and lines[i] == r"\ No newline at end of file":
                    line = line[:-1]
                    i += 1
                if tag != "+":
                    old.append(line)
                if tag != "-":
                    new.append(line)
            if (
                min(start, dest) < 0
                or (removed, added) != (len(old), len(new))
                or old == new
            ):
                raise ValueError("invalid or unchanged diff hunk")
            hunks.append((start, dest, old, new))
        if not hunks:
            raise ValueError("missing text hunks")
        edits[name] = hunks
    return edits


def apply_patch(files, text, roots):
    """Apply without filesystem or Git config access, fuzzy matching or offsets."""
    result = dict(files)
    for name, hunks in parse_patch(text, roots).items():
        if name not in files or b"\0" in files[name]:
            raise ValueError("missing or binary source")
        # Git counts only LF, not form feeds or Unicode separators inside strings.
        source = io.StringIO(files[name].decode(), newline="\n").readlines()
        output = []
        cursor = 0
        for start, dest, old, new in hunks:
            if (
                not cursor <= start <= len(source)
                or source[start : start + len(old)] != old
            ):
                raise ValueError("patch does not apply")
            output.extend(source[cursor:start])
            if len(output) != dest:
                raise ValueError("inconsistent patch offset")
            output.extend(new)
            cursor = start + len(old)
        result[name] = "".join(output + source[cursor:]).encode()
        if result[name] == files[name]:
            raise ValueError("unchanged source")
    return result


def submission(root, task, names):
    if task not in PROJECTS or not {"audit.json", "tests/test_audit.py"} <= names <= {
        "audit.json",
        "tests/test_audit.py",
        "diagnosis.md",
        "patch.diff",
    }:
        raise ValueError(
            "expected audit.json and tests/test_audit.py, optional patch.diff and diagnosis.md"
        )

    def verdict_only(pairs):
        if pairs not in ([("verdict", "bug")], [("verdict", "clean")]):
            raise ValueError("audit.json: expected only verdict clean or bug")
        return dict(pairs)

    audit = json.loads(
        (root / "audit.json").read_bytes().decode(), object_pairs_hook=verdict_only
    )
    if type(audit) is not dict:
        raise ValueError("audit.json: expected an object")
    patch = (root / "patch.diff").read_bytes().decode() if "patch.diff" in names else ""
    if audit["verdict"] == "bug":
        parse_patch(patch, metadata(task)["source_roots"])
    elif patch:
        raise ValueError("clean verdict forbids a nonempty patch")
    tests = (root / "tests/test_audit.py").read_bytes().decode()
    if not tests.strip():
        raise ValueError("empty pytest file")
    compile(tests, "tests/test_audit.py", "exec", dont_inherit=True)
    return {**audit, "patch": patch, "tests": tests}
