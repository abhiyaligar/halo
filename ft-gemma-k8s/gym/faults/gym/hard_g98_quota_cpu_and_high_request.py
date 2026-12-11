"""Gym train fault: hard_g98_quota_cpu_and_high_request."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g98_quota_cpu_and_high_request() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "8"
    requests.cpu: "50m"
    requests.memory: 2Gi
    limits.cpu: "100m"
    limits.memory: 4Gi
    persistentvolumeclaims: "4"
    services: "6"
""")
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "100m", "memory": "64Mi"},
                "limits": {"cpu": "100m", "memory": "128Mi"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "hard_g98_quota_cpu_and_high_request",
    "difficulty": "hard",
    "summary": 'Quota cpu 50m + web request 100m → Pending forbidden',
    "inject": inject_hard_g98_quota_cpu_and_high_request,
    "set": "gym"
}
