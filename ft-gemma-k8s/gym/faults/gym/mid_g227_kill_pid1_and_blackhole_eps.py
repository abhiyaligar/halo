"""Gym train fault: mid_g227_kill_pid1_and_blackhole_eps."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g227_kill_pid1_and_blackhole_eps() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "shareProcessNamespace": True,
                "containers": [{
                    "name": "sidecar",
                    "command": ["sh", "-c", "sleep 4; kill -TERM 1; sleep 3600"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"}
                    }
                }]
            }}}
        }
    )
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )
    apply_yaml(f"""
apiVersion: v1
kind: Endpoints
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
subsets:
  - addresses:
      - ip: 203.0.113.10
    ports:
      - name: http
        port: 80
        protocol: TCP
""")

SCENARIO = {
    "id": "mid_g227_kill_pid1_and_blackhole_eps",
    "difficulty": "mid",
    "summary": 'sidecar kills pid 1 and Endpoints are a blackhole',
    "inject": inject_mid_g227_kill_pid1_and_blackhole_eps,
    "set": "gym",
}
