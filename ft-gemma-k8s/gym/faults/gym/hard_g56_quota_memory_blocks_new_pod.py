"""Gym train fault: hard_g56_quota_memory_blocks_new_pod."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g56_quota_memory_blocks_new_pod() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "8"
    requests.cpu: "2"
    requests.memory: 90Mi
    limits.cpu: "4"
    limits.memory: 120Mi
    persistentvolumeclaims: "4"
    services: "6"
""")
    patch_deployment({
        "spec": {"template": {"spec": {
            "initContainers": [{
                "name": "bootstrap",
                "resources": {
                    "requests": {"cpu": "10m", "memory": "16Mi"},
                    "limits": {"cpu": "50m", "memory": "32Mi"}
                }
            }],
            "containers": [
                {"name": "web", "resources": {
                    "requests": {"cpu": "50m", "memory": "80Mi"},
                    "limits": {"cpu": "200m", "memory": "100Mi"}
                }},
                {"name": "sidecar", "resources": {
                    "requests": {"cpu": "10m", "memory": "16Mi"},
                    "limits": {"cpu": "50m", "memory": "32Mi"}
                }},
            ]
        }}}
    })

SCENARIO = {
    "id": "hard_g56_quota_memory_blocks_new_pod",
    "difficulty": "hard",
    "summary": 'Quota memory too small for replacement pod under Recreate',
    "inject": inject_hard_g56_quota_memory_blocks_new_pod,
    "set": "gym"
}
