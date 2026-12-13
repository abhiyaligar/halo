"""Modal H200 LoRA SFT for ft-gemma (Gemma 3 12B + private Hub traces).

Uses the **public** Halo hopper image (stock Halo 1.3.0 + whitehalo). Edits under
this checkout's ``halo/`` are **not** on the image.

Requires Modal secret ``huggingface-secret`` with key ``HF_TOKEN`` for **every**
run: the SFT dataset is private, so smoke and full train both need Hub read.
``--hub-model-id`` additionally needs write to push adapters.

Assumptions / risks (check on smoke logs):
  - Container workdir ``/workspace`` is the Halo image layout.
  - JSONL ``messages`` + ``assistant_message_template`` must match the Hub chat
    template; ``log_decoded_samples`` prints what Halo trains.
  - ``max_length=65536`` on H200 (H100 80GB OOMs on long-row ``logits.float()``).
  - Full-run checkpoints go under a timestamped directory to avoid overwrite.

Examples (from repo root):

  modal run ft-gemma-k8s/sft/train_modal.py --smoke
  modal run ft-gemma-k8s/sft/train_modal.py
  modal run ft-gemma-k8s/sft/train_modal.py --hub-model-id abhiyaligar/gemma-3-12b-k8s-sre-lora
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import modal

APP_NAME = "halo-ft-gemma-k8s-sft"
HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
VOLUME_NAME = "halo-runs"
CHECKPOINT_ROOT = "/mnt/halo/checkpoints/gemma3-12b-k8s-lora"
MODEL_ID = "google/gemma-3-12b-it"
# Hub dataset must contain only the Gemma-safe JSONL at repo root (no extra *.jsonl,
# or datasets loads them all — e.g. a raw backup doubled rows to 790 and re-broke
# role alternation).
DATASET_ID = "abhiyaligar/halo-ft-gemma-k8s-sre-sft"
# Must byte-match the Hub chat template; confirm with log_decoded_samples on smoke.
ASSISTANT_MARKER = "<start_of_turn>model\n"

app = modal.App(APP_NAME)

# Pin whitehalo only. Do not ``pip install --upgrade`` typing_extensions/aiohttp:
# those upgrades can drift the Halo image; they are only needed on Modal's legacy
# Image Builder (see human-docs/modal.md). Prefer Image Builder 2025.06+.
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    .run_commands("pip install --no-cache-dir 'whitehalo==1.3.0'")
    .env(
        {
            "PYTHONPATH": "/workspace",
            "CUDA_DEVICE_MAX_CONNECTIONS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HOME": "/mnt/halo/hf",
            "HF_DATASETS_CACHE": "/mnt/halo/hf/datasets",
            "TMPDIR": "/mnt/halo/tmp",
            "HALO_SCRATCH": "/mnt/halo",
            "HALO_DATA_ROOT": "/mnt/halo",
            "HALO_IN_CONTAINER": "1",
        }
    )
)

volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True, version=2)


SCRATCH_ROOT = Path("/mnt/halo")


def _ensure_dirs() -> None:
    for subdir in ("hf", "hf/datasets", "tmp", "checkpoints"):
        (SCRATCH_ROOT / subdir).mkdir(parents=True, exist_ok=True)
    (SCRATCH_ROOT / "tmp" / "whitehalo-configs").mkdir(parents=True, exist_ok=True)


def _pin_writable_scratch() -> None:
    """Stop whitehalo AutoScratch from using Modal's read-only ``/__modal/.debug_shell``.

    whitehalo 1.3.0 stages InlineConfig under::
      ``<scratch.mount_point>/tmp/whitehalo-configs``
    With ``AutoScratch``, ``findmnt`` can pick ``/__modal/.debug_shell``, which is
    read-only → ``OSError: [Errno 30] Read-only file system``.

    Fix: set ``HALO_SCRATCH`` and pass ``ExplicitScratch(/mnt/halo)`` into ``wh.sft``.
    Also pin ``TMPDIR`` under that scratch (and clear tempfile's cache).
    """
    import os
    import tempfile

    _ensure_dirs()
    scratch_tmp = SCRATCH_ROOT / "tmp"
    os.environ["HALO_SCRATCH"] = str(SCRATCH_ROOT)
    for key in ("TMPDIR", "TMP", "TEMP"):
        os.environ[key] = str(scratch_tmp)
    tempfile.tempdir = None
    print(
        f"[train_modal] HALO_SCRATCH={SCRATCH_ROOT} TMPDIR={tempfile.gettempdir()}",
        flush=True,
    )


def _checkpoint_dir(*, smoke: bool) -> Path:
    if smoke:
        return Path(CHECKPOINT_ROOT) / "smoke"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path(CHECKPOINT_ROOT) / f"full-{stamp}"


def _build_config(*, smoke: bool, hub_model_id: str | None, output_dir: Path):
    import whitehalo as wh

    extra: list = [
        wh.ConfigEntry(key="conversation_field", value="messages"),
        wh.ConfigEntry(key="assistant_message_template", value=ASSISTANT_MARKER),
        wh.ConfigEntry(key="train_on_completions_only", value=True),
        wh.ConfigEntry(key="use_peft", value=True),
        wh.ConfigEntry(key="lora_r", value=32),
        wh.ConfigEntry(key="lora_alpha", value=64),
        wh.ConfigEntry(
            key="lora_target_modules",
            value=[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
        ),
        wh.ConfigEntry(key="per_device_train_batch_size", value=1),
        wh.ConfigEntry(key="gradient_accumulation_steps", value=8),
        wh.ConfigEntry(key="learning_rate", value=1.0e-4),
        wh.ConfigEntry(key="lr_scheduler_type", value="cosine"),
        wh.ConfigEntry(key="warmup_steps", value=32),
        wh.ConfigEntry(key="seed", value=42),
        # Halo/TRL field name; transformers may FutureWarn about activation_checkpointing.
        wh.ConfigEntry(key="gradient_checkpointing", value=True),
        wh.ConfigEntry(
            key="gradient_checkpointing_kwargs",
            value={"use_reentrant": False},
        ),
        # H200 (~141 GiB): keep full-trace coverage. H100 80GB OOMed at 65k in
        # logits.float() (~35 GiB on ~36k-token rows); H200 has headroom for that.
        wh.ConfigEntry(key="max_length", value=65536),
        wh.ConfigEntry(key="packing", value=False),
        wh.ConfigEntry(key="save_only_model", value=True),
        wh.ConfigEntry(key="logging_steps", value=1),
        wh.ConfigEntry(key="logging_first_step", value=True),
        wh.ConfigEntry(key="log_decoded_samples", value=True),
        wh.ConfigEntry(key="report_to", value="none"),
        wh.ConfigEntry(key="dataloader_num_workers", value=2),
    ]

    if smoke:
        extra.extend(
            [
                wh.ConfigEntry(key="max_steps", value=5),
                wh.ConfigEntry(key="save_strategy", value="no"),
            ]
        )
    else:
        extra.extend(
            [
                wh.ConfigEntry(key="num_train_epochs", value=2.0),
                wh.ConfigEntry(key="save_strategy", value="epoch"),
                wh.ConfigEntry(key="save_total_limit", value=2),
            ]
        )

    if hub_model_id:
        extra.extend(
            [
                wh.ConfigEntry(key="push_to_hub", value=True),
                wh.ConfigEntry(key="hub_model_id", value=hub_model_id),
                # Keep adapters private while iterating; flip public only for hand-in.
                wh.ConfigEntry(key="hub_private_repo", value=True),
            ]
        )

    return wh.InlineConfig(
        model_name_or_path=MODEL_ID,
        output_dir=output_dir,
        dataset=(DATASET_ID,),
        extra=tuple(extra),
    )


def _run_sft(*, smoke: bool, hub_model_id: str | None) -> int:
    """Launch SFT; commit the Volume only when whitehalo returns 0."""
    import os

    import whitehalo as wh

    _pin_writable_scratch()
    os.chdir("/workspace")
    output_dir = _checkpoint_dir(smoke=smoke)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[train_modal] output_dir={output_dir} smoke={smoke}", flush=True)

    # ExplicitScratch is required: AutoScratch can select Modal's read-only debug mount.
    result = wh.sft(
        _build_config(smoke=smoke, hub_model_id=hub_model_id, output_dir=output_dir),
        container=wh.ContainerOptions(scratch=wh.ExplicitScratch(path=SCRATCH_ROOT)),
    )
    rc = int(result.returncode)
    # whitehalo returns a nonzero code on failure rather than always raising.
    if rc == 0:
        volume.commit()
        print("[train_modal] volume.commit() after success", flush=True)
        if hub_model_id:
            from huggingface_hub import HfApi  # noqa: PLC0415

            try:
                revision = HfApi().model_info(hub_model_id, token=True).sha
            except Exception as exc:
                print(f"[train_modal] could not resolve Hub revision ({type(exc).__name__})", flush=True)
            else:
                print(f"[train_modal] Hub head after upload: {hub_model_id}@{revision}", flush=True)
    else:
        print(f"[train_modal] skip volume.commit(); sft returncode={rc}", flush=True)
    return rc


@app.function(
    image=image,
    gpu="H200",
    volumes={"/mnt/halo": volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=60 * 60,
)
def run_smoke() -> int:
    """Five-step smoke (private dataset read via huggingface-secret)."""
    return _run_sft(smoke=True, hub_model_id=None)


@app.function(
    image=image,
    gpu="H200",
    volumes={"/mnt/halo": volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=4 * 3600,
)
def train(hub_model_id: str | None = None) -> int:
    """Full LoRA SFT; optional Hub push. Checkpoints under full-<UTC stamp>/."""
    return _run_sft(smoke=False, hub_model_id=hub_model_id)


@app.local_entrypoint()
def main(smoke: bool = False, hub_model_id: str = "") -> None:
    """Run smoke or full train.

    Flags:
      --smoke              five-step smoke on H200
      --hub-model-id ID    push adapters after full train (ignored for smoke)
    """
    hub = hub_model_id.strip() or None
    if smoke:
        rc = run_smoke.remote()
    else:
        rc = train.remote(hub_model_id=hub)
    if rc != 0:
        raise SystemExit(rc)
