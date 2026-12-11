"""Gym train fault: hard_g86_resourcequota_services_zero."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_service
from faults.utils.constants import NAMESPACE, SERVICE, NODE_PORT

def inject_hard_g86_resourcequota_services_zero() -> None:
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
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    persistentvolumeclaims: "4"
    services: "2"
""")
    patch_service(SERVICE, {"spec": {"selector": {"app": "none"}, "ports": [{
        "name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g86_resourcequota_services_zero",
    "difficulty": "hard",
    "summary": 'Cannot recreate services if deleted — tighten services quota then break svc',
    "inject": inject_hard_g86_resourcequota_services_zero,
    "set": "gym"
}
