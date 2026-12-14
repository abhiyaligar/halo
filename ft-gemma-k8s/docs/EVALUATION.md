# Evaluation results

The frozen evaluation set contains **40 cases**. The model receives the
live Kubernetes workload without a fault ID or diagnosis. A case passes only after the agent
claims `FIXED` and the independent verifier confirms the original Deployment UID, a Ready Pod,
and HTTP 200 at the workload's NodePort.

## Run the evaluator in the public Halo image

From a clean checkout, the manifest runs one Bash command per model and seed.

```bash
bash ft-gemma-k8s/gym/reproduce.sh google/gemma-3-12b-it 42
```

Pass `k8s-sre` to score the adapter. Append `--preflight` to check the runtime
and request one short completion. Each invocation creates a new output directory
under `${TMPDIR:-/tmp}` and prints its path.

Inside the public Halo image, set `KUBECONFIG` to use the provisioned runtime.
The scorer needs the following from inside the image.

- A vLLM server reachable at `http://127.0.0.1:8000/v1` and serving the selected
  model ID. Stage the Gemma base weights and, for adapter runs, the pinned LoRA
  weights during provisioning. [Gemma base](https://huggingface.co/google/gemma-3-12b-it) · [Pinned LoRA adapter](https://huggingface.co/abhiyaligar/gemma-3-12b-k8s-sre-lora/tree/78546e36181eef4f97c4497ccb7ff23b6090c150)
- A writable kubeconfig for a fresh k3s cluster whose API is on loopback. Mount
  the kubeconfig directory and ensure the cluster has no `prod-app` namespace.
  The suite resets that namespace between cases.
- `python` with the OpenAI client and `kubectl` and `curl` on `PATH`.

To score the adapter, pass its served model ID, such as `k8s-sre`. Use a fresh
cluster for each model and seed. The evaluator runs all 40 cases sequentially,
writes per-case traces and `report.json`, and exits
successfully when every case has a verifier result. A failed repair is a valid
result. The scorer needs no credentials and disables White Circle logging.

### Start the runtime on a Linux GPU host

Run the same launcher on a dedicated single-GPU Linux host with NVIDIA Docker
support and space for the images and weights. Leave `KUBECONFIG` unset. The
launcher fetches a pinned public snapshot whose weights, tokenizer, and model
metadata match the official Gemma revision, plus the pinned LoRA adapter for
`k8s-sre`. Set `HALO_GEMMA_BASE_DIR` to reuse an exact local snapshot. Gemma's
terms apply to both sources. [Official revision](https://huggingface.co/google/gemma-3-12b-it/tree/96b6f1eccf38110c56df3a15bffe176da04bfd80) · [Public snapshot](https://huggingface.co/unsloth/gemma-3-12b-it/tree/501c7d1faaa742f09f47640a5b2ce5e033eb79e1) · [Gemma terms](https://gemma.ai/resources/terms/)

The launcher starts k3s and vLLM in their own network namespace, runs the stock
Halo scorer, and removes its containers and temporary downloads on exit. Reports
are in the printed directory under `artifacts/results/`. The launcher does not
authenticate to Hugging Face or install packages.

## Three-seed comparison on Modal and Daytona

`gym/compare_modal_eval.py` takes the URL of one authenticated Modal deployment
serving both Gemma and its adapter. It runs the full catalog for each model at
seeds 42, 43, and 44, with eight Daytona workers per wave. The host polls every
15 seconds, saves the worker artifacts, and writes the matched scores and the
aggregate to `comparison.json` in the selected output directory. The launch
requires the existing Daytona, White Circle, and Modal credentials.

| Evaluation seed | Base Gemma 3 12B IT | Gemma 3 12B IT + LoRA |
| --- | ---: | ---: |
| 42 | 15/40 | 21/40 |
| 43 | 15/40 | 24/40 |
| 44 | 13/40 | 23/40 |
| Total | **43/120 (35.8%)** | **68/120 (56.7%)** |

LoRA repaired 25 additional cases, a gain of 20.8 percentage points. Each
pair shared a B200 vLLM endpoint and used eight Daytona workers for a full
wave. The [per-case evidence](eval-results.csv) records 240 outcomes. The initial
seed 42 attempt had seven pre-injection startup failures and was rerun after
correcting worker reset. The seed 44 Base case that failed to start was rerun
on a fresh worker and counted once.

## Earlier Base and LoRA SFT runs

| Run | Full frozen set | Setup |
|---|---:|---|
| Base Gemma 3 12B IT | **6/40 (15%)** | OpenRouter, baseline run recorded Dec 12, 2026 |
| LoRA SFT | **25/40 (62.5%)** | Modal B200, eight Daytona workers, run `20261213-155002-6486e2dc` |

The [base evaluation](../base/README.md) links the frozen report and records the cascading stress
result. The LoRA SFT run accounts for all 40 cases, with 25 verified passes and 15 failures.
The local Daytona state is at `gym/detached_parallel/tui/eval/20261213-155002-6486e2dc/state.json`.
The run used the
`abhiyaligar/gemma-3-12b-k8s-sre-lora` adapter at revision
`78546e36181eef4f97c4497ccb7ff23b6090c150`.

The recorded base-to-LoRA gain was **19 verified repairs**, or **47.5 percentage points**.

## Diagnostic reruns

The following diagnostic results cover a separate 40-case run and two follow-ups.

| Run | Scope | Outcome |
|---|---|---|
| `20261213-091333-90037fe4` | 40 assigned cases | 18 verified passes, 17 failures with traces, five incomplete archives |
| `20261213-123527-c1f3c1e4` | 22 previously unsuccessful or incomplete cases | 11 new verified passes |
| `20261213-131830-8b84da54` | 11 remaining failures | Two new verified passes, eight failures with verifier results, one HTTP 404 before final verification |

Those diagnostic runs reached **31/40 distinct passes across three attempts**. The **25/40**
result above comes from one complete run of the entire catalog.

See the [Gym guide](../gym/README.md) for the run workflow.
