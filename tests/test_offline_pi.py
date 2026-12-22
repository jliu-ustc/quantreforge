"""Exercise the installed Harbor 0.28 adapter, not a substitute run() implementation."""

import asyncio
import inspect
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import yaml
from harbor.agents.factory import AgentFactory
from harbor.agents.installed.pi import Pi
from harbor.models.job.config import JobConfig

from quantreforge.offline_pi import NODE_VERSION, PI_VERSION, OfflinePi

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def agent(tmp_path, monkeypatch):
    monkeypatch.setenv("QB_PROXY_TOKEN", "local-only")
    job = JobConfig.model_validate(
        yaml.safe_load((ROOT / "quantreforge.yaml").read_bytes())
    )
    (config,) = job.agents
    assert AgentFactory.get_agent_class_from_config(config) is OfflinePi
    assert config.name is None and config.kwargs["version"] == PI_VERSION
    config.kwargs["max_turns"] = 12
    return AgentFactory.create_agent_from_config(config, tmp_path / "agent")


def test_only_install_changed(agent):
    assert inspect.signature(OfflinePi.install) == inspect.signature(Pi.install)
    assert [
        name for name, attr in vars(OfflinePi).items() if inspect.isfunction(attr)
    ] == ["install"]
    for method in (
        "setup",
        "configure",
        "run",
        "name",
        "populate_context_post_run",
        "_build_custom_models_json",
        "get_version_command",
    ):
        assert getattr(OfflinePi, method) is getattr(Pi, method)
    assert (
        agent.name() == "pi"
        and agent.version() == PI_VERSION
        and agent._skip_install is False
    )
    assert agent.model_connection.execution_base_url == "http://127.0.0.1:8080/v1"
    assert agent.model_connection.api_key == "local-only"
    assert agent.options.max_turns == 12 and not agent.mcp_servers


@pytest.mark.parametrize(
    "fault,profile",
    [
        (None, ""),
        (None, "fx"),
        (None, "fx-charts"),
        ("node", ""),
        ("pi", ""),
        ("missing", ""),
    ],
)
def test_native_setup_installs_offline(agent, tmp_path, monkeypatch, fault, profile):
    # Execute the actual shell fragment against an isolated fake image root.
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "usr/local/bin"
    bin_dir.mkdir(parents=True)
    cli = tmp_path / "opt/qb-cli/pi/node_modules/.bin/pi"
    cli.parent.mkdir(parents=True)
    for path, version in ((bin_dir / "node", NODE_VERSION), (cli, PI_VERSION)):
        if fault == "missing" and path == cli:
            continue
        path.write_text(
            '#!/bin/sh\n[ "$1" = --version ] || exit 1\necho '
            + ("wrong" if path.name == fault else version)
            + "\n"
        )
        path.chmod(0o755)
    commands = []

    async def run(command, user=None, **kwargs):
        commands.append((user, command))
        if user == "root":
            assert "/installed-agent" in command
            return SimpleNamespace(return_code=0, stdout="", stderr="")
        assert not any(
            word in command
            for word in (
                "curl ",
                "wget ",
                "npm ",
                "http:",
                "https:",
                "nvm install",
                "pip ",
            )
        )
        # Fake image paths can contain spaces (including in a checkout-local TMPDIR).
        local = command.replace("/opt/qb-cli", '"$HOME/../opt/qb-cli"').replace(
            "/usr/local/bin", '"$HOME/../usr/local/bin"'
        )
        result = await asyncio.to_thread(
            subprocess.run,
            ["bash", "-c", local],
            env={"HOME": str(home), "PATH": "/bin:/usr/bin"},
            capture_output=True,
            text=True,
            check=False,
        )
        return SimpleNamespace(
            return_code=result.returncode, stdout=result.stdout, stderr=result.stderr
        )

    environment = SimpleNamespace(exec=run)
    original = AsyncMock(side_effect=AssertionError("unexpected online npm install"))
    monkeypatch.setattr(Pi, "install", original)
    configured = AsyncMock()
    monkeypatch.setattr(agent, "configure", configured)
    if fault:
        with pytest.raises(RuntimeError):
            asyncio.run(agent.setup(environment))
        configured.assert_not_awaited()
    else:
        asyncio.run(agent.setup(environment))
        configured.assert_awaited_once_with(environment)
        assert (home / ".nvm/bin/pi").resolve() == cli
        result = subprocess.run(
            ["bash", "-c", agent.get_version_command()],
            env={"HOME": str(home), "PATH": "/bin:/usr/bin"},
            capture_output=True,
            text=True,
            check=True,
        )
        assert agent.parse_version(result.stdout) == PI_VERSION
        # Harbor starts Pi in a fresh shell with the task's Compose PATH.
        path = "/opt/qr-agents/node_modules/.bin:/opt/qb-env/bin:/bin:/usr/bin"
        if profile:
            path = f"/opt/{profile}/bin:{path}"
        sourced = subprocess.check_output(
            ["sh", "-c", '. ~/.nvm/nvm.sh; printf "%s" "$PATH"'],
            env={"HOME": str(home), "PATH": path},
            text=True,
        ).split(":")
        expected = [str(home / ".nvm/bin")]
        if profile:
            expected.append(f"/opt/{profile}/bin")
        expected.append("/opt/qb-env/bin")
        assert sourced[: len(expected)] == expected
    original.assert_not_awaited()
    assert [u for u, _ in commands] == ["root", None]


@pytest.mark.parametrize("version", [None, "latest", "1.10.1"])
def test_bad_version_rejected_before_install(agent, version):
    agent._version = version
    with pytest.raises(RuntimeError, match="version 1.10.0"):
        asyncio.run(agent.install(None))


def test_native_run_keeps_original_provider_and_tool_chain(agent):
    uploads = {}
    commands = []

    async def upload(source, target):
        uploads[str(target)] = Path(source).read_text()

    async def run(command, **kwargs):
        commands.append((command, kwargs))
        return SimpleNamespace(return_code=0, stdout="", stderr="")

    env = SimpleNamespace(exec=run, upload_file=upload, default_user="10001")
    asyncio.run(agent.run("test only", env, SimpleNamespace()))
    models = json.loads(uploads["/tmp/harbor-pi-agent/models.json"])
    (provider,) = models["providers"].values()
    assert (
        provider["apiKey"] == "$OPENAI_API_KEY"
        and provider["baseUrl"] == "http://127.0.0.1:8080/v1"
    )
    assert (
        provider["api"] == "openai-completions"
        and provider["models"][0]["id"] == "DeepSeek-V4.1-Flash"
    )
    assert any("const maxTurns = 12;" in body for body in uploads.values())
    cmd, opts = commands[-1]
    assert (
        ". ~/.nvm/nvm.sh" in cmd
        and "pi --print --mode json" in cmd
        and "--extension" in cmd
    )
    assert opts["env"]["OPENAI_API_KEY"] == "local-only" and not (
        {"QB_API_KEY", "PJLAB_API_KEY"} & opts["env"].keys()
    )
