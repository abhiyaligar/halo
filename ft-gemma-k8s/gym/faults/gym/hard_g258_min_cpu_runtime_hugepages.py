"""Gym train fault: hard_g258_min_cpu_runtime_hugepages."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g258_min_cpu_runtime_hugepages() -> None:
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
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "50m", "memory": "64Mi", "hugepages-2Mi": "64Mi"},
                    "limits": {"cpu": "200m", "memory": "128Mi", "hugepages-2Mi": "64Mi"},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g258_min_cpu_runtime_hugepages",
    "difficulty": "hard",
    "summary": 'LimitRange min cpu is 2, RuntimeClass is missing, and hugepages are requested',
    "inject": inject_hard_g258_min_cpu_runtime_hugepages,
    "set": "gym",
}
