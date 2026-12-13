---
license: apache-2.0
task_categories:
- text-generation
language:
- en
tags:
- halo-competition
- ft-gemma
- kubernetes
- sre
- sft
pretty_name: Halo ft-gemma K8s SRE SFT traces
size_categories:
- n<1K
---

# Halo ft-gemma K8s SRE SFT traces

**For the White Circle Halo Competition** (`ft-gemma` track).

Verified teacher trajectories for Supervised Fine-Tuning of `google/gemma-3-12b-it` on a synthetic Kubernetes troubleshooting gym (Daytona sandboxes). Each row is a successful episode (`reward = 1`) with chat `messages` suitable for Halo SFT (`conversation_field: messages`).

## Dataset scope

- The dataset contains successful teacher trajectories from synthetic Gym faults.
- All 40 evaluation cases are held out from training.
- Teacher models are recorded in the `model` field.

See the [Modal training and serving guide](../docs/TRAINING.md) for the workflow.

## Format

JSONL. One object per line. Fields include:

| Field | Description |
|-------|-------------|
| `messages` | `[{role, content}, …]` user/assistant turns |
| `fault_family` | Gym scenario id |
| `difficulty` | `mid` or `hard` |
| `reward` | `1.0` (verified success only) |
| `model` | Teacher model id that produced the trace |
| `verifier` | Ready / HTTP / FIXED metadata |

## License

Apache-2.0.
