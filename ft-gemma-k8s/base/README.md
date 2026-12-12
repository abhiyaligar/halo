# Base eval (frozen holdout)

Summaries for the **unadapted** `google/gemma-3-12b-it` agent on the K8s SRE gym.

| File | Role |
|------|------|
| `base_eval_summary.json` | Headline counts + pass/fail ids |
| `base_eval_report.json` | Per-episode rows (eval catalog only) |

## Current baseline (2026-12-12)

| Set | Score | Conditions |
|-----|------:|------------|
| **Eval (headline)** | **6 / 30** | OpenRouter `google/gemma-3-12b-it`, Daytona ×20 parallel, `reveal_fault=false` |
| Cascading (stress) | **0 / 10** | Same wave; not the competition headline |

Passed eval ids: `easy_01`, `mid_02`, `mid_03`, `mid_06`, `mid_09`, `hard_09`.

Episode dumps stay under `gym/detached_parallel/` (gitignored); only these summary files are committed.
