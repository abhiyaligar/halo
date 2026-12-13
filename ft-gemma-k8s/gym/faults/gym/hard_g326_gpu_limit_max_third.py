"""Gym train fault: hard_g326_gpu_limit_max_third."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g326_gpu_limit_max_third() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "resources": {
                        "requests": {"cpu": "50m", "memory": "64Mi", "nvidia.com/gpu": "1"},
                        "limits": {"cpu": "200m", "memory": "128Mi", "nvidia.com/gpu": "1"}
                    }
                }]
            }}}
        }
    )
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
    "id": "hard_g326_gpu_limit_max_third",
    "difficulty": "hard",
    "summary": 'GPU request, LimitRange max memory, and a third exiting container',
    "inject": inject_hard_g326_gpu_limit_max_third,
    "set": "gym",
}
