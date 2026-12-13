"""Gym train fault: mid_g150_service_replaced_externalname."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g150_service_replaced_externalname() -> None:
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true")
    apply_yaml(f"""
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
spec:
  type: ExternalName
  externalName: blackhole.invalid
""")

SCENARIO = {
    "id": "mid_g150_service_replaced_externalname",
    "difficulty": "mid",
    "summary": 'NodePort Service is replaced by an ExternalName to blackhole.invalid',
    "inject": inject_mid_g150_service_replaced_externalname,
    "set": "gym",
}
