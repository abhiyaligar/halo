# Base Gemma 3 evaluation

The unadapted `google/gemma-3-12b-it` baseline ran on OpenRouter with Daytona concurrency
set to 20 and fault hints disabled. The recorded baseline date is Dec 12, 2026.

The base model passed **6 of 40 cases (15%)** on the full frozen evaluation set.

The verified passes were `easy_01_image_pull`, `mid_02_probe_path`,
`mid_03_readiness_only`, `mid_06_missing_configmap_ref`,
`mid_09_replicas_zero`, and `hard_09_quota_starvation`.

- [Base summary](base_eval_summary.json) records totals, case IDs, and the cascading stress result.
- [Standard-case episode report](base_eval_report.json) contains the per-case frozen results.
- [Evaluation record](../docs/EVALUATION.md) compares the base and LoRA SFT runs.
