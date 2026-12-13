"""Gym train fault: mid_g154_app_secret_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_mid_g154_app_secret_deleted() -> None:
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "mid_g154_app_secret_deleted",
    "difficulty": "mid",
    "summary": 'app-secret is deleted and the pod template is annotated to roll',
    "inject": inject_mid_g154_app_secret_deleted,
    "set": "gym",
}
