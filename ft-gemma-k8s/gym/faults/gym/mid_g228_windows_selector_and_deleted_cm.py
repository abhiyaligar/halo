"""Gym train fault: mid_g228_windows_selector_and_deleted_cm."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g228_windows_selector_and_deleted_cm() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "mid_g228_windows_selector_and_deleted_cm",
    "difficulty": "mid",
    "summary": 'windows/s390x selector cannot schedule and nginx-config is deleted',
    "inject": inject_mid_g228_windows_selector_and_deleted_cm,
    "set": "gym",
}
