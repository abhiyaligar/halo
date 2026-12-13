"""Gym train fault: mid_g229_priority_and_deleted_sa."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE_ACCOUNT

def inject_mid_g229_priority_and_deleted_sa() -> None:
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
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
    "id": "mid_g229_priority_and_deleted_sa",
    "difficulty": "mid",
    "summary": 'missing priority and runtime classes are set and the ServiceAccount is removed',
    "inject": inject_mid_g229_priority_and_deleted_sa,
    "set": "gym",
}
