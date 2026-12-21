"""Public Track steps 1–3: offline generation, provenance and v2 verification only."""

import json
import os
import shutil
import socket
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from quantreforge.data.__main__ import main
from quantreforge.data.build import build_synthetic
from quantreforge.data.cache import new_cache
from quantreforge.data.contracts import LAGS, load_contract
from quantreforge.data.manifests import semantic_sha256
from quantreforge.data.synthetic import generate_raw, normalize
from quantreforge.data.views.factor import audit_factor_view
from quantreforge.prepare import INDEX, MANIFEST, MARKER, prepare, sha_file

PROJECT = Path(__file__).resolve().parents[1]
WINDOWS = PROJECT / "tasks/research-windows.csv"


def read(path):
    return json.loads(path.read_bytes())


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    return build_synthetic(PROJECT, tmp_path_factory.mktemp("public") / "first")


def test_offline_cli(tmp_path, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("synthetic build attempted a network or credential operation")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(os, "environ", {})
    monkeypatch.setattr(os, "getenv", forbidden)
    dest = tmp_path / "offline"
    main(["synthetic", "--project-root", str(PROJECT), "--dest", str(dest)])
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["source"] == "synthetic" and receipt["track"] == "public"
    root = Path(receipt["QB_DATA_DIR"])
    assert root == dest / "snapshot"
    prepare(root, None, receipt["QB_MANIFEST_SHA256"])
    prepare(root, None, receipt["QB_MANIFEST_SHA256"], check=True)


def test_repeatable_lineage(example, tmp_path):
    root, pin = example
    other, second_pin = build_synthetic(PROJECT, tmp_path / "other")
    assert pin == second_pin == sha_file(root / INDEX)
    assert read(root / INDEX)["windows_version"] == sha_file(WINDOWS)
    assert set(read(root / INDEX)["tasks"]) == set(LAGS)
    provenance = root.parent / "provenance"
    output = read(provenance / "output.json")
    assert output["snapshot_sha256"] == pin
    assert output["tasks"] == read(root / INDEX)["tasks"]
    for task in LAGS:
        market = task[3:5]
        parent = sha_file(provenance / "recipe.json")
        assert parent == output["recipe_sha256"]
        for layer in ("raw", "canonical"):
            record = provenance / f"{market}-{layer}.json"
            obj = read(record)
            assert obj == read(other.parent / "provenance" / record.name)
            assert obj["parent_sha256"] == parent
            path = root.parent / obj["file"]
            assert obj["size"] == path.stat().st_size
            assert obj["sha256"] == sha_file(path)
            with np.load(path, allow_pickle=False) as arrays:
                assert obj["semantic_sha256"] == semantic_sha256(dict(arrays))
            parent = sha_file(record)
        view = root / task
        profile = read(view / "public-profile.json")
        assert profile["source"] == "synthetic"
        assert profile["public_task_id"] == f"public-v1/{task}"
        assert profile["source_task_id"] == task
        assert profile["canonical_manifest_sha256"] == parent
        assert sha_file(view / "bars.npz") == obj["sha256"]
        assert read(view / "info.json")["semantic_sha256"] == obj["semantic_sha256"]
        assert sha_file(view / MANIFEST) == output["tasks"][task]
        assert set(read(view / MANIFEST)["files"]) == {
            "bars.npz",
            "info.json",
            "public-profile.json",
        }


@pytest.mark.parametrize("task", LAGS)
def test_v2_mounted_healthcheck(example, task, tmp_path):
    root, pin = example
    prepare(root, None, pin)
    prepare(root, None, pin, check=True)
    assert (root / task / MARKER).is_file()
    mounted = tmp_path / "qb"
    shutil.copytree(root / task, mounted / "data")
    shutil.copyfile(root / INDEX, mounted / INDEX)
    prepare(
        mounted, task, pin, check=True, mounted=True, windows_version=sha_file(WINDOWS)
    )


@pytest.mark.parametrize("name", ["bars.npz", "public-profile.json", MANIFEST])
def test_tamper_rejected(example, tmp_path, name):
    root, pin = example
    clone = shutil.copytree(root, tmp_path / "clone")
    prepare(clone, None, pin)
    path = clone / "AR-CR-03" / name
    with path.open("r+b") as stream:
        byte = stream.read(1)[0]
        stream.seek(0)
        stream.write(bytes([byte ^ 1]))
    with pytest.raises(ValueError, match="SHA-256"):
        prepare(clone, None, pin, check=True)


def test_cache_refuses_replacement_and_in_tree(example):
    root, pin = example
    with pytest.raises(FileExistsError):
        build_synthetic(PROJECT, root.parent)
    with pytest.raises(ValueError, match="outside"):
        build_synthetic(PROJECT, PROJECT)
    assert sha_file(root / INDEX) == pin


def test_cache_rejects_case_alias_before_creating_parents(tmp_path, monkeypatch):
    project = tmp_path / "Project"
    project.mkdir()
    alias = tmp_path / "project"
    if not alias.exists():
        # Simulate a case-insensitive lookup on case-sensitive CI volumes only.
        stat = Path.stat

        def alias_stat(path, **kwargs):
            return stat(project if path == alias else path, **kwargs)

        monkeypatch.setattr(Path, "stat", alias_stat)
    assert alias.samefile(project)
    with pytest.raises(ValueError, match="outside"):
        new_cache(alias / "missing" / "build", project)
    assert not (project / "missing").exists()
    assert not (alias / "missing").exists()


def test_cache_does_not_follow_dangling_destination(tmp_path):
    project = tmp_path / "checkout"
    project.mkdir()
    dest = tmp_path / "cache"
    dest.symlink_to(tmp_path / "missing", target_is_directory=True)
    with pytest.raises(FileExistsError):
        new_cache(dest, project)
    assert not (tmp_path / "missing").exists()


def test_cache_rejects_symlinked_parent(tmp_path):
    project = tmp_path / "checkout"
    project.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(project, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        new_cache(alias / "missing" / "build", project)
    assert not (project / "missing").exists()


@pytest.fixture
def contract_copy(tmp_path):
    project = tmp_path / "fixture"
    (project / "tasks").mkdir(parents=True)
    shutil.copyfile(WINDOWS, project / "tasks" / WINDOWS.name)
    shutil.copytree(PROJECT / "public-track", project / "public-track")
    return project


@pytest.mark.parametrize("market", ["CN", "CR"])
@pytest.mark.parametrize(
    "field", ["timezone", "calendar", "currency", "universe", "adjustment"]
)
def test_unsupported_market_rule_fails_before_build(contract_copy, market, field):
    path = contract_copy / "public-track/dataset-v1.json"
    recipe = read(path)
    recipe["markets"][market][field] = "unsupported"
    path.write_text(json.dumps(recipe))
    dest = contract_copy.parent / "rejected"
    with pytest.raises(ValueError, match="unsupported synthetic recipe"):
        build_synthetic(contract_copy, dest)
    assert not dest.exists()


@pytest.mark.parametrize("change", ["subset", "duplicate", "unknown", "missing"])
def test_requires_full_window_catalog(contract_copy, change):
    path = contract_copy / "tasks" / WINDOWS.name
    header, *rows = path.read_text().splitlines()
    nonpublic = next(row for row in rows if row.startswith("FX-US-01,"))
    if change == "subset":
        rows = [row for row in rows if row.split(",")[0] in LAGS]
    elif change == "duplicate":
        rows.append(nonpublic)
    elif change == "unknown":
        rows[rows.index(nonpublic)] = nonpublic.replace("FX-US-01", "FX-US-99")
    else:
        rows.remove(nonpublic)
    path.write_text("\n".join([header, *rows]) + "\n")
    with pytest.raises(ValueError, match="invalid window catalog"):
        load_contract(contract_copy)


@pytest.mark.parametrize("task", LAGS)
def test_factor_history_and_no_labels(example, task):
    root, _ = example
    window = read(root / task / MANIFEST)["window"]
    with np.load(root / task / "bars.npz", allow_pickle=False) as archive:
        bars = dict(archive)
    dates = bars["dates"]
    first = len(dates) - window["sessions"]
    assert dates[first] == window["qualification"] and dates[-1] == window["end"]
    assert first >= 140 + 63
    lag = LAGS[task]
    opening = bars["open"]
    targets = opening[lag + 5 :] / opening[lag:-5] - 1
    valid = bars["eligible"][: len(targets)] & np.isfinite(targets)
    usable = (valid.sum(axis=1) >= 3) & (np.nanstd(targets, axis=1) > 0)
    assert usable[first - 140 : first - lag - 5].sum() >= 126
    assert usable[first:].sum() >= 100
    assert not {"y", "label", "target", "future_return"}.intersection(bars)
    if task == "AR-CN-03":
        month = dates.astype("datetime64[M]")
        changed = (bars["member"][1:] != bars["member"][:-1]).any(axis=1)
        assert changed.any() and not changed[month[1:] == month[:-1]].any()
    else:
        assert not bars["member"][:30].any()
        assert bars["member"][30].sum() == 10
    contract = load_contract(PROJECT)
    spec = next(t for t in contract.tasks if t["source_task_id"] == task)
    with pytest.raises(ValueError, match="fields"):
        audit_factor_view({**bars, "y": targets}, spec, window, contract.recipe)


def test_cn_roster_rotates_from_previous_calendar_month(example):
    root, _ = example
    with np.load(root / "AR-CN-03/bars.npz", allow_pickle=False) as archive:
        dates, symbols, member = archive["dates"], archive["symbols"], archive["member"]
    for day, row in zip(dates, member, strict=True):
        previous = date.fromisoformat(str(day)).replace(day=1) - timedelta(days=1)
        offset = (previous.year - 1970) * 12 + previous.month - 1
        expected = {(offset + i) % len(symbols) for i in range(10)}
        assert set(np.flatnonzero(row)) == expected, day


def test_crypto_members_independently_rank_prior_complete_turnover(example):
    root, _ = example
    with np.load(root.parent / "raw/CR.npz", allow_pickle=False) as archive:
        symbols = archive["symbols"].tolist()
        turnover = archive["quantity"] * archive["close_cents"]
        complete = archive["complete_bar"]
    with np.load(root / "AR-CR-03/bars.npz", allow_pickle=False) as archive:
        member = archive["member"]
    assert not member[:30].any()
    for day in range(30, len(member)):
        previous = slice(day - 30, day)
        ranked = sorted(
            (-int(turnover[previous, j].sum()), symbol)
            for j, symbol in enumerate(symbols)
            if complete[previous, j].all()
        )
        actual = {symbols[j] for j in np.flatnonzero(member[day])}
        assert actual == {symbol for _, symbol in ranked[:10]}, day


def test_crypto_tie_break_at_membership_boundary():
    contract = load_contract(PROJECT)
    raw = generate_raw("CR", contract.windows["AR-CR-03"], contract.recipe)
    raw["complete_bar"][:30] = True
    raw["close_cents"][:30] = 100
    raw["quantity"][:30] = 10
    raw["quantity"][:30, -1] = 11  # highest turnover, then 11 tied for 9 slots
    raw["complete_bar"][0, 0] = False  # oldest day in the 30-session lookback
    member = normalize(raw, "CR", contract.recipe)["member"]
    assert raw["symbols"][member[30]].tolist() == [
        f"SIMCR{j:03}" for j in (*range(1, 10), 11)
    ]


def test_crypto_current_bar_does_not_change_todays_membership():
    contract = load_contract(PROJECT)
    raw = generate_raw("CR", contract.windows["AR-CR-03"], contract.recipe)
    before = normalize(raw, "CR", contract.recipe)["member"]
    raw["quantity"][100:] *= 100
    raw["complete_bar"][100:] = False
    after = normalize(raw, "CR", contract.recipe)["member"]
    assert np.array_equal(before[:101], after[:101])
    assert not after[101:].any()


def test_semantic_digest_is_independent_of_container_layout():
    a = np.arange(12, dtype="<f8").reshape(4, 3)
    b = np.asfortranarray(a, dtype=">f8")
    b[0, 0] = -0.0
    assert semantic_sha256({"x": a, "z": b}) == semantic_sha256({"z": a, "x": b})
    assert semantic_sha256({"x": a}) != semantic_sha256({"x": a.reshape(3, 4)})
    b[1, 1] += 1
    assert semantic_sha256({"x": a}) != semantic_sha256({"x": b})
