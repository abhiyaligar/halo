"""Gym train fault: hard_g321_quota_cpu_limitrange_min."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g321_quota_cpu_limitrange_min() -> None:
    apply_yaml(
        "apiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: prod-quota\n  namespace: "
        + NAMESPACE
        + "\nspec:\n  hard:\n    requests.cpu: 20m\n    limits.cpu: 50m\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "40m", "memory": "64Mi"},
                "limits": {"cpu": "40m", "memory": "128Mi"},
            },
        }]}}}
    })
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
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g321_quota_cpu_limitrange_min",
    "difficulty": "hard",
    "summary": 'CPU quota is 20m and LimitRange min cpu is 2, so admission fails twice',
    "inject": inject_hard_g321_quota_cpu_limitrange_min,
    "set": "gym",
}
