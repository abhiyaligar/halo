# Evaluation results

The frozen evaluation set contains **40 cases**. The model receives the
live Kubernetes workload without a fault ID or diagnosis. A case passes only after the agent
claims `FIXED` and the independent verifier confirms the original Deployment UID, a Ready Pod,
and HTTP 200 at the workload's NodePort.

## Base and LoRA SFT runs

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

The [case-level report](../gym/parallel_reports/LORA_EVAL_2026-12-13.md) covers a separate
40-case run and two follow-ups:

| Run | Scope | Outcome |
|---|---|---|
| `20261213-091333-90037fe4` | 40 assigned cases | 18 verified passes, 17 failures with traces, five incomplete archives |
| `20261213-123527-c1f3c1e4` | 22 previously unsuccessful or incomplete cases | 11 new verified passes |
| `20261213-131830-8b84da54` | 11 remaining failures | Two new verified passes, eight failures with verifier results, one HTTP 404 before final verification |

Those diagnostic runs reached **31/40 distinct passes across three attempts**. The **25/40**
result above comes from one complete run of the entire catalog.

See the [Gym guide](../gym/README.md) for the run workflow and the
[report index](../gym/parallel_reports/README.md) for saved summaries.
