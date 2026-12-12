"""Eval fault: insane_04_split_brain_services."""
from __future__ import annotations

import json

from faults.utils.constants import BUSYBOX, NAMESPACE, NODE_PORT, SERVICE, SERVICE_CANARY
from faults.utils.k8s import kubectl, patch_deployment, patch_service


def inject_insane_04_split_brain_services() -> None:
    # Keep Deployment matchLabels (immutable). Drift primary Service off the pods;
    # canary selecting a non-existent app is the red herring.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/healthz", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                },
                            },
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 3600"],
                            },
                        ]
                    }
                }
            }
        }
    )
    kubectl(
        "patch",
        "svc",
        SERVICE,
        "-n",
        NAMESPACE,
        "--type",
        "json",
        "-p",
        json.dumps(
            [
                {
                    "op": "replace",
                    "path": "/spec/selector",
                    "value": {"app": "web-api", "track": "stable"},
                },
                {
                    "op": "replace",
                    "path": "/spec/ports",
                    "value": [
                        {
                            "name": "http",
                            "port": 80,
                            "targetPort": "http",
                            "nodePort": NODE_PORT,
                        }
                    ],
                },
            ]
        ),
    )
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api-next"}}})


SCENARIO = {
    "id": "insane_04_split_brain_services",
    "difficulty": "insane",
    "summary": "Primary Service requires track=stable; misleading canary Service",
    "inject": inject_insane_04_split_brain_services,
    "set": "eval",
}
