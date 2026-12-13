# Evaluation and validation reports

Use the [evaluation record](../../docs/EVALUATION.md) for the base and LoRA score table.

| Report | Contents |
|---|---|
| [LoRA diagnostics](LORA_EVAL_2026-12-13.md) | Case-level results from the Dec 13 run and two targeted reruns |
| [Validation summary](VALIDATION_REPORT.md) | Snapshot, catalog, and sandbox injection checks |
| [Evaluation injections](inject_validate_eval_10x.md) | Evaluation catalog injection validation |
| [Cascading injections](inject_validate_cascading_10x.md) | Cascading catalog injection validation |
| [Training injections](inject_validate_gym_10x.md) | Gym catalog injection validation |

The other `inject_validate_*.md` files record validation waves at different shard counts.
Injection reports check whether the fault environment set up as intended. Repair scores
come from the model episode verifier.
