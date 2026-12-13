"""Gym train fault: hard_g285_busybox_echo_daemon."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment
from faults.utils.constants import BUSYBOX

def inject_hard_g285_busybox_echo_daemon() -> None:
    from faults.utils.constants import BUSYBOX
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": BUSYBOX,
            "imagePullPolicy": "IfNotPresent",
            "command": ["sleep", "3600"],
            "args": []
        }]}}}
    })
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["nginx", "-g", "daemon on;"],
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/args",
                "value": ["-g", "daemon on;"],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g285_busybox_echo_daemon",
    "difficulty": "hard",
    "summary": 'image is busybox sleep, command is also echo, and args daemonize nginx',
    "inject": inject_hard_g285_busybox_echo_daemon,
    "set": "gym",
}
