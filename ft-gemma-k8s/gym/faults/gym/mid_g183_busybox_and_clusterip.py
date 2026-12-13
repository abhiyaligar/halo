"""Gym train fault: mid_g183_busybox_and_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import BUSYBOX, NAMESPACE, SERVICE

def inject_mid_g183_busybox_and_clusterip() -> None:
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
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "mid_g183_busybox_and_clusterip",
    "difficulty": "mid",
    "summary": 'web becomes busybox sleep and the Service is rewritten to ClusterIP',
    "inject": inject_mid_g183_busybox_and_clusterip,
    "set": "gym",
}
