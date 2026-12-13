"""Gym train fault: hard_g367_sidecar_probe_min_cpu_include."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g367_sidecar_probe_min_cpu_include() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/livenessProbe",
                "value": {"exec": {"command": ["false"]}, "periodSeconds": 2, "failureThreshold": 1, "timeoutSeconds": 1},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/startupProbe",
                "value": {"tcpSocket": {"port": 1}, "failureThreshold": 1, "periodSeconds": 1},
            }
        ]
    )
    doc = [
        "apiVersion: v1",
        "kind: LimitRange",
        "metadata:",
        "  name: cpu-floor",
        f"  namespace: {NAMESPACE}",
        "spec:",
        "  limits:",
        "    - type: Container",
        "      min:",
        '        cpu: "2"',
        "        memory: 16Mi",
    ]
    apply_yaml("\n".join(doc))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/limitrange": "min-cpu"}}}}})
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

SCENARIO = {
    "id": "hard_g367_sidecar_probe_min_cpu_include",
    "difficulty": "hard",
    "summary": 'failing sidecar probes, LimitRange min cpu, and missing include',
    "inject": inject_hard_g367_sidecar_probe_min_cpu_include,
    "set": "gym",
}
