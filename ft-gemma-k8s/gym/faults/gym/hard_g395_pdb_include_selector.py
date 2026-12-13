"""Gym train fault: hard_g395_pdb_include_selector."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, DEPLOYMENT, NAMESPACE, SERVICE

def inject_hard_g395_pdb_include_selector() -> None:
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
    conf = """
server {
  listen 80;
  include /etc/nginx/snippets/halo-missing.conf;
  location /healthz { return 200 'ok'; }
}
"""
    patch = {"data": {"default.conf": conf, "unused.conf": "# pad"}}
    kubectl("patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge", "-p", json.dumps(patch))
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/nginx": "include-missing"}},
    ])
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )

SCENARIO = {
    "id": "hard_g395_pdb_include_selector",
    "difficulty": "hard",
    "summary": 'PDB-stalled bad image, missing include, and selector removed',
    "inject": inject_hard_g395_pdb_include_selector,
    "set": "gym",
}
