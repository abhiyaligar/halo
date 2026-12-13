# Gemma 3 Kubernetes troubleshooting

This project fine-tunes Gemma 3 12B IT for multi-turn Kubernetes repair. Modal serves the LoRA
adapter through vLLM, and Daytona runs isolated k3s environments that verify each repair.

## Base and LoRA SFT results

Each score covers all 40 cases in the frozen evaluation set.

| Run | Score |
|---|---:|
| Base Gemma 3 12B IT | **6/40 (15%)** |
| LoRA SFT | **25/40 (62.5%)** |

The LoRA SFT run recorded **19 more verified repairs**, an increase of **47.5 percentage points**
over the base run. See the [evaluation record](docs/EVALUATION.md) for the conditions, run IDs,
and targeted rerun history.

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
