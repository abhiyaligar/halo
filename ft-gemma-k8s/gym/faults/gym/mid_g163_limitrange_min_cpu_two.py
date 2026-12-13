"""Gym train fault: mid_g163_limitrange_min_cpu_two."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g163_limitrange_min_cpu_two() -> None:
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

SCENARIO = {
    "id": "mid_g163_limitrange_min_cpu_two",
    "difficulty": "mid",
    "summary": 'LimitRange min cpu is 2, above every container request',
    "inject": inject_mid_g163_limitrange_min_cpu_two,
    "set": "gym",
}
