---
base_model: google/gemma-3-12b-it
base_model_relation: adapter
library_name: peft
tags:
- halo-competition
- ft-gemma
- kubernetes
- lora
---

# Gemma 3 12B IT Kubernetes SRE LoRA

This adapter was trained for the **White Circle Halo Competition** in the `ft-gemma` track. It adapts Google Gemma 3 12B IT using Halo supervised fine-tuning on verified Kubernetes repair trajectories.

## Training

The [SFT dataset](https://huggingface.co/datasets/abhiyaligar/halo-ft-gemma-k8s-sre-sft) comes from teacher runs on synthetic k3s workloads. The [Halo recipe](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/sft/gemma3-12b-k8s-lora.yaml) uses rank-32 LoRA and training seed 42 on Modal H200. The training and frozen evaluation catalogs are separate.

## Evaluation

The evaluated adapter revision is `78546e36181eef4f97c4497ccb7ff23b6090c150`. Base Gemma passed 43 of 120 case executions and the LoRA adapter passed 68 of 120. Each seed pair used the same 40 frozen Kubernetes cases, a Modal B200 endpoint, and the same repair verifier. The [evaluation record](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/docs/EVALUATION.md) gives per-seed results and recovery details.

## Usage and limits

Load the adapter with `google/gemma-3-12b-it`. The repository contains the Modal vLLM serving entry point and the Kubernetes evaluator. The measured results cover synthetic incidents in disposable clusters.
