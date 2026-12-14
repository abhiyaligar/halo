# Teaching Gemma to repair Kubernetes workloads

Team lead: @abhiyaligar

We trained a LoRA adapter for Gemma 3 12B IT with Halo SFT. The agent receives a live synthetic workload and uses `kubectl` to trace and repair the fault. A repair must preserve the original Deployment UID, leave a Pod Ready, and restore HTTP 200 through the workload Service.

## Method

The Gym defines 400 training scenarios. The SFT export contains 395 verified repair trajectories from distinct scenarios. We trained `google/gemma-3-12b-it` with Halo 1.3.0 for two epochs using rank-32 LoRA and training seed 42. The recipe trains on teacher completions. [Training recipe](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/sft/gemma3-12b-k8s-lora.yaml) · [Pinned SFT dataset](https://huggingface.co/datasets/abhiyaligar/halo-ft-gemma-k8s-sre-sft/tree/f5fa8e57e6484041a7c5d539e00548971131cb24) · [Pinned LoRA adapter](https://huggingface.co/abhiyaligar/gemma-3-12b-k8s-sre-lora/tree/78546e36181eef4f97c4497ccb7ff23b6090c150)

## Results

| Evaluation seed | Base | LoRA |
| --- | ---: | ---: |
| 42 | 15/40 | 21/40 |
| 43 | 15/40 | 24/40 |
| 44 | 13/40 | 23/40 |
| Total | 43/120 (35.8%) | 68/120 (56.7%) |

LoRA produced 25 additional verified repairs, a gain of 20.8 percentage points. Each pair used the same frozen cases and one B200 endpoint. A seed 44 Base startup retry contributed one outcome. These results measure synthetic incidents. Production coverage and general regressions remain unmeasured.

## Reproducing training and evaluation

The submission manifest records the Modal training and export command in `finetune.command`. The judge-facing `finetune.eval_command` scores one model and seed across all 40 frozen cases. It runs in the public Halo image with a fresh disposable k3s cluster and a loopback vLLM server serving the selected model weights. [Submission manifest](https://github.com/abhiyaligar/halo/blob/work/competition/submission.yaml) · [Evaluation guide](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/docs/EVALUATION.md) · [Per-case results](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/docs/eval-results.csv)

The GPU-host launcher can fetch the same Gemma base files from a pinned public Unsloth snapshot under the Gemma terms. [Public snapshot](https://huggingface.co/unsloth/gemma-3-12b-it/tree/501c7d1faaa742f09f47640a5b2ce5e033eb79e1)

## Platforms used

| Platform | How we used it |
| --- | --- |
| Modal | Ran the full Halo LoRA SFT call on one H200 for about 32 minutes and hosted vLLM on B200 for each matched evaluation pair. |
| Daytona | Ran isolated k3s sandboxes for teacher trajectory collection and eight parallel workers per evaluation wave. |
| OpenRouter | Served Gemma 3 12B IT for the initial baseline on the frozen cases. |
| OpenAI | Served `gpt-6.2-sol`, which collected 171 verified repair trajectories in the Gym. |
| Mistral | Served `deepseek-v4-1-flash-1017`, which collected 224 verified repair trajectories in the Gym. |
| White Circle | Logged messages, reasoning, tool calls, and verification results during Gym data collection and cloud evaluation. Policies flagged destructive `kubectl` commands for review. |
| Hugging Face | Hosts the public LoRA adapter and SFT dataset. |
| NVIDIA Brev | Provided an H100 for evaluator verification. |
| Lovable | Hosts the [public writeup and evaluation charts](https://ft-gemma.lovable.app/). |

The Kubernetes verifier determined the repair scores.
