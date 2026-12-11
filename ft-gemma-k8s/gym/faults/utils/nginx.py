"""nginx ConfigMap helpers."""

from __future__ import annotations

import time

from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment

def nginx_default_conf(*, listen: int = 80) -> str:
    return f"""
server {{
  listen {listen};
  server_name _;
  location / {{
    add_header Content-Type text/plain;
    return 200 'ok';
  }}
  location /healthz {{
    add_header Content-Type text/plain;
    return 200 'ok';
  }}
}}
"""



def replace_nginx_conf(
    *,
    listen: int,
    health_path: str = "/healthz",
    root_ok: bool = True,
    restart: bool = True,
) -> None:
    root_block = (
        "add_header Content-Type text/plain; return 200 'ok';"
        if root_ok
        else "return 500 'broken';"
    )
    conf = f"""
server {{
  listen {listen};
  server_name _;
  location / {{
    {root_block}
  }}
  location {health_path} {{
    add_header Content-Type text/plain;
    return 200 'ok';
  }}
}}
"""
    manifest = f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{chr(10).join('    ' + line if line else '' for line in conf.strip(chr(10)).splitlines())}
"""
    apply_yaml(manifest)
    if restart:
        # Annotation bump + Recreate (via patch_deployment) so a listen/root
        # break cannot leave the previous Ready pod serving forever.
        patch_deployment(
            {
                "spec": {
                    "template": {
                        "metadata": {
                            "annotations": {
                                "halo.fault/nginx-conf": f"listen-{listen}-ok-{int(root_ok)}",
                            }
                        },
                        "spec": {"containers": [{"name": "web"}]},
                    }
                }
            }
        )
        time.sleep(2)


