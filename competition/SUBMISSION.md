# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Competition tracks

| Entry | Track ID | Category |
| --- | --- | --- |
| Best Gemma post-training | `ft-gemma` | Main track |
| Best use of Modal | `modal` | Partner best-use |
| Best use of OpenRouter | `openrouter` | Partner best-use |
| Best use of White Circle | `white-circle` | Partner best-use |
| Best use of Lovable | `lovable` | Partner best-use |

- Model: google/gemma-3-12b-it
- Team lead: @abhiyaligar
- Public submission branch: `work`

## What changed and why

We used Halo LoRA SFT to teach Gemma to diagnose and repair synthetic Kubernetes incidents using `kubectl`. A pass requires a `FIXED` claim and independent verification of the original Deployment UID, a Ready Pod, and HTTP 200 through the workload Service.

## Result

**43/120 Base vs. 68/120 LoRA** across three matched runs on the frozen evaluation catalog. Each pair used one B200 endpoint and eight Daytona workers per wave.

| Evaluation seed | Base | LoRA |
| --- | ---: | ---: |
| 42 | 15/40 | 21/40 |
| 43 | 15/40 | 24/40 |
| 44 | 13/40 | 23/40 |

One Base case at seed 44 was retried after a startup failure and counted once. [Per-case results](../ft-gemma-k8s/docs/eval-results.csv)

## How to reproduce

Run the LoRA evaluation from the repository root.

```bash
bash ft-gemma-k8s/gym/reproduce.sh k8s-sre 42
```

Pass `google/gemma-3-12b-it` for the base model and use seed 42, 43, or 44. The launcher starts k3s and vLLM on a Linux GPU host with NVIDIA Docker. Inside the public Halo image, it uses a provisioned local runtime. The manifest records the training and export command in `finetune.command`. [Evaluation guide](../ft-gemma-k8s/docs/EVALUATION.md)

## What it builds on

Google Gemma 3 12B IT is the base model. Halo SFT trains the adapter on verified Gym repair trajectories. [Training dataset](https://huggingface.co/datasets/abhiyaligar/halo-ft-gemma-k8s-sre-sft) · [LoRA adapter](https://huggingface.co/abhiyaligar/gemma-3-12b-k8s-sre-lora)

## Platforms used

| Platform | How we used it |
| --- | --- |
| Modal | Ran the full Halo LoRA SFT call on one H200 for about 32 minutes and hosted vLLM on B200 for evaluation. |
| Daytona | Ran parallel k3s sandboxes for teacher trajectory collection and evaluation. |
| OpenRouter | Served Base Gemma for the initial Kubernetes evaluation. |
| OpenAI | Served `gpt-6.2-sol` as a teacher for collecting Gym repair trajectories. |
| Mistral | Served `deepseek-v4-1-flash-1017` as a teacher for collecting Gym repair trajectories. |
| White Circle | Logged messages, reasoning, tool calls, and outcomes during data collection and cloud evaluation. Policies flagged destructive `kubectl` commands for review. |
| Hugging Face | Hosts the public LoRA adapter and SFT dataset. |
| NVIDIA Brev | Provided an H100 for evaluator verification. |
| Lovable | Hosts the [public writeup and evaluation charts](https://ft-gemma.lovable.app/). |

## Limits

The score measures synthetic Kubernetes recovery. Production incident coverage and general regressions remain unmeasured.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @abhiyaligar, 2026-12-10
