"""Gym train fault: mid_g155_serviceaccount_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE_ACCOUNT

def inject_mid_g155_serviceaccount_deleted() -> None:
    kubectl("delete", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "--wait=true")
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": True,
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "mid_g155_serviceaccount_deleted",
    "difficulty": "mid",
    "summary": 'web-sa is deleted while automountServiceAccountToken stays true',
    "inject": inject_mid_g155_serviceaccount_deleted,
    "set": "gym",
}
