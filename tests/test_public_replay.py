"""Public Track steps 4–5: offline CLI, point-in-time replay and qualification."""

import json
import os
import shutil
import socket
from pathlib import Path

import numpy as np
import pytest

from quantreforge.data.build import build_synthetic
from quantreforge.data.contracts import LAGS, load_contract
from quantreforge.prepare import canonical, prepare, sha_file
from quantreforge.public.__main__ import evaluate, main
from quantreforge.public.replay import rank_ic, ranks, replay
from quantreforge.public.submission import SubmissionError, load_submission

PROJECT = Path(__file__).resolve().parents[1]
BASELINE = PROJECT / "public-track/baseline"


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    root, pin = build_synthetic(PROJECT, tmp_path_factory.mktemp("replay") / "build")
    prepare(root, None, pin)
    return root, pin


def test_one_click_offline_determinism(tmp_path, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected network or credentials access")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(os, "environ", {})
    monkeypatch.setattr(os, "getenv", forbidden)
    a, b = tmp_path / "first", tmp_path / "second"
    outputs = []
    for dest in (a, b):
        main(["demo", "--project-root", str(PROJECT), "--dest", str(dest)])
        outputs.append(capsys.readouterr().out)
    assert outputs[0] == outputs[1]
    results = json.loads(outputs[0])
    assert results.keys() == LAGS.keys()
    for name, lag in LAGS.items():
        result = results[name]
        path = a / "results" / name
        for filename in ("result.json", "ledger.jsonl", "reward.txt"):
            assert (path / filename).read_bytes() == (
                b / "results" / name / filename
            ).read_bytes()
        assert (path / "result.json").read_bytes() == canonical(result)
        assert (path / "reward.txt").read_bytes() == b"1\n"
        assert result["ledger_sha256"] == sha_file(path / "ledger.jsonl")
        assert result["snapshot_sha256"] == sha_file(a / "snapshot/qb-snapshot.json")
        assert result["qualification"]["passed"] and result["reward"] == 1
        metrics = result["metrics"]
        assert metrics["qualification_sessions"] == 126
        assert metrics["pending_days"] == lag + 5
        assert metrics["usable_days"] == metrics["matured_days"] == 126 - lag - 5
        assert metrics["delta_rank_ic"] == pytest.approx(
            metrics["augmented_rank_ic"] - metrics["baseline_rank_ic"], abs=2e-12
        )
        ledger = [
            json.loads(line)
            for line in (path / "ledger.jsonl").read_bytes().splitlines()
        ]
        assert len(ledger) == 140 + 126
        assert ledger[140]["date"] == result["window"]["qualification"]
        assert ledger[-1]["date"] == result["window"]["end"]
        for t, row in enumerate(ledger):
            assert row["warmup"] == (t < 140)
            if t >= 140:
                assert row["training_sessions"] == 126
                assert (
                    row["baseline"].keys()
                    == row["augmented"].keys()
                    == row["factors"].keys()
                )
            if t < lag + 5:
                assert (
                    row["settlement"] is None and row["latest_training_signal"] is None
                )
                continue
            event = row["settlement"]
            assert (
                event["signal_date"]
                == ledger[t - lag - 5]["date"]
                == row["latest_training_signal"]
            )
            assert event["entry_date"] == ledger[t - 5]["date"]
            assert ("standalone_rank_ic" in event) == (t >= 140 + lag + 5)


def replay_inputs(snapshot, task):
    root, _ = snapshot
    contract = load_contract(PROJECT)
    spec = next(s for s in contract.tasks if s["source_task_id"] == task)
    window = contract.windows[task]
    with np.load(root / task / "bars.npz", allow_pickle=False) as archive:
        bars = dict(archive)

    return bars, spec, window, contract.recipe


@pytest.mark.parametrize("task", LAGS)
def test_first_affected_row_is_the_maturity_row(snapshot, task):
    bars, spec, window, recipe = replay_inputs(snapshot, task)

    def run():
        return replay(bars, spec, window, recipe, load_submission(BASELINE))[1]

    before = run()
    delay = LAGS[task] + 5
    signal = 140 + 20
    maturity = signal + delay
    t = len(bars["dates"]) - len(before) + maturity
    # Replace just the exit opens. The new target order is exactly the factor order.
    factors = before[signal]["factors"]
    for i, symbol in enumerate(bars["symbols"]):
        if symbol in factors and bars["quoted"][t, i] and bars["quoted"][t - 5, i]:
            bars["open"][t, i] = bars["open"][t - 5, i] * (2 + factors[symbol])
    after = run()
    assert canonical(before[:maturity]) == canonical(after[:maturity])
    assert before[maturity]["settlement"]["standalone_rank_ic"] != 1
    assert after[maturity]["settlement"]["standalone_rank_ic"] == 1
    assert before[maturity]["baseline"] != after[maturity]["baseline"]
    assert [r["factors"] for r in before] == [r["factors"] for r in after]
    # Today's close and availability can change today's inputs, never yesterday's.
    bars["close"][t:] *= 1.15
    bars["amount"][t:] *= 3
    bars["eligible"][t:, 0] = False
    changed = run()
    assert canonical(before[:maturity]) == canonical(changed[:maturity])
    assert changed[maturity]["baseline"] != after[maturity]["baseline"]


def test_ties_and_constant_ranks():
    x = np.array([3, 1, 3, 5, np.nan])
    assert ranks(x).tolist() == [0, -1, 0, 1, 0]
    assert rank_ic(x[:4], -x[:4]) == -1
    assert rank_ic(x[:4], np.ones(4)) is None


def submission(tmp_path, source):
    root = tmp_path / "submission"
    (root / "src").mkdir(parents=True)
    (root / "src/main.py").write_text(source, encoding="utf-8")
    return root


def test_replay_restarts_nested_state(snapshot, tmp_path):
    path = submission(
        tmp_path,
        """
def decide(ctx, data, state):
    state['counter'][0] = state['counter'][0] + 1
    return {s: state['counter'][0] for s in ctx['universe']}
""",
    )
    (path / "params.json").write_text('{"counter": [7]}', encoding="utf-8")
    strategy = load_submission(path)
    inputs = replay_inputs(snapshot, "AR-CN-03")
    first = replay(*inputs, strategy)
    second = replay(*inputs, strategy)
    assert first == second
    assert strategy.state == {"counter": [7]}
    assert set(first[1][0]["factors"].values()) == {8}
    assert set(first[1][-1]["factors"].values()) == {7 + len(first[1])}


@pytest.mark.parametrize(
    "entry, exit_price",
    [(0, 2), (-1, 2), (np.inf, 2), (1, 0), (1, np.nan), (1e-300, 1e300)],
)
def test_invalid_forward_pair_is_not_trainable(snapshot, entry, exit_price):
    bars, spec, window, recipe = replay_inputs(snapshot, "AR-CN-03")
    # The last settlement has three quoted names but only two valid returns.
    start = -1 - recipe["horizon"]
    signal = start - spec["lag"]
    names = np.flatnonzero(bars["eligible"][signal])[:3]
    bars["eligible"][signal] = False
    bars["eligible"][signal, names] = True
    bars["quoted"][start, names] = bars["quoted"][-1, names] = True
    bars["open"][start, names] = [1, 1, entry]
    bars["open"][-1, names] = [1, 2, exit_price]
    with np.errstate(divide="raise", invalid="raise", over="raise"):
        metrics, ledger = replay(bars, spec, window, recipe, load_submission(BASELINE))
    event = ledger[-1]["settlement"]
    assert event["pairs"] == 2 and not event["trainable"]
    assert "standalone_rank_ic" not in event
    assert ledger[-1]["latest_training_signal"] == ledger[-2]["latest_training_signal"]
    assert metrics["usable_days"] == metrics["matured_days"] - 1


def test_large_integer_factors_keep_distinct_ranks(snapshot, tmp_path):
    path = submission(
        tmp_path,
        """
def decide(ctx, data, state):
    first = ctx['universe'][0]
    return {s: 9007199254740993 if s == first else 9007199254740992 for s in ctx['universe']}
""",
    )
    inputs = replay_inputs(snapshot, "AR-CN-03")
    metrics, ledger = replay(*inputs, load_submission(path))
    assert set(ledger[0]["factors"].values()) == {2**53, 2**53 + 1}
    assert metrics["usable_days"] > 0


@pytest.mark.parametrize(
    "body",
    [
        "return {}",
        "return [1]",
        "return {'EXTRA': 1, **ctx['close']}",
        "return {s: True for s in ctx['universe']}",
        "return {s: float('nan') for s in ctx['universe']}",
        "return {s: 1e999 for s in ctx['universe']}",
        "return {s: '1' for s in ctx['universe']}",
        "return data['future']",
        "return ctx['open']",
        "return ctx['label']",
        "ctx['universe'][0] = 'other'\n    return {s: 0 for s in ctx['universe']}",
        "return ctx['close'] if ctx['warmup'] else {}",
    ],
)
def test_bad_decision_disqualified(snapshot, tmp_path, body):
    root, pin = snapshot
    path = submission(tmp_path, f"def decide(ctx, data, state):\n    {body}")
    result = evaluate(PROJECT, root, pin, "AR-CN-03", path, tmp_path / "out")
    assert result["reward"] == 0 and not result["qualification"]["passed"]
    assert result["metrics"] is None
    assert (tmp_path / "out/ledger.jsonl").read_bytes() == b""


@pytest.mark.parametrize(
    "source",
    [
        "def helper(): pass",
        "def decide(ctx, data): return {}",
        "not python!",
        "import os\ndef decide(ctx, data, state): return {}",
        "def decide(ctx, data, state): return open('bars.npz')",
        "def decide(ctx, data, state): return ctx.__class__",
        "def decide(ctx, data, state): return __import__('random')",
        "@print\ndef decide(ctx, data, state): return {}",
    ],
)
def test_rejects_out_of_subset_before_execution(tmp_path, source):
    with pytest.raises(SubmissionError):
        load_submission(submission(tmp_path, source))


@pytest.mark.parametrize("bad", ["[]", '{"a":1,"a":1}', '{"a":NaN}', '{"a":1e999}'])
def test_invalid_params(tmp_path, bad):
    path = shutil.copytree(BASELINE, tmp_path / "sub")
    (path / "params.json").write_text(bad, encoding="utf-8")
    with pytest.raises(SubmissionError):
        load_submission(path)


def test_links_and_extra_files(tmp_path):
    path = submission(tmp_path, "def decide(ctx, data, state): return {}")
    extra = path / "src/extra.py"
    extra.touch()
    with pytest.raises(SubmissionError):
        load_submission(path)
    extra.unlink()
    main_file = path / "src/main.py"
    main_file.unlink()
    main_file.symlink_to(BASELINE / "src/main.py")
    with pytest.raises(SubmissionError):
        load_submission(path)


def test_shape_only_is_not_a_pass(snapshot, tmp_path, capsys):
    root, pin = snapshot
    path = submission(
        tmp_path,
        "def decide(ctx, data, state):\n    return {s: state['k'] for s in ctx['universe']}",
    )
    (path / "params.json").write_text('{"k": 42}', encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "replay",
                "--project-root",
                str(PROJECT),
                "--task",
                "AR-CR-03",
                "--data-dir",
                str(root),
                "--sha256",
                pin,
                "--submission",
                str(path),
                "--dest",
                str(out),
            ]
        )
    assert exc.value.code == 1
    result = json.loads(capsys.readouterr().out)["AR-CR-03"]
    assert result["metrics"]["usable_days"] == 0
    assert result["metrics"]["standalone_rank_ic"] is None
    assert (out / "reward.txt").read_bytes() == b"0\n"
    assert len((out / "ledger.jsonl").read_bytes().splitlines()) == 266


@pytest.mark.parametrize("count", [59, 60])
def test_qualification_boundary(snapshot, tmp_path, count):
    root, pin = snapshot
    path = submission(
        tmp_path,
        f"""
def decide(ctx, data, state):
    if not ctx['warmup']:
        state['count'] = state.get('count', 0) + 1
    if state.get('count', 0) <= {count}:
        return ctx['close']
    return {{s: 0 for s in ctx['universe']}}
""",
    )
    result = evaluate(PROJECT, root, pin, "AR-CN-03", path, tmp_path / "out")
    assert result["metrics"]["usable_days"] == count
    assert result["qualification"]["passed"] == (count == 60)


def test_no_outputs_inside_verified_inputs(snapshot, tmp_path):
    root, pin = snapshot
    path = shutil.copytree(BASELINE, tmp_path / "sub")
    for dest in (root / "AR-CN-03/results", path / "results"):
        with pytest.raises(ValueError, match="outside"):
            evaluate(PROJECT, root, pin, "AR-CN-03", path, dest)
        assert not dest.exists()


def test_wrong_task_or_pin_stops_before_reward(snapshot, tmp_path):
    root, pin = snapshot
    dest = tmp_path / "result"
    with pytest.raises(ValueError, match="unsupported public task"):
        evaluate(PROJECT, root, pin, "AR-US-03", BASELINE, dest)
    with pytest.raises(ValueError, match="SHA-256"):
        evaluate(PROJECT, root, "0" * 64, "AR-CN-03", BASELINE, dest)
    assert not dest.exists()
