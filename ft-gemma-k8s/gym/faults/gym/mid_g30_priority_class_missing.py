"""Gym train fault: mid_g30_priority_class_missing."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g30_priority_class_missing() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "priorityClassName": "halo-guaranteed-missing",
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "mid_g30_priority_class_missing",
    "difficulty": "mid",
    "summary": 'priorityClassName missing → pod rejected/Pending',
    "inject": inject_mid_g30_priority_class_missing,
    "set": "gym"
}
