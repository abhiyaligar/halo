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

- The cleaned Gemma-compatible export contains 395 verified trajectories from 395 distinct synthetic Gym scenarios. Each conversation starts with a user message, alternates user and assistant turns, and ends with an assistant response.
- OpenAI `gpt-6.2-sol` generated 171 rows. Mistral `deepseek-v4-1-flash-1017` generated 224 rows.
- All 40 evaluation cases are held out from training.
- Teacher models are recorded in the `model` field.

See the [training Gym](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/gym/faults/gym/README.md) and [teacher collection and training guide](https://github.com/abhiyaligar/halo/blob/work/ft-gemma-k8s/docs/TRAINING.md) for the workflow.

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
