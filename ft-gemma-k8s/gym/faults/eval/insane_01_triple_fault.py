"""Eval fault: insane_01_triple_fault."""
from __future__ import annotations
import time
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE
from faults.eval.easy_01_image_pull import inject_easy_01_image_pull

def inject_insane_01_triple_fault() -> None:
    inject_easy_01_image_pull()
    time.sleep(1)
    # Re-apply baseline image break already done; layer service + probe via direct patches on broken deploy.
    patch_service(SERVICE, {"spec": {"selector": {"app": "ghost"}}})
    # Probe on whatever comes up later if image fixed first.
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
                                "readinessProbe": {
                                    "httpGet": {"path": "/nope", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "insane_01_triple_fault",
    "difficulty": "insane",
    "summary": "Bad image + wrong Service selector + bad readiness probe",
    "inject": inject_insane_01_triple_fault,
    "set": "eval",
}

