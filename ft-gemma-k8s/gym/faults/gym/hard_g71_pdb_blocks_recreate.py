"""Gym train fault: hard_g71_pdb_blocks_recreate."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE, DEPLOYMENT

def inject_hard_g71_pdb_blocks_recreate() -> None:
    apply_yaml(f"""
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: {NAMESPACE}
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: {DEPLOYMENT}
""")
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "nginx:pdb-bad",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "hard_g71_pdb_blocks_recreate",
    "difficulty": "hard",
    "summary": 'PDB minAvailable 1 with Recreate strategy can stall — use maxUnavailable 0 + bad image',
    "inject": inject_hard_g71_pdb_blocks_recreate,
    "set": "gym"
}
