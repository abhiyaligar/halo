"""Gym train fault: mid_g236_ephemeral_and_externalname."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g236_ephemeral_and_externalname() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi", "ephemeral-storage": "10Ti"},
                        "limits": {"cpu": "50m", "memory": "32Mi", "ephemeral-storage": "10Ti"}
                    }
                }]
            }}}
        }
    )
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true")
    apply_yaml(f"""
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
spec:
  type: ExternalName
  externalName: blackhole.invalid
""")

SCENARIO = {
    "id": "mid_g236_ephemeral_and_externalname",
    "difficulty": "mid",
    "summary": '10Ti ephemeral-storage is requested and the Service becomes ExternalName',
    "inject": inject_mid_g236_ephemeral_and_externalname,
    "set": "gym",
}
