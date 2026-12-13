"""Gym train fault: hard_g307_args_test_daemon_busybox."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment
from faults.utils.constants import BUSYBOX

def inject_hard_g307_args_test_daemon_busybox() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-t", "-c", "/etc/nginx/conf.d/default.conf"],
                    "workingDir": "/tmp",
                    "imagePullPolicy": "IfNotPresent"
                }]
            }}}
        }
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

SCENARIO = {
    "id": "hard_g307_args_test_daemon_busybox",
    "difficulty": "hard",
    "summary": 'config test args, daemon on, and busybox image cannot serve',
    "inject": inject_hard_g307_args_test_daemon_busybox,
    "set": "gym",
}
