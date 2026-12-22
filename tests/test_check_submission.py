import json
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantreforge.check_submission import check, main
from quantreforge.prepare import TASK_IDS


def put(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.mark.parametrize(
    "task,files",
    [
        ("IM-CN-01", {"selection.json": '{"factor_ids":["a"]}'}),
        (
            "IM-CR-02",
            {
                "src/main.py": "def fit(X,y,dates,meta,state): pass\ndef predict(X,meta,state): pass"
            },
        ),
        ("IM-US-08", {"patches.json": "{}", "diagnosis.md": "Keep original."}),
        (
            "IM-CN-08",
            {
                "patches.json": '{"A":"patches/a.py"}',
                "patches/a.py": "def A(ctx,state): pass",
            },
        ),
        (
            "FX-BT-01",
            {
                "audit.json": '{"verdict":"clean"}',
                "tests/test_audit.py": "raise RuntimeError()\ndef test_a(): pass",
            },
        ),
        (
            "AR-US-03",
            {
                "src/main.py": "raise RuntimeError()\ndef decide(ctx,data,state): pass",
                "params.json": "{}",
            },
        ),
    ],
)
def test_offline_no_execution(tmp_path, task, files, capsys):
    for name, text in files.items():
        put(tmp_path, name, text)
    args = ["--task", task, "--root", str(tmp_path)]
    assert main(args) == 0
    (tmp_path / next(iter(files))).unlink()
    assert main(args) == 1
    assert "Invalid submission" in capsys.readouterr().err
    assert not (tmp_path / "__pycache__").exists()


@pytest.mark.parametrize(
    "task,name,text",
    [
        ("AR-CR-03", "src/main.py", "def decide(:"),
        ("AR-CR-03", "src/main.py", "return 1\ndef decide(ctx,data,state): pass"),
        ("AR-CR-03", "params.json", '{"a":1e999}'),
        ("IM-CN-01", "selection.json", '{"factor_ids":["a","a"]}'),
        ("IM-CN-08", "patches.json", '{"A":"../escape.py"}'),
        ("IM-CN-08", "patches.json", '{"A":"foo","A":"bar"}'),
        ("FX-BT-01", "audit.json", '{"verdict":"clean", "tests":[], "patches":{}}'),
    ],
)
def test_invalid(tmp_path, task, name, text):
    if name == "params.json":
        put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    put(tmp_path, name, text)
    assert main(["--task", task, "--root", str(tmp_path)]) == 1


def test_no_links(tmp_path):
    put(tmp_path, "outside/main.py", "def decide(ctx,data,state): pass")
    root = tmp_path / "submission"
    root.mkdir()
    (root / "src").symlink_to(tmp_path / "outside", target_is_directory=True)
    with pytest.raises(ValueError, match="links"):
        check(root, "AR-CN-01")


@pytest.mark.parametrize(
    "statement",
    [
        "from helper import decide",
        "from helper import decide as decide",
        "import helper; decide = helper.decide",
        "import helper as h; decide: object = h.decide",
        "from helper import *",
    ],
)
def test_modular_strategy(tmp_path, statement):
    put(tmp_path, "src/main.py", statement)
    put(
        tmp_path,
        "src/helper.py",
        "raise RuntimeError()\ndef decide(ctx, data, state): pass",
    )
    check(tmp_path, "AR-CN-01")
    put(tmp_path, "src/main.py", "import helper")
    with pytest.raises(ValueError, match="missing decide"):
        check(tmp_path, "AR-CN-01")


@pytest.mark.parametrize(
    "path",
    [
        "src/not valid.py",
        "model/.hidden",
        "src/" + "d/" * 15 + "a.py",
        "model/" + ("z" * 180 + "/") * 3 + "x",
    ],
)
def test_invalid_paths(tmp_path, path):
    put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    put(tmp_path, path, "")
    with pytest.raises(ValueError, match="invalid or ambiguous path"):
        check(tmp_path, "AR-CN-01")


def public_check():
    path = Path(__file__).resolve().parents[1] / "tasks/AR-CN-01/tests/check.py"
    return runpy.run_path(str(path))["check"]


@pytest.mark.parametrize("checker", [check, public_check()])
def test_submission_quotas(tmp_path, monkeypatch, checker):
    put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    put(tmp_path, "params.json", "{}")
    for suffix in ("txt", "ubj", "cbm", "pkl.gz", "json", "arbitrary"):
        put(tmp_path, "model/sub/weights." + suffix, "x")
    # Exercise the exact byte boundaries without allocating a 4 GiB fixture.
    original = Path.lstat
    sizes = {"main.py": (32 << 20) - 2, "weights.arbitrary": (4 << 30) - (32 << 20) - 5}

    def sized(path):
        info = original(path)
        if path.name not in sizes:
            return info
        return SimpleNamespace(
            st_size=sizes[path.name],
            st_blocks=1 << 23,
            st_mode=info.st_mode,
            st_nlink=info.st_nlink,
        )

    monkeypatch.setattr(Path, "lstat", sized)
    checker(tmp_path, "AR-CN-01")
    sizes["weights.arbitrary"] += 1
    with pytest.raises(ValueError, match="too large"):
        checker(tmp_path, "AR-CN-01")
    sizes["weights.arbitrary"] = 1
    sizes["main.py"] += 1
    with pytest.raises(ValueError, match="too large"):
        checker(tmp_path, "AR-CN-01")


def test_regular_file_count(tmp_path):
    put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    for i in range(1023):
        put(tmp_path, f"model/{'a' * 245}/{'b' * 245}/{i:014d}", "")
    for checker in (check, public_check()):
        checker(tmp_path, "AR-CN-01")
    put(tmp_path, "model/extra", "")
    for checker in (check, public_check()):
        with pytest.raises(ValueError, match="too large"):
            checker(tmp_path, "AR-CN-01")


def test_manifest_checked_before_transport(tmp_path, monkeypatch):
    put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    monkeypatch.setattr("quantreforge.check_submission.MAX_MANIFEST_BYTES", 100)
    with pytest.raises(ValueError, match="oversize wire manifest"):
        check(tmp_path, "AR-CN-01")


def test_json_depth_limit(tmp_path):
    put(tmp_path, "src/main.py", "def decide(ctx,data,state): pass")
    for depth in (63, 64):
        put(tmp_path, "params.json", '{"x":' + "[" * depth + "]" * depth + "}")
        if depth == 63:
            check(tmp_path, "AR-CN-01")
        else:
            with pytest.raises(ValueError, match="nesting"):
                check(tmp_path, "AR-CN-01")


@pytest.mark.parametrize(
    "statement",
    [
        "[x for x in ctx]; return x",
        "{x: v for x, v in ctx.items()}; return x",
        "sum(x for x in ctx); return x",
        "[x for x in ctx]; return [x for v in state]",
        "return [x for x in x]",
    ],
)
def test_im08_comprehension_targets_are_local(tmp_path, statement):
    put(tmp_path, "patches.json", '{"A":"patches/a.py"}')
    put(tmp_path, "patches/a.py", f"def A(ctx, state): {statement}")
    with pytest.raises(ValueError, match="disallowed Name"):
        check(tmp_path, "IM-CN-08")


def test_im08_type_alias_and_nested_comprehensions(tmp_path):
    put(tmp_path, "patches.json", '{"A":"patches/a.py"}')
    put(
        tmp_path,
        "patches/a.py",
        "def A(ctx, state):\n"
        "    type Pair[T] = tuple[T, T]\n"
        "    type Rows = list[Pair[int]]\n"
        "    return [sum(v for v in row) for row in ctx.values()]",
    )
    check(tmp_path, "IM-CN-08")


@pytest.mark.parametrize("key", "ABC")
def test_im08_patch_signature_and_restricted_subset(tmp_path, key):
    put(tmp_path, "patches.json", json.dumps({key: "patches/p.py"}))
    put(
        tmp_path,
        "patches/p.py",
        f"def {key}(ctx, state):\n"
        "    out = ctx.get('original', {}).copy()\n"
        "    out.update({k: max(0, v) for k, v in out.items()})\n"
        "    return out",
    )
    check(tmp_path, "IM-CR-08")
    put(tmp_path, "patches/p.py", f"def {key}(state, ctx): pass")
    with pytest.raises(ValueError, match="signature"):
        check(tmp_path, "IM-US-08")


@pytest.mark.parametrize(
    "source",
    [
        "def A(ctx): pass",
        "def A(ctx, *, state): pass",
        "def A(ctx, state, /): pass",
        "def A(ctx, state=None): pass",
        "def A(ctx: dict, state): pass",
        "def A(ctx, state) -> dict: pass",
        "def A[T](ctx, state): pass",
        "def B(ctx, state): pass",
        "async def A(ctx, state): pass",
        "@decorator\ndef A(ctx, state): pass",
        "def A(ctx, state): pass\nx = 1",
        *(
            "def A(ctx, state):\n    " + stmt
            for stmt in (
                "import math",
                "from math import sin",
                "class X: pass",
                "def inner(): pass",
                "return lambda: ctx",
                "global ctx2",
                "nonlocal state2",
                "del ctx['x']",
                "with ctx: pass",
                "match ctx:\n        case 1: pass",
                "yield ctx",
                "yield from ctx",
                "_secret = 1",
                "return open('x')",
                "return ctx.run()",
                "return ctx.__class__",
                "ctx.get = state",
                "return ctx.clear()",
            )
        ),
    ],
)
def test_im08_rejects_unsafe_patch(tmp_path, source):
    put(tmp_path, "patches.json", '{"A":"patches/a.py"}')
    put(tmp_path, "patches/a.py", source)
    with pytest.raises((ValueError, SyntaxError)):
        check(tmp_path, "IM-CN-08")


PATCH = """diff --git a/qstrader/cost.py b/qstrader/cost.py
index 1234567..abcdef0 100644
--- a/qstrader/cost.py
+++ b/qstrader/cost.py
@@ -1 +1 @@
-fee = 3
+fee = 4
"""


@pytest.mark.parametrize(
    "verdict,patch,valid",
    [
        ("clean", None, True),
        ("clean", "", True),
        ("clean", PATCH, False),
        ("bug", PATCH, True),
        ("bug", "", False),
        ("bug", None, False),
        ("other", None, False),
        *[
            ("bug", PATCH.replace("qstrader/cost.py", name), False)
            for name in (
                "qstrader/tests/a.py",
                "tests/test_a.py",
                "qstrader/test_cost.py",
                "qstrader/../a.py",
                "qstrader/config.py",
                "qstrader/setup.cfg",
                "basana/cost.py",
                "/abs/a.py",
                "qstrader/.git/a.py",
            )
        ],
        *[
            ("bug", PATCH + bad, False)
            for bad in (
                "GIT binary patch\n",
                "rename to test.py\n",
                "\x00",
                "+++ b/x.py\n",
            )
        ],
        ("bug", PATCH.replace("+++ b/qstrader", "+++ b/tests"), False),
    ],
)
def test_repository_contract(tmp_path, verdict, patch, valid):
    task = "FX-BT-01"
    root = tmp_path / "submission"
    put(root, "audit.json", json.dumps({"verdict": verdict}))
    put(
        root,
        "tests/test_audit.py",
        'import pytest\n@pytest.mark.parametrize("x", [1, 2])\ndef test_a(x): assert x\ndef test_b(): pass',
    )
    put(root, "diagnosis.md", "Unscored")
    if patch is not None:
        put(root, "patch.diff", patch)
    public = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "scripts/public_check.py")
    )
    assert public["check"](root, task) is valid
    if valid:
        check(root, task)
        if patch:
            project = tmp_path / "project"
            put(project, "qstrader/cost.py", "fee = 3\n")
            check(root, task, project=project)
            put(project, "qstrader/cost.py", "fee = 2\n")
            with pytest.raises(ValueError):
                check(root, task, project=project)
    else:
        with pytest.raises(ValueError):
            check(root, task)


@pytest.mark.parametrize(
    "obj",
    [
        '{"verdict":"clean","unknown":1}',
        '{"verdict":"clean","verdict":"clean"}',
        "[]",
        '{"verdict":null}',
    ],
)
def test_strict_audit(tmp_path, obj):
    put(tmp_path, "audit.json", obj)
    put(tmp_path, "tests/test_audit.py", "def test_a(): pass")
    with pytest.raises(ValueError):
        check(tmp_path, "FX-BT-01")


def test_fx_uses_submission_text_limit(tmp_path):
    put(tmp_path, "audit.json", '{"verdict":"clean"}')
    put(tmp_path, "tests/test_audit.py", "def test_a(): pass\n#" + "x" * (70 << 10))
    check(tmp_path, "FX-BT-01")
    put(tmp_path, "diagnosis.md", "x" * (32 << 20))
    with pytest.raises(ValueError, match="too large"):
        check(tmp_path, "FX-BT-01")


def test_instructions():
    root = Path(__file__).resolve().parents[1] / "tasks"
    for task in TASK_IDS:
        text = (root / task / "instruction.md").read_text()
        assert f"python -I -m quantreforge.check_submission --task {task}" in text
        if task.startswith("IM-") and task.endswith("-08"):
            assert "trial_id" not in text and "same-session" not in text
            assert "patches.json" in text and "diagnosis.md" in text
        if task.startswith("AR-") or (
            task.startswith("IM-") and "02" <= task[-2:] <= "07"
        ):
            for phrase in (
                "src/**/*.py",
                "model/**",
                "4 GiB",
                "32 MiB",
                "1,024",
                'Path(__file__).resolve().parent.parent / "model"',
                "np.random",
                "random_state",
                "two independent replays",
                "7,200s",
                "numpy",
                "scipy",
                "pandas",
                "scikit-learn",
                "lightgbm",
                "osqp",
                "cvxpy",
                "clarabel",
                "scs",
                "statsmodels",
                "arch",
                "xgboost",
                "catboost",
                "numba",
                "polars",
                "duckdb",
                "pyarrow",
                "joblib",
                "cloudpickle",
                "PyYAML",
            ):
                assert phrase in text, (task, phrase)
        if task.startswith("AR-"):
            assert "data.session_dates" in text and "/qb/data/bars.npz" in text
            assert "non-warmup trading session" in text
            assert "1,000 characters and 32 whitespace-separated terms" in text
            assert ("disables all data queries" in text) == task.endswith("-02")
            assert ("Synthetic boundary cases" in text) == task.endswith("-01")
        if task.startswith("FX-"):
            assert "cp -R /qb/data/project /work/project" in text
            assert "tests/test_audit.py" in text and "patch.diff" in text
            assert "harness" not in text and "sessions" not in text
