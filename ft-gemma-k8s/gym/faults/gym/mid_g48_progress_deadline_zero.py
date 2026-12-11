"""Gym train fault: mid_g48_progress_deadline_zero."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g48_progress_deadline_zero() -> None:
    patch_deployment({
        "spec": {
            "progressDeadlineSeconds": 1,
            "template": {"spec": {
                "nodeSelector": {"kubernetes.io/hostname": "no-node"},
                "containers": [{"name": "web"}]
            }}
        }
    })

SCENARIO = {
    "id": "mid_g48_progress_deadline_zero",
    "difficulty": "mid",
    "summary": 'progressDeadlineSeconds 1 with unschedulable pod → failed rollout',
    "inject": inject_mid_g48_progress_deadline_zero,
    "set": "gym"
}
