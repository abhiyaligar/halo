"""Cascading fault: insane_36_probe_cpu_throttle_grace_storm."""
from __future__ import annotations

from faults.utils.constants import IMAGE, NODE_PORT, SERVICE
from faults.utils.k8s import json_patch_deployment, patch_deployment, patch_service


def inject_insane_36_probe_cpu_throttle_grace_storm() -> None:
    # 2m CPU limit throttles startup loop past tight startup/liveness probes (1s grace),
    # masking /health readiness mismatch and Service targetPort 8080.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": IMAGE,
                                "command": ["sh", "-c", "sleep 2 && echo ok > /shared/ready"],
                            }
                        ],
                        "containers": [{"name": "web"}],
                    }
                }
            }
        },
        recreate=False,
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/terminationGracePeriodSeconds",
                "value": 1,
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": [
                    "/bin/sh",
                    "-c",
                    "i=0; while [ $i -lt 40000 ]; do i=$((i+1)); done; exec nginx -g 'daemon off;'",
                ],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "2m", "memory": "32Mi"},
                    "limits": {"cpu": "2m", "memory": "64Mi"},
                },
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": "http"},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "failureThreshold": 2,
                },
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": "http"},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "failureThreshold": 1,
                },
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "httpGet": {"path": "/health", "port": "http"},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                },
            },
        ]
    )
    patch_service(
        SERVICE,
        {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT}]}},
    )


SCENARIO = {
    "id": "insane_36_probe_cpu_throttle_grace_storm",
    "difficulty": "insane",
    "summary": "2m CPU CFS throttle + 2s startup/liveness kill loop masks /health probe and Service targetPort 8080",
    "inject": inject_insane_36_probe_cpu_throttle_grace_storm,
    "set": "cascading",
}
