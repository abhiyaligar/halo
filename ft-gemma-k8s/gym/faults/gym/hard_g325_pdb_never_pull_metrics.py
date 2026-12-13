"""Gym train fault: hard_g325_pdb_never_pull_metrics."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g325_pdb_never_pull_metrics() -> None:
    apply_yaml(f"""
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: {NAMESPACE}
spec:
  maxUnavailable: 0
  selector:
    matchLabels:
      app: {DEPLOYMENT}
  unhealthyPodEvictionPolicy: AlwaysAllow
""")
    patch_deployment({
        "spec": {
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "template": {"spec": {"containers": [{
                "name": "web",
                "image": "nginx:pdb-wave-missing",
                "imagePullPolicy": "Always",
            }]}},
        }
    }, recreate=False)
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "image": "nginx:1.25-alpine-not-present-locally",
                    "imagePullPolicy": "Never"
                }]
            }}}
        }
    )
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g325_pdb_never_pull_metrics",
    "difficulty": "hard",
    "summary": 'PDB stalls rollout of a Never-pull image while the Service targets metrics',
    "inject": inject_hard_g325_pdb_never_pull_metrics,
    "set": "gym",
}
