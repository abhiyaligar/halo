"""Eval fault: hard_07_pvc_pending."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, apply_yaml
from faults.utils.constants import NAMESPACE, SECRET_APP, CONFIGMAP_NGINX

def inject_hard_07_pvc_pending() -> None:
    apply_yaml(
        f"""
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: web-data
  namespace: {NAMESPACE}
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: halo-nonexistent-storage
  resources:
    requests:
      storage: 1Gi
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "volumeMounts": [
                                    {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d", "readOnly": True},
                                    {"name": "shared", "mountPath": "/shared"},
                                    {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
                                    {"name": "data", "mountPath": "/data"},
                                ],
                            }
                        ],
                        "volumes": [
                            {"name": "nginx-conf", "configMap": {"name": CONFIGMAP_NGINX}},
                            {"name": "shared", "emptyDir": {}},
                            {"name": "token", "secret": {"secretName": SECRET_APP}},
                            {"name": "data", "persistentVolumeClaim": {"claimName": "web-data"}},
                        ],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "hard_07_pvc_pending",
    "difficulty": "hard",
    "summary": "Pod mounts PVC with non-existent StorageClass",
    "inject": inject_hard_07_pvc_pending,
    "set": "eval",
}

