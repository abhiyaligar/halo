# LoRA training and serving

The current recipe runs supervised LoRA fine-tuning of `google/gemma-3-12b-it` on verified
Kubernetes repair trajectories. See the [dataset card](../sft/README.md) for the row format and
the [evaluation record](EVALUATION.md) for the base and adapted scores.

## Collect teacher traces

Use the `gym` catalog in teacher mode. Successful trajectories are exported to
`sft/sft_traces.jsonl`. The collector requires a verified repair and keeps both evaluation
holdouts out of the export. Use **Infrastructure and training**, then **Teacher / gym data**
in the dashboard, or follow the [teacher CLI recipes](../gym/CLI_REFERENCE.md#common-recipes).

## Train on Modal

The [training entry point](../sft/train_modal.py) runs on H200 and requires the Modal secret
`huggingface-secret` containing `HF_TOKEN`. The token needs read access to the Gemma
checkpoint and the configured teacher dataset. The [LoRA recipe](../sft/gemma3-12b-k8s-lora.yaml)
documents the rank, target modules, and assistant-only training mask.

From the repository root, run the five-step training smoke, then launch the full run:

~~~powershell
modal run ft-gemma-k8s/sft/train_modal.py --smoke
modal run ft-gemma-k8s/sft/train_modal.py
~~~

The full job writes to a timestamped checkpoint directory on the Modal `halo-runs` volume.
For a Hub export, pass `--hub-model-id <owner/repo>` with a write-enabled Hub token.
The current entry point initializes LoRA on base Gemma for each new training job.

## Serve and evaluate an adapter revision

The [serving entry point](../sft/serve_vllm_modal.py) serves a pinned adapter revision using
vLLM and defaults to the `k8s-sre` alias. Serving accepts B200 or H200 and uses
`vllm-api-secret` with `VLLM_API_KEY` for authenticated requests.

Use **Run the 40-case eval** in the dashboard to enter the Hub repo and commit, verify the
endpoint, and launch the Daytona run. See the [dashboard walkthrough](../gym/README.md#run-all-40-cases-from-the-dashboard).
