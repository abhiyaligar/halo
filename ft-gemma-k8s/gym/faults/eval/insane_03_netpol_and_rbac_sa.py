"""Eval fault: insane_03_netpol_and_rbac_sa."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment
from faults.eval.hard_02_network_policy_deny import inject_hard_02_network_policy_deny

def inject_insane_03_netpol_and_rbac_sa() -> None:
    inject_hard_02_network_policy_deny()
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "serviceAccountName": "broken-sa",
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "insane_03_netpol_and_rbac_sa",
    "difficulty": "insane",
    "summary": "Deny-all NetworkPolicy plus missing ServiceAccount",
    "inject": inject_insane_03_netpol_and_rbac_sa,
    "set": "eval",
}

