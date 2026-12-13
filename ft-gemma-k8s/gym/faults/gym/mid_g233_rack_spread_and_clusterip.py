"""Gym train fault: mid_g233_rack_spread_and_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g233_rack_spread_and_clusterip() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/topologySpreadConstraints",
                "value": [{
                    "maxSkew": 1,
                    "minDomains": 8,
                    "topologyKey": "halo.dev/rack",
                    "whenUnsatisfiable": "DoNotSchedule",
                    "labelSelector": {"matchLabels": {"app": "web-api"}},
                    "matchLabelKeys": ["pod-template-hash"],
                }],
            }
        ]
    )
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "mid_g233_rack_spread_and_clusterip",
    "difficulty": "mid",
    "summary": 'rack spread cannot schedule and the Service loses its nodePort',
    "inject": inject_mid_g233_rack_spread_and_clusterip,
    "set": "gym",
}
