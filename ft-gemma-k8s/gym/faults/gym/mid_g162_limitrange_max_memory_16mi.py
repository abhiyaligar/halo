"""Gym train fault: mid_g162_limitrange_max_memory_16mi."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g162_limitrange_max_memory_16mi() -> None:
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

SCENARIO = {
    "id": "mid_g162_limitrange_max_memory_16mi",
    "difficulty": "mid",
    "summary": 'LimitRange max memory is 16Mi, below the web container limit, then the pod rolls',
    "inject": inject_mid_g162_limitrange_max_memory_16mi,
    "set": "gym",
}
