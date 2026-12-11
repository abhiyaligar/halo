"""Gym train fault: mid_g44_working_dir_missing."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g44_working_dir_missing() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "workingDir": "/does/not/exist",
            "command": ["nginx", "-g", "daemon off;"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g44_working_dir_missing",
    "difficulty": "mid",
    "summary": 'workingDir /not/exists may break relative configs',
    "inject": inject_mid_g44_working_dir_missing,
    "set": "gym"
}
