"""Gym train fault: hard_g340_pvc_paused_metrics."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_hard_g340_pvc_paused_metrics() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "data", "persistentVolumeClaim": {"claimName": "web-data-missing", "readOnly": False}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            }
        ]
    )
    patch_deployment(
        {
            "spec": {
                "replicas": 0,
                "paused": True,
                "progressDeadlineSeconds": 30,
                "template": {
                    "spec": {
                        "containers": [{
                            "name": "web",
                            "image": "nginx:paused-extra-missing",
                            "imagePullPolicy": "Always",
                        }]
                    }
                },
            }
        },
        recreate=False,
    )
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g340_pvc_paused_metrics",
    "difficulty": "hard",
    "summary": 'missing PVC, paused bad image, and metrics targetPort',
    "inject": inject_hard_g340_pvc_paused_metrics,
    "set": "gym",
}
