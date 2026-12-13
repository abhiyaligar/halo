"""Modal vLLM OpenAI server: Gemma 3 12B IT + private K8s SRE LoRA.

Daytona sandboxes call this public HTTPS endpoint (``API_BASE_URL``) during
LoRA eval. Base weights are gated; the adapter repo is private — both need
Modal secret ``huggingface-secret`` with ``HF_TOKEN`` and
``vllm-api-secret`` with ``VLLM_API_KEY`` are required.

Deploy (prints a ``*.modal.direct`` URL)::

  modal deploy ft-gemma-k8s/sft/serve_vllm_modal.py

Smoke while a replica is up::

  modal run ft-gemma-k8s/sft/serve_vllm_modal.py

Then point repo-root ``.env`` at the deploy URL for gym mode-2::

  API_BASE_URL=https://<workspace>--halo-ft-gemma-k8s-vllm-serve.modal.direct/v1
  MODEL_NAME=k8s-sre
  MODEL_API_KEY=<the same value as Modal secret VLLM_API_KEY>

Set these deploy-time variables before ``modal deploy`` (the revision must be
an immutable 40-character Hugging Face commit)::

  HALO_LORA_REPO=abhiyaligar/gemma-3-12b-k8s-sre-lora
  HALO_LORA_REVISION=<40-character-commit>
  HALO_LORA_ALIAS=k8s-sre
  HALO_MODAL_SERVE_APP=halo-ft-gemma-k8s-vllm  # optional
  HALO_MODAL_SERVE_GPU=B200                    # optional; H200 is the default

Stop billing when eval is done::

  modal app stop ${HALO_MODAL_SERVE_APP:-halo-ft-gemma-k8s-vllm}
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import modal

DEFAULT_APP_NAME = "halo-ft-gemma-k8s-vllm"
APP_NAME = os.environ.get("HALO_MODAL_SERVE_APP", DEFAULT_APP_NAME).strip() or DEFAULT_APP_NAME
BASE_MODEL = "google/gemma-3-12b-it"
LORA_REPO = os.environ.get("HALO_LORA_REPO", "abhiyaligar/gemma-3-12b-k8s-sre-lora").strip()
LORA_REVISION = os.environ.get("HALO_LORA_REVISION", "").strip()
# Gym ``MODEL_NAME`` must match this id (OpenAI ``model`` field).
SERVED_LORA_NAME = os.environ.get("HALO_LORA_ALIAS", "k8s-sre").strip()
VLLM_PORT = 8000
N_GPU = 1
GPU_TYPE = os.environ.get("HALO_MODAL_SERVE_GPU", "H200").strip().upper()
# Train used r=32; vLLM refuses adapters above ``--max-lora-rank``.
MAX_LORA_RANK = 32
# 64k is enough with chat truncation; 128k starved concurrency on the prior wave.
MAX_MODEL_LEN = 65536
MINUTES = 60
ADAPTER_CACHE_ROOT = Path("/root/.cache/huggingface/halo-adapters")

if not LORA_REPO:
    raise RuntimeError("HALO_LORA_REPO must name the private adapter repository")
if not re.fullmatch(r"[0-9a-f]{40}", LORA_REVISION):
    raise RuntimeError("HALO_LORA_REVISION must be a pinned lowercase 40-character HF commit SHA")
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", SERVED_LORA_NAME):
    raise RuntimeError("HALO_LORA_ALIAS must be a simple vLLM model alias")
if GPU_TYPE not in {"H200", "B200"}:
    raise RuntimeError("HALO_MODAL_SERVE_GPU must be H200 or B200")

app = modal.App(APP_NAME)

hf_cache_vol = modal.Volume.from_name("halo-vllm-hf-cache", create_if_missing=True)
vllm_cache_vol = modal.Volume.from_name("halo-vllm-cache", create_if_missing=True)

# CUDA image + vLLM. Pin for reproduce; bump only if Gemma-3 / LoRA needs it.
vllm_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install(
        "vllm==0.11.0",
        "huggingface_hub[hf_transfer]==0.36.0",
    )
    .env(
        {
            "HF_HUB_ENABLE_HF_TRANSFER": "1",
            "HF_HOME": "/root/.cache/huggingface",
            "PYTHONPATH": "/root",
            "HALO_LORA_REPO": LORA_REPO,
            "HALO_LORA_REVISION": LORA_REVISION,
            "HALO_LORA_ALIAS": SERVED_LORA_NAME,
            "HALO_MODAL_SERVE_APP": APP_NAME,
        }
    )
    .add_local_file(
        str(Path(__file__).resolve().parent / "serving" / "vllm_gateway.py"),
        "/root/vllm_gateway.py",
    )
)


def _download_adapter() -> Path:
    """Download the configured private adapter at its immutable HF revision."""
    from huggingface_hub import snapshot_download

    repo = os.environ.get("HALO_LORA_REPO", "").strip()
    revision = os.environ.get("HALO_LORA_REVISION", "").strip()
    if not repo or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise RuntimeError("container is missing its pinned HALO_LORA_REPO/REVISION")
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if not token:
        raise RuntimeError("huggingface-secret must set HF_TOKEN for the private adapter")

    local_dir = ADAPTER_CACHE_ROOT / repo.replace("/", "--") / revision
    snapshot_download(
        repo_id=repo,
        revision=revision,
        token=token,
        local_dir=str(local_dir),
        allow_patterns=[
            "adapter_config.json",
            "adapter_model.safetensors",
            "adapter_model.bin",
        ],
    )
    if not (local_dir / "adapter_config.json").is_file() or not any(
        (local_dir / filename).is_file()
        for filename in ("adapter_model.safetensors", "adapter_model.bin")
    ):
        raise RuntimeError(f"pinned adapter snapshot is incomplete: {local_dir}")
    return local_dir


def _vllm_cmd(adapter_path: Path, api_key: str) -> list[str]:
    return [
        "vllm",
        "serve",
        BASE_MODEL,
        "--host",
        "0.0.0.0",
        "--port",
        str(VLLM_PORT),
        "--dtype",
        "bfloat16",
        "--max-model-len",
        str(MAX_MODEL_LEN),
        "--gpu-memory-utilization",
        "0.90",
        "--enable-lora",
        "--max-loras",
        "1",
        "--max-lora-rank",
        str(MAX_LORA_RANK),
        "--lora-modules",
        f"{SERVED_LORA_NAME}={adapter_path}",
        "--api-key",
        api_key,
        "--middleware",
        "vllm_gateway.auth_and_route_allowlist",
        # Gemma-3 is multimodal; text-only saves VRAM for the gym agent.
        "--limit-mm-per-prompt",
        json.dumps({"image": 0}),
        "--enforce-eager",
        "--tensor-parallel-size",
        str(N_GPU),
        "--uvicorn-log-level",
        "info",
    ]


@app.function(
    image=vllm_image,
    gpu=f"{GPU_TYPE}:{N_GPU}",
    timeout=6 * 3600,  # long enough for a full Daytona eval wave
    scaledown_window=10 * MINUTES,
    volumes={
        "/root/.cache/huggingface": hf_cache_vol,
        "/root/.cache/vllm": vllm_cache_vol,
    },
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("vllm-api-secret"),
    ],
)
@modal.concurrent(max_inputs=32)
@modal.web_server(port=VLLM_PORT, startup_timeout=15 * MINUTES)
def serve() -> None:
    """Start vLLM; Modal proxies ``/v1/*`` to Daytona."""
    if not os.environ.get("HF_TOKEN") and not os.environ.get("HUGGING_FACE_HUB_TOKEN"):
        raise RuntimeError(
            "huggingface-secret must set HF_TOKEN (gated base + private LoRA)"
        )
    api_key = (os.environ.get("VLLM_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("Modal secret vllm-api-secret must set VLLM_API_KEY")
    adapter_path = _download_adapter()
    cmd = _vllm_cmd(adapter_path, api_key)
    display_cmd = list(cmd)
    display_cmd[display_cmd.index("--api-key") + 1] = "<redacted>"
    print(
        f"[serve_vllm_modal] adapter={LORA_REPO}@{LORA_REVISION} "
        f"alias={SERVED_LORA_NAME}; starting:",
        " ".join(display_cmd),
        flush=True,
    )
    subprocess.Popen(cmd)


def _smoke(url: str = "", timeout_s: int = 12 * MINUTES, model: str = "") -> None:
    """Smoke ``/v1/models`` + chat against a deployed URL (or ``SERVE_URL``).

    Deploy first so Daytona can reach a stable hostname::

      modal deploy ft-gemma-k8s/sft/serve_vllm_modal.py
      modal run ft-gemma-k8s/sft/serve_vllm_modal.py --url https://…modal.direct
    """
    import urllib.error
    import urllib.request

    base = (url or os.environ.get("SERVE_URL") or "").strip().rstrip("/")
    if not base:
        raise SystemExit(
            "Pass --url https://<workspace>--halo-ft-gemma-k8s-vllm-serve.modal.direct\n"
            "after: modal deploy ft-gemma-k8s/sft/serve_vllm_modal.py"
        )
    if base.endswith("/v1"):
        root = base[: -len("/v1")]
    else:
        root = base

    api_key = (os.environ.get("VLLM_API_KEY") or "").strip()
    if not api_key:
        raise SystemExit(
            "Set local VLLM_API_KEY to the value stored in Modal secret vllm-api-secret"
        )
    headers = {"Authorization": f"Bearer {api_key}"}

    requested_model = model.strip() or SERVED_LORA_NAME
    print(
        f"[serve_vllm_modal] probing {root} (LoRA id={SERVED_LORA_NAME!r}, "
        f"test model={requested_model!r}) ...",
        flush=True,
    )
    deadline = time.time() + timeout_s
    last_err = ""
    while time.time() < deadline:
        try:
            request = urllib.request.Request(f"{root}/v1/models", headers=headers)
            with urllib.request.urlopen(request, timeout=30) as resp:
                models = json.loads(resp.read().decode())
                model_ids = [entry.get("id") for entry in models.get("data", [])]
                missing = {SERVED_LORA_NAME, requested_model} - set(model_ids)
                if missing:
                    raise SystemExit(
                        f"/v1/models is missing expected IDs {sorted(missing)!r}; got {model_ids!r}"
                    )
                print("[serve_vllm_modal] /v1/models OK; aliases:", model_ids, flush=True)
                break
        except urllib.error.HTTPError as exc:
            last_err = str(exc)
            if exc.code in {401, 403}:
                raise SystemExit(
                    f"models auth failed ({exc.code}); check local VLLM_API_KEY against "
                    "Modal secret vllm-api-secret"
                ) from exc
            time.sleep(5)
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
            time.sleep(5)
    else:
        raise SystemExit(f"health failed: {last_err}")

    payload = json.dumps(
        {
            "model": requested_model,
            "messages": [{"role": "user", "content": "Reply with exactly: ok"}],
            "max_tokens": 8,
            "temperature": 0,
        }
    ).encode()
    req = urllib.request.Request(
        f"{root}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode())
            if result.get("model") != requested_model:
                raise RuntimeError(
                    f"chat used unexpected model alias: {result.get('model')!r}"
                )
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            print(
                f"[serve_vllm_modal] chat OK; model={result['model']!r}; "
                f"response={content[:300]!r}",
                flush=True,
            )
    except urllib.error.HTTPError as exc:
        print(exc.read().decode()[:1000], flush=True)
        raise

    print(
        f"\nGym .env for LoRA eval:\n"
        f"  API_BASE_URL={root}/v1\n"
        f"  MODEL_NAME={SERVED_LORA_NAME}\n"
        f"  MODEL_API_KEY=<same value as VLLM_API_KEY>\n"
        f"  VLLM_API_KEY=<local value from Modal secret vllm-api-secret>\n"
        "Then open the gym dashboard and select this deployment for the 40-case eval.\n"
        f"Stop GPU: modal app stop {APP_NAME}\n",
        flush=True,
    )


@app.local_entrypoint()
def main(url: str = "", timeout_s: int = 12 * MINUTES, model: str = "") -> None:
    """Keep ``modal run`` smoke support."""
    _smoke(url=url, timeout_s=timeout_s, model=model)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Smoke a deployed Modal vLLM URL")
    parser.add_argument("--url", default="")
    parser.add_argument("--timeout-s", type=int, default=12 * MINUTES)
    parser.add_argument(
        "--model", default="", help="model ID to smoke (defaults to the LoRA alias)"
    )
    args = parser.parse_args()
    _smoke(url=args.url, timeout_s=args.timeout_s, model=args.model)
