"""Gym train fault: mid_g182_daemon_on_and_selector_removed."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g182_daemon_on_and_selector_removed() -> None:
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
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )

SCENARIO = {
    "id": "mid_g182_daemon_on_and_selector_removed",
    "difficulty": "mid",
    "summary": 'nginx daemonizes and the Service selector is removed',
    "inject": inject_mid_g182_daemon_on_and_selector_removed,
    "set": "gym",
}
