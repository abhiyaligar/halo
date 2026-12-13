"""Gym train fault: mid_g134_projected_token_key_missing."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g134_projected_token_key_missing() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/2",
                "value": {
                    "name": "token",
                    "projected": {"sources": [
                        {"secret": {"name": "app-secret", "items": [{"key": "NO_SUCH_TOKEN", "path": "token"}]}},
                        {"configMap": {"name": "app-config", "items": [{"key": "WELCOME", "path": "welcome"}]}},
                    ]},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g134_projected_token_key_missing",
    "difficulty": "mid",
    "summary": 'token volume becomes a projected secret item NO_SUCH_TOKEN',
    "inject": inject_mid_g134_projected_token_key_missing,
    "set": "gym",
}
