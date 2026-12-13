"""Gym train fault: hard_g353_pdb_quota_mem_sidecar."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_hard_g353_pdb_quota_mem_sidecar() -> None:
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
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/command",
                "value": ["sh", "-c", "blob=z; while true; do blob=$blob$blob; done"],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/resources",
                "value": {
                    "requests": {"cpu": "10m", "memory": "8Mi"},
                    "limits": {"cpu": "50m", "memory": "8Mi"},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g353_pdb_quota_mem_sidecar",
    "difficulty": "hard",
    "summary": 'PDB stalls the roll, memory quota is tight, and the sidecar memory-bombs',
    "inject": inject_hard_g353_pdb_quota_mem_sidecar,
    "set": "gym",
}
