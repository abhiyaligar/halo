# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-gemma
- Model: google/gemma-3-12b-it
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: openrouter, white-circle, modal
- Team lead: @abhiyaligar
- Branch of the public fork that holds the final code: work

## What changed and why

<!-- Three to six sentences: what you changed, where in Halo, and why it is better. -->

## Result

- Baseline (no LoRA): **6 / 30** on frozen eval (`catalog=eval`), OpenRouter `google/gemma-3-12b-it`, Daytona ×20, `reveal_fault=false` (2026-12-12). Cascading stress same wave: **0 / 10** (not the headline).
- With LoRA: *pending* (`result.value`).

## How to reproduce

```bash
# the one command from run.command in submission.yaml
```

<!-- GPUs it needs, the GPU type you measured on, and how many minutes it takes. -->

## What it builds on

<!-- Anyone else's published work you reused, with links, or "nothing". The same entries as builds_on. -->

## Limits

<!-- Where it does not help, what it costs, what you did not test. -->

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @abhiyaligar, 2026-12-10
