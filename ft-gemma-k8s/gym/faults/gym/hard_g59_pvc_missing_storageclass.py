"""Gym train fault: hard_g59_pvc_missing_storageclass."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g59_pvc_missing_storageclass() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: web-data
  namespace: {NAMESPACE}
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: not-a-real-storage-class
  resources:
    requests:
      storage: 1Gi
""")
    patch_deployment({
        "spec": {"template": {"spec": {
            "volumes": [
                {"name": "nginx-conf", "configMap": {"name": "nginx-config"}},
                {"name": "shared", "emptyDir": {}},
                {"name": "token", "secret": {"secretName": "app-secret"}},
                {"name": "data", "persistentVolumeClaim": {"claimName": "web-data"}},
            ],
            "containers": [{
                "name": "web",
                "volumeMounts": [
                    {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d", "readOnly": True},
                    {"name": "shared", "mountPath": "/shared"},
                    {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
                    {"name": "data", "mountPath": "/data"},
                ]
            }]
        }}}
    })

SCENARIO = {
    "id": "hard_g59_pvc_missing_storageclass",
    "difficulty": "hard",
    "summary": 'PVC with nonexistent StorageClass → Pending volume',
    "inject": inject_hard_g59_pvc_missing_storageclass,
    "set": "gym"
}
