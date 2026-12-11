"""Gym train fault: hard_g89_pvc_pending_and_probe."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g89_pvc_pending_and_probe() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: logs-pvc
  namespace: {NAMESPACE}
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: manual-missing
  resources:
    requests:
      storage: 2Gi
""")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/volumes/-",
         "value": {"name": "logs", "persistentVolumeClaim": {"claimName": "logs-pvc"}}},
        {"op": "add", "path": "/spec/template/spec/containers/0/volumeMounts/-",
         "value": {"name": "logs", "mountPath": "/var/log/nginx"}},
    ])

SCENARIO = {
    "id": "hard_g89_pvc_pending_and_probe",
    "difficulty": "hard",
    "summary": 'PVC Pending mount + readiness still configured',
    "inject": inject_hard_g89_pvc_pending_and_probe,
    "set": "gym"
}
