"""Eval fault: mid_08_bad_secret_key."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment
from faults.utils.constants import SECRET_APP

def inject_mid_08_bad_secret_key() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "env": [
                                    {
                                        "name": "APP_TOKEN",
                                        "valueFrom": {
                                            "secretKeyRef": {
                                                "name": SECRET_APP,
                                                "key": "WRONG_KEY",
                                            }
                                        },
                                    }
                                ],
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_08_bad_secret_key",
    "difficulty": "mid",
    "summary": "secretKeyRef points at a missing key",
    "inject": inject_mid_08_bad_secret_key,
    "set": "eval",
}

