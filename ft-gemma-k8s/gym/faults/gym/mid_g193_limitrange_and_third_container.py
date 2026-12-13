"""Gym train fault: mid_g193_limitrange_and_third_container."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g193_limitrange_and_third_container() -> None:
    import textwrap
    apply_yaml(textwrap.dedent(f"""
        apiVersion: v1
        kind: LimitRange
        metadata:
          name: mem-ceiling
          namespace: {NAMESPACE}
        spec:
          limits:
            - type: Container
              max:
                memory: 16Mi
                cpu: "1"
    """))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/limitrange": "max-mem"}}}}})
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/-",
                "value": {
                    "name": "metrics",
                    "image": "nginx:1.25-alpine",
                    "command": ["sh", "-c", "exit 4"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"},
                    },
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g193_limitrange_and_third_container",
    "difficulty": "mid",
    "summary": 'LimitRange max memory is 16Mi and a third container is added',
    "inject": inject_mid_g193_limitrange_and_third_container,
    "set": "gym",
}
