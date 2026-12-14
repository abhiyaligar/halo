# Gemma 3 Kubernetes troubleshooting

This project fine-tunes Gemma 3 12B IT for multi-turn Kubernetes repair. Modal serves the LoRA
adapter through vLLM, and Daytona runs isolated k3s environments that verify each repair.

## Base and LoRA SFT results

Each model was scored on all 40 frozen cases at seeds 42, 43, and 44. Each seed
pair used the same Modal B200 endpoint and verifier.

| Run | Score |
|---|---:|
| Base Gemma 3 12B IT | **43/120 (35.8%)** |
| LoRA SFT | **68/120 (56.7%)** |

LoRA produced **25 more verified repairs**, a gain of **20.8 percentage points**.
See the [evaluation record](docs/EVALUATION.md) for per-seed outcomes and run conditions.

The [local evaluator](docs/EVALUATION.md#run-the-evaluator-in-the-public-halo-image) scores one
model and seed from the public Halo image with local k3s and vLLM.

## Start the dashboard

From the repository root in PowerShell:

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r ft-gemma-k8s\gym\requirements.txt
.\.venv\Scripts\python.exe -X utf8 ft-gemma-k8s\gym\tui.py
~~~

Choose **Run the 40-case eval** to deploy or reuse a Modal endpoint, verify it, and launch
eight Daytona workers. The [Gym guide](gym/README.md#run-all-40-cases-from-the-dashboard)
covers credentials, observation, and artifact fetch.

## Documentation

| Document | Covers |
|---|---|
| [Evaluation results](docs/EVALUATION.md) | Base, LoRA SFT, full-run scores, and diagnostic reruns |
| [Base evaluation](base/README.md) | Baseline case IDs and evidence files |
| [Frozen evaluation set](docs/FROZEN.md) | Evaluation and training catalog boundaries |
| [Gym guide](gym/README.md) | Dashboard, scoring, saved runs, and file-by-file layout |
| [Daytona CLI reference](gym/CLI_REFERENCE.md) | Provider routing, detached commands, and advanced recipes |
| [Snapshot scripts](gym/snapshot/README.md) | Daytona image and worker runtime |
| [Training and serving](docs/TRAINING.md) | Teacher collection, Modal SFT, and the pinned adapter |
| [SFT dataset card](sft/README.md) | Teacher trajectory format and dataset scope |

The dashboard and evaluation code live in `gym/`. The Modal training recipe, serving entry
point, and teacher data live in `sft/`. See the [file-by-file layout](gym/README.md#layout).
