"""Gym train fault: mid_g197_scale_zero_and_pdb."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_mid_g197_scale_zero_and_pdb() -> None:
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")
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

SCENARIO = {
    "id": "mid_g197_scale_zero_and_pdb",
    "difficulty": "mid",
    "summary": 'replicas are scaled to 0 and a PDB with maxUnavailable 0 is installed',
    "inject": inject_mid_g197_scale_zero_and_pdb,
    "set": "gym",
}
