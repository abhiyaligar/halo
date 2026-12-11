"""Eval fault: easy_01_image_pull."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_easy_01_image_pull() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "image": "nginx:this-tag-does-not-exist-404",
                                "imagePullPolicy": "Always",
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "easy_01_image_pull",
    "difficulty": "easy",
    "summary": "Bad image tag causes ImagePullBackOff",
    "inject": inject_easy_01_image_pull,
    "set": "eval",
}

