"""Check local Harbor submission files without importing or running participant code."""

import argparse
import ast
import json
import re
import stat
import symtable
import sys
from pathlib import Path

from .prepare import TASK_IDS, canonical, unique

BINARY = {
    ".npy",
    ".npz",
    ".bin",
    ".safetensors",
    ".pt",
    ".onnx",
    ".pkl",
    ".joblib",
    ".parquet",
}
FX_BUILTINS = {
    "abs",
    "all",
    "any",
    "bool",
    "dict",
    "enumerate",
    "float",
    "int",
    "len",
    "list",
    "max",
    "min",
    "range",
    "reversed",
    "round",
    "sorted",
    "str",
    "sum",
    "tuple",
    "zip",
}
FX_METHODS = {
    "get",
    "items",
    "keys",
    "values",
    "copy",
    "append",
    "extend",
    "pop",
    "setdefault",
    "update",
}
FX_PROJECT = Path("/qb/data/project")
IM_FUNCTIONS = {
    "02": ("fit", "predict"),
    "03": ("update_schedule",),
    "04": ("estimate_cov",),
    "05": ("calibrate",),
    "06": ("adjust_variance",),
    "07": ("scale_exposure",),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inventory(root):
    require(
        root.is_dir() and root.resolve() == root.absolute(),
        "expected a submission directory without links",
    )
    files, seen = set(), set()
    total = text = 0

    def visit(folder):
        nonlocal total, text
        entries = list(folder.iterdir())
        require(entries or folder == root, f"{folder}: empty directory")
        for path in entries:
            name = path.relative_to(root).as_posix()
            info = path.lstat()
            require(
                re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", path.name)
                and len(name) <= 512
                and name.count("/") < 16
                and name.casefold() not in seen,
                f"{name}: invalid or ambiguous path",
            )
            seen.add(name.casefold())
            if stat.S_ISDIR(info.st_mode):
                visit(path)
                continue
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and info.st_blocks * 512 >= info.st_size,
                f"{name}: expected ordinary file without links or holes",
            )
            files.add(name)
            total += info.st_size
            if not name.startswith("model/") or path.suffix.lower() not in BINARY:
                text += info.st_size
            require(
                len(files) <= 256 and total <= 128 << 20 and text <= 4 << 20,
                "submission too large",
            )

    visit(root)
    return files


def check_depth(value, depth=0):
    if isinstance(value, (list, dict)):
        require(depth < 64, "JSON nesting exceeds 64")
        for item in value.values() if isinstance(value, dict) else value:
            check_depth(item, depth + 1)


def restricted(fn, path, *, test):
    require(
        not (
            fn.decorator_list
            or fn.args.defaults
            or any(fn.args.kw_defaults)
            or fn.returns
            or fn.type_params
            or fn.name.startswith("_")
        ),
        f"{path}: no decorators, defaults, annotations, type parameters or private names",
    )
    methods = FX_METHODS | {"case", "run", "close", "keyed"} if test else FX_METHODS
    forbidden = (
        ast.Global,
        ast.Nonlocal,
        ast.ClassDef,
        ast.AsyncFunctionDef,
        ast.Lambda,
        ast.Delete,
        ast.With,
        ast.Match,
        ast.Yield,
        ast.YieldFrom,
    )
    if test:
        forbidden += (ast.Try, ast.TryStar, ast.Raise)
    names = FX_BUILTINS | {fn.name}
    names.update(n.arg for n in ast.walk(fn) if isinstance(n, ast.arg))
    names.update(
        n.id
        for n in ast.walk(fn)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    )
    for node in ast.walk(fn):
        require(
            not (
                isinstance(node, forbidden)
                or (isinstance(node, ast.FunctionDef) and node is not fn)
                or (
                    isinstance(node, ast.arg)
                    and (node.annotation or node.arg.startswith("_"))
                )
                or (
                    isinstance(node, ast.Name)
                    and (node.id.startswith("_") or node.id not in names)
                )
                or (
                    isinstance(node, ast.Attribute)
                    and (not isinstance(node.ctx, ast.Load) or node.attr not in methods)
                )
            ),
            f"{path}: disallowed {type(node).__name__} at line {getattr(node, 'lineno', 1)}",
        )


def check_property(fn, path, verdict):
    # Ignore dead statements after an unconditional return. A conditional
    # assertion (including `if defect: assert False`) can expose a bug.
    nodes = []
    for statement in fn.body:
        if isinstance(statement, ast.Return):
            break
        nodes.extend(ast.walk(statement))
    require(
        any(isinstance(n, ast.Name) and n.id == "harness" for n in nodes)
        and any(isinstance(n, ast.Assert) for n in nodes),
        f"{path}: test must assert a property",
    )
    if verdict == "clean":

        def harness(node, attr):
            return (
                isinstance(node, ast.Attribute)
                and node.attr == attr
                and isinstance(node.value, ast.Name)
                and node.value.id == "harness"
            )

        require(
            any(harness(n, "case") for n in nodes)
            and any(isinstance(n, ast.Call) and harness(n.func, "run") for n in nodes),
            f"{path}: clean tests must use harness.case and harness.run(...)",
        )
        require(
            not any(
                isinstance(n, ast.Constant)
                and re.search(r"(?<!\d)(?:19|20)\d\d-?\d\d-?\d\d(?!\d)", str(n.value))
                for n in ast.walk(fn)
            ),
            f"{path}: properties cannot bind a particular date",
        )


def check_target(task, key, fn, project):
    module, name = key.split("::")
    if project is None and FX_PROJECT.exists():
        project = FX_PROJECT
    if project is not None:
        research = project / "research"
        # The published config.yaml is JSON. Parse signatures without imports.
        config = json.loads((research / "config.yaml").read_text(encoding="utf-8"))
        require(
            isinstance(config, dict)
            and config.get("project") == task
            and isinstance(config.get("editable"), list)
            and key in config["editable"],
            f"{key}: not editable for {task}",
        )
        original = ast.parse((research / module).read_text(encoding="utf-8"))
        require(
            any(
                isinstance(n, ast.FunctionDef)
                and n.name == name
                and ast.dump(n.args) == ast.dump(fn.args)
                for n in original.body
            ),
            f"{key}: preserve the original signature",
        )
    else:
        # A source checkout also has the task's public editable list, even
        # when no research snapshot is mounted.
        doc = Path(__file__).resolve().parents[2] / "tasks" / task / "instruction.md"
        if doc.is_file():
            editable = re.search(
                r"Editable: (.+)\.$", doc.read_text(encoding="utf-8"), re.MULTILINE
            )
            require(
                editable and key in editable[1].split(", "),
                f"{key}: not editable for {task}",
            )


def check(root: Path, task: str, *, project=None):
    require(task in TASK_IDS, "unknown task")
    files = inventory(root)

    def read(name):
        require(name in files, f"missing {name}")
        return (root / name).read_text(encoding="utf-8")

    def obj(name):
        value = json.loads(read(name), object_pairs_hook=unique)
        require(isinstance(value, dict), f"{name}: expected JSON object")
        check_depth(value)
        canonical(value)  # reject NaN and infinities, including overflowed exponents
        return value

    def python(name):
        source = read(name)
        tree = ast.parse(source, filename=name)
        compile(tree, name, "exec")  # catch e.g. return outside a function; never exec
        return tree.body

    def single(name):
        body = python(name)
        require(
            len(body) == 1 and isinstance(body[0], ast.FunctionDef),
            f"{name}: expected one def",
        )
        fn = body[0]
        require(
            not any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(fn)),
            f"{name}: no imports",
        )
        return fn

    family, _, number = task.split("-")
    if family == "IM" and number == "01":
        data = obj("selection.json")
        ids = data.get("factor_ids")
        require(
            files == {"selection.json"}
            and set(data) == {"factor_ids"}
            and isinstance(ids, list)
            and 1 <= len(ids) <= 10
            and all(isinstance(i, str) and i.strip() for i in ids)
            and len(set(ids)) == len(ids),
            "selection.json: expected only factor_ids (1–10 distinct nonempty strings)",
        )
        return

    if "params.json" in files:
        obj("params.json")
    if family == "FX":
        data = obj("audit.json")
        require(
            set(data) == {"tests", "patches", "verdict"},
            "audit.json: expected tests, patches, verdict",
        )
        tests, patches, verdict = data["tests"], data["patches"], data["verdict"]
        require(
            isinstance(tests, list)
            and 1 <= len(tests) <= 4
            and all(
                isinstance(t, str) and re.fullmatch(r"tests/test_[A-Za-z0-9_]+\.py", t)
                for t in tests
            )
            and len(set(tests)) == len(tests),
            "expected 1–4 distinct tests/test_*.py paths",
        )
        seen = set()
        signature = ast.parse("def test(harness): pass").body[0].args
        for path in tests:
            fn = single(path)
            require(
                fn.name.startswith("test_")
                and fn.name not in seen
                and ast.dump(fn.args) == ast.dump(signature),
                f"{path}: expected unique def test_name(harness)",
            )
            restricted(fn, path, test=True)
            check_property(fn, path, verdict)
            seen.add(fn.name)
        require(
            isinstance(patches, dict)
            and (
                (verdict == "clean" and not patches)
                or (verdict == "bug" and 1 <= len(patches) <= 2)
            )
            and all(
                re.fullmatch(r"modules/[a-z][a-z0-9_]*\.py::[a-z][a-z0-9_]*", k)
                for k in patches
            ),
            "expected clean with no patches or bug with 1–2 module.py::function patches",
        )
        allowed = {"audit.json", "diagnosis.md", *tests}
    elif family == "IM" and number == "08":
        patches = obj("patches.json")
        require(
            set(patches) <= set("ABC") and len(patches) <= 2,
            "patch zero to two of A, B, C",
        )
        allowed = {"patches.json", "params.json", "diagnosis.md"}
    else:
        body = python("src/main.py")
        symbols = symtable.symtable(read("src/main.py"), "src/main.py", "exec")
        names = {
            s.get_name()
            for s in symbols.get_symbols()
            if s.is_assigned() or s.is_imported()
        }
        wildcard = any(
            isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)
            for n in body
        )
        for fn in ("decide",) if family == "AR" else IM_FUNCTIONS[number]:
            require(fn in names or wildcard, f"src/main.py: missing {fn}")
        for path in files - {"src/main.py", "params.json"}:
            if not path.startswith("model/"):
                require(
                    path.startswith("src/") and path.endswith(".py"),
                    f"unexpected {path}",
                )
                python(path)
        return

    for key, path in patches.items():
        require(
            isinstance(path, str)
            and re.fullmatch(r"patches/[A-Za-z0-9_]+\.py", path)
            and path not in allowed,
            "expected distinct patches/*.py paths",
        )
        fn = single(path)
        require(fn.name == key.split("::")[-1], f"{path}: wrong function for {key}")
        if family == "FX":
            restricted(fn, path, test=False)
            check_target(task, key, fn, project)
        allowed.add(path)
    require(files <= allowed, f"unexpected files: {sorted(files - allowed)}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--root", type=Path, default=Path("/logs/artifacts/submission"))
    parser.add_argument(
        "--project",
        type=Path,
        help="FX project directory (default: mounted project if present)",
    )
    args = parser.parse_args(argv)
    try:
        check(args.root, args.task, project=args.project)
    except (ValueError, SyntaxError, OSError, OverflowError, RecursionError) as exc:
        print(f"Invalid submission: {exc}", file=sys.stderr)
        return 1
    print(
        "Basic format and syntax OK. No execution, API validation or scoring performed."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
