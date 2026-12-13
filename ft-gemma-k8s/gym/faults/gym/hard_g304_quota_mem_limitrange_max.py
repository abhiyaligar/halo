"""Gym train fault: hard_g304_quota_mem_limitrange_max."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g304_quota_mem_limitrange_max() -> None:
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})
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
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "command": ["sh", "-c", "blob=x; while true; do blob=$blob$blob; done"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "8Mi"},
                        "limits": {"cpu": "50m", "memory": "8Mi"}
                    }
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g304_quota_mem_limitrange_max",
    "difficulty": "hard",
    "summary": 'memory quota is 32Mi and LimitRange max memory is 16Mi',
    "inject": inject_hard_g304_quota_mem_limitrange_max,
    "set": "gym",
}
