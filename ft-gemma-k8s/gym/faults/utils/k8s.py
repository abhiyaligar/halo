"""kubectl helpers and Deployment/Service patches."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Sequence
from typing import Any

from faults.utils.constants import DEPLOYMENT, NAMESPACE


def run(cmd: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{detail}")
    return proc


def kubectl(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["kubectl", *args], check=check)


def apply_yaml(manifest: str) -> None:
    proc = subprocess.run(
        ["kubectl", "apply", "-f", "-"],
        input=manifest,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"kubectl apply failed:\n{proc.stderr or proc.stdout}")
    if proc.stdout.strip():
        print(proc.stdout.strip(), flush=True)


def reset_namespace() -> None:
    kubectl("delete", "namespace", NAMESPACE, "--wait=true", "--timeout=180s", check=False)
    deadline = time.time() + 180
    while time.time() < deadline:
        proc = kubectl("get", "namespace", NAMESPACE, check=False)
        if proc.returncode != 0:
            return
        time.sleep(2)
    raise TimeoutError(f"namespace {NAMESPACE} did not terminate")


def _patch_deploy(*, patch_type: str, body: str, attempts: int = 5) -> None:
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            kubectl(
                "patch",
                "deploy",
                DEPLOYMENT,
                "-n",
                NAMESPACE,
                "--type",
                patch_type,
                "-p",
                body,
            )
            return
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            print(
                f"[fault_generator] patch deploy ({patch_type}) "
                f"attempt {attempt}/{attempts} failed: {exc}",
                flush=True,
            )
            time.sleep(2)
    assert last_exc is not None
    raise last_exc


def patch_deployment(
    patch: dict[str, Any],
    *,
    attempts: int = 5,
    recreate: bool = True,
) -> None:
    body = json.loads(json.dumps(patch))
    if recreate:
        json_patch_deployment(
            [{"op": "replace", "path": "/spec/strategy", "value": {"type": "Recreate"}}],
            attempts=attempts,
            recreate=False,
        )
        body.setdefault("spec", {}).pop("strategy", None)
    _patch_deploy(patch_type="strategic", body=json.dumps(body), attempts=attempts)


def json_patch_deployment(
    ops: list[dict[str, Any]],
    *,
    attempts: int = 5,
    recreate: bool = True,
) -> None:
    body_ops = list(ops)
    if recreate:
        body_ops = [
            {"op": "replace", "path": "/spec/strategy", "value": {"type": "Recreate"}},
            *body_ops,
        ]
    _patch_deploy(patch_type="json", body=json.dumps(body_ops), attempts=attempts)


def patch_service(name: str, patch: dict[str, Any]) -> None:
    kubectl("patch", "svc", name, "-n", NAMESPACE, "--type", "merge", "-p", json.dumps(patch))
