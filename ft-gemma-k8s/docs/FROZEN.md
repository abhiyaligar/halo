# Frozen evaluation set

All 40 evaluation cases are held out from training.

| Catalog | Purpose |
|---|---|
| [Frozen](../gym/faults/eval/README.md) | 30 standard evaluation scenarios |
| [Cascading](../gym/faults/cascading/README.md) | 10 cascading evaluation scenarios |
| [Gym](../gym/faults/gym/README.md) | Training scenarios used for teacher collection |

`--catalog eval` runs the full 40-case frozen set. Teacher mode accepts `--catalog gym`.
The evaluation cases and their episode traces stay out of SFT. Shared fault helpers live in
`gym/faults/utils/`.

See [evaluation results](EVALUATION.md) for recorded scores.
