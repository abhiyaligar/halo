"""Gym train fault: hard_g291_deadline_hugepages_ephemeral."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_hard_g291_deadline_hugepages_ephemeral() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {
                    "cpu": "50m",
                    "memory": "64Mi",
                    "hugepages-2Mi": "128Mi",
                    "ephemeral-storage": "10Ti",
                },
                "limits": {
                    "cpu": "200m",
                    "memory": "128Mi",
                    "hugepages-2Mi": "128Mi",
                    "ephemeral-storage": "10Ti",
                },
            },
        }]}}}
    })

SCENARIO = {
    "id": "hard_g291_deadline_hugepages_ephemeral",
    "difficulty": "hard",
    "summary": "hugepages-2Mi request plus 10Ti ephemeral-storage makes pod unschedulable",
    "inject": inject_hard_g291_deadline_hugepages_ephemeral,
    "set": "gym",
}
