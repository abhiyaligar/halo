# Kubernetes evaluation gym

Daytona runs each case in a k3s sandbox. The agent diagnoses the workload, executes `kubectl`
actions, and claims `FIXED` after checking the result. See [evaluation results](../docs/EVALUATION.md)
for the base and LoRA runs, and the [CLI reference](CLI_REFERENCE.md) for unattended jobs.

## Run all 40 cases from the dashboard

From the repository root in PowerShell:

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r ft-gemma-k8s\gym\requirements.txt
.\.venv\Scripts\python.exe -X utf8 ft-gemma-k8s\gym\tui.py
~~~

1. Choose **Run the 40-case eval**. The wizard checks the Daytona snapshot and prompts for missing credentials.
2. Deploy a pinned adapter on Modal or select a saved deployment. The wizard runs an authenticated model smoke test before starting workers.
3. Accept **8 Daytona sandboxes**. The combined catalog assigns **40 distinct cases**, five per sandbox.
4. Choose **Observe every 15 seconds** to watch the run. Use **Results and cleanup** to fetch the completed episodes and view the score.

Configuration is read from the repository-root `.env`. See the [environment template](.env.example)
and [CLI credential reference](CLI_REFERENCE.md#env-setup) for the Daytona and White Circle
variables. Modal serving uses `huggingface-secret` with `HF_TOKEN` and `vllm-api-secret`
with `VLLM_API_KEY`.

## Catalogs and scoring

| Catalog | Cases | Purpose |
|---|---:|---|
| `frozen` | 30 | Standard cases in the frozen evaluation set |
| `cascading` | 10 | Cascading cases in the frozen evaluation set |
| `eval` | 40 | [Full frozen evaluation set](../docs/FROZEN.md) |
| `gym` | 400 | Teacher trace collection and training |

The model receives the live workload and repair instructions. The fault ID and root-cause
description stay hidden. A pass requires the original Deployment UID, a Ready Pod, an HTTP 200
response from `/` on NodePort 30080, and an explicit `<done>FIXED</done>` claim.

When a loop guard trips and time remains, the agent gets one verifier-guided recovery turn.
Set `HALO_VERIFIER_RECOVERY=0` in the dashboard's launching shell or the repository-root
`.env` for a matched comparison with the earlier loop guards.

## Run files

The dashboard stores selected runs under `gym/detached_parallel/tui/`. Each run has a
`state.json` manifest and a sibling `state-artifacts/` directory for worker results.
The observation screen backs up completed episodes and a bounded snapshot of active progress.
The [report index](parallel_reports/README.md) links the saved Markdown summaries.

Teacher mode exports verified Gym trajectories for SFT. See [training and serving](../docs/TRAINING.md)
for the Modal workflow.

## Layout

```
ft-gemma-k8s/
  README.md                       Project overview and quick start
  base/
    README.md                     Base-model evaluation
  docs/
    FROZEN.md                     Frozen evaluation set notes
    PHASES.md                     Implementation notes
  gym/
    tui.py                        Interactive Daytona and Modal dashboard
    setup_and_run.py              Snapshot setup and single-sandbox orchestration
    parallel_runner.py            Case sharding, launch, status, and fetch
    observe.py                    Command-line progress and budget estimates
    setup_whitecircle.py          White Circle setup
    Dockerfile                    Daytona sandbox image
    requirements.txt              Host CLI dependencies
    .env.example                  Local configuration template
    README.md                     Gym usage and evaluation workflow
    host/
      __init__.py
      providers.py                Provider configuration and routing
      run_state.py                Run manifest paths, writes, loading, and case coverage
      artifacts.py                Worker backup, validation, and local file locks
      eval_runs.py                Saved result aggregation and comparisons
    snapshot/
      README.md                   Snapshot build context
      build_snapshot.py           Host-side Daytona snapshot builder
      start_k8s.sh                Starts k3s and waits for node readiness
      suite_runner.py             Runs a worker's cases and writes reports
      fault_generator.py          Loads and injects the selected fault
      sandbox_agent.py            Model calls, kubectl, recovery, and verification
      manifest_action.py          Validates structured manifests
    faults/
      __init__.py                 Scenario catalog and lookup
      __main__.py                 Fault CLI module entry point
      cli.py                      Fault CLI implementation
      eval/                       30 standard evaluation scenarios
      cascading/                  10 cascading evaluation scenarios
      gym/                        400 training scenarios
      utils/
        __init__.py
        baseline.py               Baseline workload helpers
        constants.py              Shared scenario constants
        k8s.py                    Kubernetes helpers for fault injection
        nginx.py                  Shared nginx configuration helpers
    tests/
      __init__.py
      test_tui.py                 Dashboard flows
      test_parallel_runner.py     Sharding, launch, retries, and artifact backup
      test_eval_runs.py           Result aggregation and comparisons
      test_sandbox_agent.py       Agent parsing, loop guards, recovery, and verification
      test_manifest_action.py     Manifest validation
    tools/
      _retry_context400.py        Historical rerun utility
    detached_parallel/            Saved runs and fetched artifacts
    parallel_reports/             Markdown evaluation and validation reports
  sft/
    README.md                     Dataset description
    train_modal.py                Modal training entry point
    serve_vllm_modal.py           Modal serving entry point
    gemma3-12b-k8s-lora.yaml        LoRA training configuration
    sft_traces.jsonl               Verified teacher traces
    sft_traces_gemma.jsonl         Gemma-formatted local export
    serving/
      vllm_gateway.py             Bearer authentication and endpoint allowlist
      _smoke_serve_url.py          Standalone endpoint probe
```

The dashboard launches the parallel runner on the host. Each worker runs the suite runner and
sandbox agent inside Daytona. The bundle sent to a worker contains the runtime scripts and the
assigned fault modules. The agent calls the model on Modal, and the host reports scores from the
fetched episode artifacts. Older detached runs and last-run files are stored directly under gym/.

From the repository root, run the offline suite:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s ft-gemma-k8s/gym
```
