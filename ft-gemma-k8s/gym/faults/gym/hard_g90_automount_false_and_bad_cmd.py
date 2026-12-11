"""Gym train fault: hard_g90_automount_false_and_bad_cmd."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g90_automount_false_and_bad_cmd() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": False,
            "containers": [{
                "name": "web",
                "command": ["sh", "-c", "test -f /var/run/secrets/kubernetes.io/serviceaccount/token || exit 1"]
            }]
        }}}
    })

SCENARIO = {
    "id": "hard_g90_automount_false_and_bad_cmd",
    "difficulty": "hard",
    "summary": 'automountServiceAccountToken false + bad command',
    "inject": inject_hard_g90_automount_false_and_bad_cmd,
    "set": "gym"
}
