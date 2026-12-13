"""Gym train fault: hard_g388_clusterip_grpc_app_cm."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE, SERVICE

def inject_hard_g388_clusterip_grpc_app_cm() -> None:
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "grpc": {"port": 80},
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "timeoutSeconds": 1,
                },
            }
        ]
    )
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "hard_g388_clusterip_grpc_app_cm",
    "difficulty": "hard",
    "summary": 'ClusterIP Service, gRPC readiness, and deleted app-config',
    "inject": inject_hard_g388_clusterip_grpc_app_cm,
    "set": "gym",
}
