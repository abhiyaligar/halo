"""Stage the pinned public Gemma evaluation snapshots without credentials."""

import sys

from huggingface_hub import snapshot_download


BASE_FILES = (
    "added_tokens.json",
    "chat_template.json",
    "config.json",
    "generation_config.json",
    "model-000??-of-00005.safetensors",
    "model.safetensors.index.json",
    "preprocessor_config.json",
    "processor_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer.model",
    "tokenizer_config.json",
)


def main() -> None:
    fetch_base, fetch_adapter = sys.argv[1:]
    if fetch_base == "true":
        # This public revision matches the model, tokenizer, and weight blob
        # fingerprints of google/gemma-3-12b-it@96b6f1eccf38110c56df3a15bffe176da04bfd80.
        snapshot_download(
            "unsloth/gemma-3-12b-it",
            revision="501c7d1faaa742f09f47640a5b2ce5e033eb79e1",
            token=False,
            local_dir="/base",
            allow_patterns=BASE_FILES,
        )
    if fetch_adapter == "true":
        snapshot_download(
            "abhiyaligar/gemma-3-12b-k8s-sre-lora",
            revision="78546e36181eef4f97c4497ccb7ff23b6090c150",
            token=False,
            local_dir="/adapter",
            allow_patterns=["adapter_config.json", "adapter_model.safetensors"],
        )


if __name__ == "__main__":
    main()
