"""Eval fault: easy_04_node_selector."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_easy_04_node_selector() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "nodeSelector": {"halo.fault/never": "true"},
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "easy_04_node_selector",
    "difficulty": "easy",
    "summary": "Impossible nodeSelector leaves pod Pending",
    "inject": inject_easy_04_node_selector,
    "set": "eval",
}

