"""Gym train fault: hard_g91_headless_like_clusterip_none."""
from __future__ import annotations
from faults.utils.k8s import kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g91_headless_like_clusterip_none() -> None:
    # Recreate service as ClusterIP without NodePort
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, check=False)
    from faults.utils.k8s import apply_yaml
    apply_yaml(f"""
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
spec:
  type: ClusterIP
  selector:
    app: web-api
  ports:
    - name: http
      port: 80
      targetPort: http
""")

SCENARIO = {
    "id": "hard_g91_headless_like_clusterip_none",
    "difficulty": "hard",
    "summary": 'Service clusterIP None breaks NodePort verifier path',
    "inject": inject_hard_g91_headless_like_clusterip_none,
    "set": "gym"
}
