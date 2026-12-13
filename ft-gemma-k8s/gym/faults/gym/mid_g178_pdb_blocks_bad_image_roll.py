"""Gym train fault: mid_g178_pdb_blocks_bad_image_roll."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_mid_g178_pdb_blocks_bad_image_roll() -> None:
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
""")
    patch_deployment(
        {
            "spec": {
                "replicas": 0,
                "paused": True,
                "template": {
                    "spec": {
                        "containers": [{
                            "name": "web",
                            "image": "nginx:pdb-wave-missing",
                            "imagePullPolicy": "Always",
                        }]
                    }
                },
            }
        },
        recreate=False,
    )

SCENARIO = {
    "id": "mid_g178_pdb_blocks_bad_image_roll",
    "difficulty": "mid",
    "summary": "PDB maxUnavailable 0 plus replicas=0 paused bad-image template leaves no Ready pod",
    "inject": inject_mid_g178_pdb_blocks_bad_image_roll,
    "set": "gym",
}
