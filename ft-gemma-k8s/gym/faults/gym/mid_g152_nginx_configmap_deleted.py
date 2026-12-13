"""Gym train fault: mid_g152_nginx_configmap_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g152_nginx_configmap_deleted() -> None:
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "mid_g152_nginx_configmap_deleted",
    "difficulty": "mid",
    "summary": 'nginx-config ConfigMap is deleted and the deployment is rolled',
    "inject": inject_mid_g152_nginx_configmap_deleted,
    "set": "gym",
}
