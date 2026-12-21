"""Small deterministic Python subset for reviewed local examples, not a sandbox."""

import ast
import hashlib
import json
import math
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from types import CodeType, FunctionType

from quantreforge.prepare import canonical, unique

BUILTINS = {f.__name__: f for f in (abs, float, len, max, min, round, sum)}
# No imports, reflection, arbitrary calls, module side effects or ambient data APIs.
ALLOWED = (
    ast.Return,
    ast.Assign,
    ast.For,
    ast.If,
    ast.IfExp,
    ast.Compare,
    ast.BoolOp,
    ast.BinOp,
    ast.UnaryOp,
    ast.Subscript,
    ast.Name,
    ast.Load,
    ast.Store,
    ast.Constant,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.ListComp,
    ast.DictComp,
    ast.comprehension,
    ast.Call,
    ast.Attribute,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.USub,
    ast.UAdd,
    ast.And,
    ast.Or,
    ast.Not,
    ast.In,
    ast.NotIn,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.Eq,
    ast.NotEq,
)


class SubmissionError(ValueError):
    """Invalid submission, distinct from a broken snapshot or evaluator."""


def _compile(source):
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise SubmissionError("expected one function")
    fn = tree.body[0]
    if (
        fn.name != "decide"
        or fn.decorator_list
        or fn.returns
        or fn.type_params
        or fn.args.vararg
        or fn.args.kwarg
        or fn.args.kwonlyargs
        or fn.args.posonlyargs
        or fn.args.defaults
        or [a.arg for a in fn.args.args] != ["ctx", "data", "state"]
        or any(a.annotation for a in fn.args.args)
    ):
        raise SubmissionError("expected decide(ctx, data, state)")
    for statement in fn.body:
        for node in ast.walk(statement):
            if (
                not isinstance(node, ALLOWED)
                or (isinstance(node, ast.Name) and node.id.startswith("_"))
                or (isinstance(node, ast.Attribute) and node.attr != "get")
                or (
                    isinstance(node, ast.Call)
                    and not (
                        isinstance(node.func, ast.Attribute)
                        or isinstance(node.func, ast.Name)
                        and node.func.id in BUILTINS
                    )
                )
            ):
                raise SubmissionError("unsupported Python operation")
    # Extract the validated function without executing a submission module.
    module = compile(tree, "src/main.py", "exec")
    (code,) = (obj for obj in module.co_consts if isinstance(obj, CodeType))
    return FunctionType(code, {"__builtins__": BUILTINS})


@dataclass
class Submission:
    decide: Callable
    state: dict
    sha256: str

    def fresh(self):
        """Give one replay its own mutable copy of the initial parameters."""
        return Submission(self.decide, deepcopy(self.state), self.sha256)

    def factors(self, ctx):
        universe = tuple(ctx["universe"])
        try:
            values = self.decide(ctx, {}, self.state)
            if type(values) is not dict or values.keys() != set(universe):
                raise SubmissionError("wrong factor universe")
            if any(
                type(v) not in (int, float) or not math.isfinite(v)
                for v in values.values()
            ):
                raise SubmissionError("expected finite numeric factors")
            return {symbol: values[symbol] for symbol in universe}
        except SubmissionError:
            raise
        except Exception as exc:
            raise SubmissionError("decision failed") from exc


def load_submission(root: Path) -> Submission:
    try:
        src = root / "src"
        if (
            root.is_symlink()
            or src.is_symlink()
            or not {p.name for p in root.iterdir()} <= {"src", "params.json"}
            or {p.name for p in src.iterdir()} != {"main.py"}
        ):
            raise SubmissionError("unexpected submission layout")
        files = {}
        for name in ("src/main.py", "params.json"):
            path = root / name
            if name == "params.json" and not path.exists() and not path.is_symlink():
                continue
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
                raise SubmissionError("invalid submission file")
            files[name] = path.read_bytes()
        state = json.loads(
            files.get("params.json", b"{}").decode("utf-8"), object_pairs_hook=unique
        )
        if type(state) is not dict:
            raise SubmissionError("expected params object")
        canonical(state)  # Reject NaN and infinities, including exponent overflow.
        hashes = {key: hashlib.sha256(raw).hexdigest() for key, raw in files.items()}
        digest = hashlib.sha256(canonical(hashes)).hexdigest()
        return Submission(_compile(files["src/main.py"].decode("utf-8")), state, digest)
    except SubmissionError:
        raise
    except (OSError, ValueError, TypeError, SyntaxError, RecursionError) as exc:
        raise SubmissionError("invalid submission") from exc
