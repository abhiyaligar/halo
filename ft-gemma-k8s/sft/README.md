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

## Important

- **Train set only.** Does **not** include the frozen eval holdout (`faults/eval/`, 30 scenarios).
- Synthetic gym faults (`mid_g*` / `hard_g*`), not production cluster dumps.
- Generated with teacher models (see `model` field / `generated_with` in the competition manifest).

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
