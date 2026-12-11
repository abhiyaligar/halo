"""Gym train fault: mid_g18_sa_typo."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g18_sa_typo() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "serviceAccountName": "web-sa-prod",
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "mid_g18_sa_typo",
    "difficulty": "mid",
    "summary": 'serviceAccountName typo web-sa-prod',
    "inject": inject_mid_g18_sa_typo,
    "set": "gym"
}
