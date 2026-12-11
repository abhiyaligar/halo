"""Eval fault: insane_04_split_brain_services."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY, BUSYBOX

def inject_insane_04_split_brain_services() -> None:
    # Template labels drift + primary Service selects old labels; canary is a red herring.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"labels": {"app": "web-api-next", "tier": "api"}},
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/healthz", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                },
                            },
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 3600"],
                            },
                        ]
                    },
                }
            }
        }
    )
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "track": "stable"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api-next"}}})

SCENARIO = {
    "id": "insane_04_split_brain_services",
    "difficulty": "insane",
    "summary": "Label drift with misleading canary Service",
    "inject": inject_insane_04_split_brain_services,
    "set": "eval",
}

