# QuantReforge — Harbor research tasks

75 research tasks. Harbor's public checks validate submission structure only. A public reward is **not** a benchmark score. Licensed research data, model credentials and official grading are not distributed here. Verify the independently supplied SHA-256 of `release-manifest.json` and the files it lists before use.

For an offline start, see the [Public Track](public-track/README.md). Its two synthetic examples use the [research windows](tasks/research-windows.csv) but do not reproduce official results. From this checkout run `PYTHONPATH=src python -m quantreforge.public demo` to build, verify and replay both deterministic baselines with local qualification. The published snapshot schema strings are preserved so existing manifest digests remain valid.

To copy a trusted checkout without history, caches or local files, run `PYTHONPATH=src python -m scripts.export_public_release --sha256 "$RELEASE_SHA256" --dest /path/to/new-directory`. Use the independent release manifest digest, not a dataset digest. The exporter verifies and copies only the allowlisted files.

Use Python 3.12, Harbor 0.28.0 and native Linux Docker Compose. Install this snapshot with `python -m pip install .`. Use an approved `quantreforge-runtime:local` image containing Python 3.12, the offline agent toolchain and the data checker. For a local build, `docker/runtime/Dockerfile` requires three independently audited Linux/amd64 inputs: `QB_BASE_IMAGE` (Python and scientific libraries), `QB_CLI_IMAGE` (Node v22.24.0 and the Pi 1.10.0 installation tree) and `QB_RELAY_IMAGE` (socat and libraries). No images, wheels or licensed datasets are included. In a separate build copy, place the six approved CPython 3.12 Linux x86-64 or universal wheels alongside `docker/runtime/wheelhouse/requirements.txt`, under their exact filenames. Verify each SHA-256 and wheel RECORD. BuildKit mounts them read-only and installs them without network access into `/opt/qb-env` in the image. The environment inherits the pinned numerical stack, joblib 1.6.0 and cloudpickle 3.1.3 from the base image. Check local image IDs, supplied manifest digests, paths and licenses before building with `--pull=false --network=none` on an offline builder. Missing inputs are a stop condition. The configured Harbor adapter overrides only `install()`: it links and checks the offline CLI, then uses native Pi configuration, execution and trajectory handling. Do not pass `-a pi`: this would discard the adapter and invoke an online installer.

Set `QB_DATA_DIR` to a single absolute snapshot root and `QB_MANIFEST_SHA256` to its independently supplied `qb-snapshot.json` digest. Each task has a subdirectory named after the task ID, with `qb-manifest.json` listing the research files and versions. The qualification period belongs to the visible view. Do not point this at raw data.

```sh
python -m quantreforge.prepare                    # all listed views
python -m quantreforge.prepare --task AR-US-03    # alternatively, only this view
python -m quantreforge.prepare --task AR-US-03 --check
```

Prepare a local run copy of the selected task under `PRIVATE_TASK_ROOT`. Specify `user = "10001"` in `[agent]` so Harbor assigns the generated configuration to the non-root agent. Make sure the agent can write the work, log and artifact directories and read the selected research view. If the Docker host must never pull images, prebuild the public verifier with the same tests, set its `docker_image` in `[verifier.environment]` instead of the TOML `network_mode` that can trigger an extra sidecar, and require both Compose services to have `network_mode: none` and `pull_policy: never`. Inspect the merged services and the live containers. Keep `environment_mode = "separate"` and do not mount research data or the socket into the verifier.

Only after authorizing data and model use: configure `.env` from `.env.example`, matching the root and pin above. Use an empty, short, absolute `QB_GATEWAY_DIR` with permissions 0700 per trial. Inject the actual `QB_API_KEY` into the gateway process only, never into the task or the file. The agent uses an inert `QB_PROXY_TOKEN`. The following commands can consume model quota.

```sh
# Gateway terminal
python -m quantreforge.gateway --env-file .env --task AR-US-03 --seconds 3600 --token-budget 500000
# Separate terminal without upstream credentials
HARBOR_TELEMETRY=0 LITELLM_LOCAL_MODEL_COST_MAP=True harbor run -c quantreforge.yaml --env-file .env -p "$PRIVATE_TASK_ROOT/AR-US-03"
```

The research container has no external network. Its loopback relay forwards only to the task's Unix socket. The host gateway alone contacts the upstream. Stop it after each trial. `--env-only` skips dotenv, `--max-requests` caps upstream attempts including retries and `--chat-only` disables other routes. Pi Chat is the only bundled agent profile; Codex (Responses) and Claude Code (Messages) require separate approved toolchains. Basic requests for all three protocols succeeded with DeepSeek-V4.1-Flash, not a full agent trial. Do not infer streaming or tool support from those requests.
