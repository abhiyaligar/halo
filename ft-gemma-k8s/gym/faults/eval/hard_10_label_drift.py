"""Eval fault: hard_10_label_drift."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_10_label_drift() -> None:
    # New pods lose Service selector match.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"labels": {"app": "web-api-v2", "tier": "api"}},
                    "spec": {"containers": [{"name": "web"}]},
                }
            }
        }
    )


# --- Insane (5) ---

SCENARIO = {
    "id": "hard_10_label_drift",
    "difficulty": "hard",
    "summary": "Pod template labels drift away from Service selector",
    "inject": inject_hard_10_label_drift,
    "set": "eval",
}

