"""Eval fault: hard_09_quota_starvation."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, apply_yaml
from faults.utils.constants import NAMESPACE

def inject_hard_09_quota_starvation() -> None:
    # Shrink quota below one pod's requests (web+sidecar+init ≈ 70m / 96Mi).
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "2"
    requests.cpu: "60m"
    requests.memory: 80Mi
    limits.cpu: "300m"
    limits.memory: 200Mi
    persistentvolumeclaims: "4"
    services: "6"
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/bump": "1"}},
                    "spec": {"containers": [{"name": "web"}]},
                }
            }
        }
    )

SCENARIO = {
    "id": "hard_09_quota_starvation",
    "difficulty": "hard",
    "summary": "ResourceQuota too tight for replacement pods",
    "inject": inject_hard_09_quota_starvation,
    "set": "eval",
}

