"""Eval fault: mid_07_missing_service_account."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_07_missing_service_account() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "serviceAccountName": "web-sa-does-not-exist",
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_07_missing_service_account",
    "difficulty": "mid",
    "summary": "Pod uses a non-existent ServiceAccount",
    "inject": inject_mid_07_missing_service_account,
    "set": "eval",
}

