"""Gym train fault: mid_g231_notin_linux_and_header."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g231_notin_linux_and_header() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                    "nodeSelectorTerms": [{
                        "matchExpressions": [{
                            "key": "kubernetes.io/os",
                            "operator": "NotIn",
                            "values": ["linux"]
                        }],
                        "matchFields": [{
                            "key": "metadata.name",
                            "operator": "NotIn",
                            "values": ["kubelet-placeholder"]
                        }]
                    }]
                }}},
                "containers": [{"name": "web"}]
            }}}
        }
    )
    conf = """
server {
  listen 80;
  location /healthz {
    if ($http_x_halo_probe != "1") { return 500; }
    return 200 'ok';
  }
  location / { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge",
        "-p", json.dumps({"data": {"default.conf": conf}}),
        "--field-manager", "halo-fault",
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "require-header"}}}}})

SCENARIO = {
    "id": "mid_g231_notin_linux_and_header",
    "difficulty": "mid",
    "summary": 'affinity excludes linux and /healthz requires a header the probe does not send',
    "inject": inject_mid_g231_notin_linux_and_header,
    "set": "gym",
}
