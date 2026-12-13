#!/usr/bin/env python3
"""Probe a deployed Modal vLLM URL until healthy, then chat once."""

from __future__ import annotations

import json
import os
import argparse
import time
import urllib.error
import urllib.request

DEFAULT_APP_NAME = os.environ.get("HALO_MODAL_SERVE_APP", "halo-ft-gemma-k8s-vllm").strip()
DEFAULT_ROOT = f"https://halocompetition--{DEFAULT_APP_NAME}-serve.us-east.modal.run"
TIMEOUT_S = 20 * 60


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", help="deployed Modal endpoint root")
    parser.add_argument(
        "--model", default="", help="model ID to smoke (defaults to the LoRA alias)"
    )
    args = parser.parse_args(argv)
    root = (args.url or os.environ.get("SERVE_URL") or DEFAULT_ROOT).rstrip("/")
    model = args.model.strip() or os.environ.get("HALO_LORA_ALIAS", "k8s-sre").strip()
    api_key = (os.environ.get("VLLM_API_KEY") or "").strip()
    if not api_key:
        print("Set VLLM_API_KEY to the value stored in Modal secret vllm-api-secret", flush=True)
        return 2
    headers = {"Authorization": f"Bearer {api_key}"}
    adapter_alias = os.environ.get("HALO_LORA_ALIAS", "k8s-sre").strip()
    print(
        f"probing {root} (adapter alias={adapter_alias!r}, test model={model!r})",
        flush=True,
    )
    deadline = time.time() + TIMEOUT_S
    last = ""
    while time.time() < deadline:
        try:
            req = urllib.request.Request(f"{root}/v1/models", headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                models = json.loads(resp.read().decode())
                model_ids = [entry.get("id") for entry in models.get("data", [])]
                missing = {adapter_alias, model} - set(model_ids)
                if missing:
                    raise SystemExit(
                        f"models missing expected IDs {sorted(missing)!r}; got {model_ids!r}"
                    )
                print("models OK; aliases:", model_ids, flush=True)
                break
        except urllib.error.HTTPError as exc:
            last = str(exc)
            if exc.code in {401, 403}:
                print(
                    "models auth failed; check VLLM_API_KEY against Modal secret vllm-api-secret",
                    flush=True,
                )
                return 1
            print(f"wait: {last}", flush=True)
            time.sleep(10)
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
            print(f"wait: {last}", flush=True)
            time.sleep(10)
    else:
        print(f"health failed: {last}", flush=True)
        return 1

    payload = json.dumps(
        {
            "model": model,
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
        with urllib.request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode())
            if result.get("model") != model:
                raise RuntimeError(f"chat used unexpected model alias: {result.get('model')!r}")
            print(f"chat OK; model={result['model']!r}", flush=True)
    except urllib.error.HTTPError as exc:
        print(exc.read().decode()[:1000], flush=True)
        return 1
    print(f"SERVE_OK {root} model={model}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
