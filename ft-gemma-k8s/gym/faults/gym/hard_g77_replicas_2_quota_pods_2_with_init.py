"""Gym train fault: hard_g77_replicas_2_quota_pods_2_with_init."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g77_replicas_2_quota_pods_2_with_init() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "2"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    persistentvolumeclaims: "4"
    services: "6"
""")
    patch_deployment({"spec": {"replicas": 2}}, recreate=False)

SCENARIO = {
    "id": "hard_g77_replicas_2_quota_pods_2_with_init",
    "difficulty": "hard",
    "summary": 'replicas 2 under pods quota 2 including system pressure → pending',
    "inject": inject_hard_g77_replicas_2_quota_pods_2_with_init,
    "set": "gym"
}
