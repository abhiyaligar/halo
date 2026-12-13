"""Gym train fault: hard_g378_test_args_pvc_quota_user."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g378_test_args_pvc_quota_user() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-t", "-c", "/etc/nginx/conf.d/default.conf"],
                    "workingDir": "/tmp",
                    "imagePullPolicy": "IfNotPresent"
                }]
            }}}
        }
    )
    raw = f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    persistentvolumeclaims: "0"
"""
    apply_yaml(raw)
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/volumes/-", "value": {
            "name": "blocked-data",
            "persistentVolumeClaim": {"claimName": "needs-a-pvc"},
        }},
        {"op": "add", "path": "/spec/template/spec/containers/0/volumeMounts/-", "value": {
            "name": "blocked-data", "mountPath": "/var/blocked",
        }},
    ])
    conf = """
server {
  listen 80;
  user nobody;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    blob = conf.replace("nobody", "nobody")
    apply_yaml("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: %s\n  namespace: %s\ndata:\n  default.conf: |\n%s\n" % (
        CONFIGMAP_NGINX,
        NAMESPACE,
        "\n".join("    " + ln for ln in blob.splitlines()),
    ))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "user-directive"}}}}})

SCENARIO = {
    "id": "hard_g378_test_args_pvc_quota_user",
    "difficulty": "hard",
    "summary": 'nginx -t, PVC quota 0, and illegal user directive',
    "inject": inject_hard_g378_test_args_pvc_quota_user,
    "set": "gym",
}
