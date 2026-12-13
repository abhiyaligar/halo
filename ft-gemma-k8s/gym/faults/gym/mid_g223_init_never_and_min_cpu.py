"""Gym train fault: mid_g223_init_never_and_min_cpu."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g223_init_never_and_min_cpu() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "image": "nginx:init-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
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

SCENARIO = {
    "id": "mid_g223_init_never_and_min_cpu",
    "difficulty": "mid",
    "summary": 'init image is Never-pull and LimitRange min cpu is 2',
    "inject": inject_mid_g223_init_never_and_min_cpu,
    "set": "gym",
}
