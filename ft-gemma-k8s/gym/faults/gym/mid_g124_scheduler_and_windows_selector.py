"""Gym train fault: mid_g124_scheduler_and_windows_selector."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g124_scheduler_and_windows_selector() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g124_scheduler_and_windows_selector",
    "difficulty": "mid",
    "summary": 'schedulerName is missing and nodeSelector demands windows/s390x',
    "inject": inject_mid_g124_scheduler_and_windows_selector,
    "set": "gym",
}
