"""Gym train fault: mid_g47_deploy_paused."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment


def inject_mid_g47_deploy_paused() -> None:
    # Scale to zero then pause so no healthy pod remains (pause alone leaves old Ready pod).
    patch_deployment(
        {
            "spec": {
                "replicas": 0,
                "paused": True,
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "image": "nginx:paused-bad-tag",
                                "imagePullPolicy": "Always"
                            }
                        ]
                    }
                }
            }
        },
        recreate=False,
    )


SCENARIO = {
    "id": "mid_g47_deploy_paused",
    "difficulty": "mid",
    "summary": "replicas=0 and Deployment paused with bad image template",
    "inject": inject_mid_g47_deploy_paused,
    "set": "gym"
}
