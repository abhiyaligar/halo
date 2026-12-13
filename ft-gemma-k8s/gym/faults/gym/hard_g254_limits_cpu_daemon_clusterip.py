"""Gym train fault: hard_g254_limits_cpu_daemon_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g254_limits_cpu_daemon_clusterip() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    limits.cpu: "100m"
    requests.cpu: "100m"
""")
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/quota": "limits-cpu"}},
    ])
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
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "hard_g254_limits_cpu_daemon_clusterip",
    "difficulty": "hard",
    "summary": 'CPU limit quota is below web, nginx daemonizes, and the Service loses NodePort',
    "inject": inject_hard_g254_limits_cpu_daemon_clusterip,
    "set": "gym",
}
