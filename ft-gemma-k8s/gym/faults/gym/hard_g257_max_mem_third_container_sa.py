"""Gym train fault: hard_g257_max_mem_third_container_sa."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE_ACCOUNT

def inject_hard_g257_max_mem_third_container_sa() -> None:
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
    kubectl("delete", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "--wait=true")
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": True,
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "hard_g257_max_mem_third_container_sa",
    "difficulty": "hard",
    "summary": 'LimitRange max memory is 16Mi, a third container is added, and web-sa is deleted',
    "inject": inject_hard_g257_max_mem_third_container_sa,
    "set": "gym",
}
