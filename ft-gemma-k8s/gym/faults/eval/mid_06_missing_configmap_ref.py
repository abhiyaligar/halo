"""Eval fault: mid_06_missing_configmap_ref."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_06_missing_configmap_ref() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "envFrom": [{"configMapRef": {"name": "app-config-missing"}}],
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_06_missing_configmap_ref",
    "difficulty": "mid",
    "summary": "envFrom references a missing ConfigMap",
    "inject": inject_mid_06_missing_configmap_ref,
    "set": "eval",
}

