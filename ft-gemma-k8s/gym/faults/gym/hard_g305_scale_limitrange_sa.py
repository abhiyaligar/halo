"""Gym train fault: hard_g305_scale_limitrange_sa."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE, SERVICE_ACCOUNT

def inject_hard_g305_scale_limitrange_sa() -> None:
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")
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
    kubectl("delete", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "--wait=true")
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": True,
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "hard_g305_scale_limitrange_sa",
    "difficulty": "hard",
    "summary": 'scaled to 0, LimitRange min cpu is 2, and the ServiceAccount is deleted',
    "inject": inject_hard_g305_scale_limitrange_sa,
    "set": "gym",
}
