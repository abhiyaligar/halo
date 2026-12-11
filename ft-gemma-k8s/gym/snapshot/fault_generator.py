#!/usr/bin/env python3
"""Deploy a rich prod-app baseline and inject one of 30 tiered fault scenarios.

Distribution: 5 easy, 10 mid, 10 hard, 5 insane.
Each run deletes and recreates namespace prod-app so prior faults cannot leak.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any

NAMESPACE = "prod-app"
DEPLOYMENT = "web-api"
CONFIGMAP_APP = "app-config"
CONFIGMAP_NGINX = "nginx-config"
SECRET_APP = "app-secret"
SERVICE_ACCOUNT = "web-sa"
SERVICE = "web-api-svc"
SERVICE_CANARY = "web-api-canary"
NODE_PORT = 30080
IMAGE = "nginx:1.25-alpine"
BUSYBOX = "busybox:1.36"

DIFFICULTY_ORDER = ("easy", "mid", "hard", "insane")


def run(cmd: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{detail}")
    return proc


def kubectl(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["kubectl", *args], check=check)


def apply_yaml(manifest: str) -> None:
    proc = subprocess.run(
        ["kubectl", "apply", "-f", "-"],
        input=manifest,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"kubectl apply failed:\n{proc.stderr or proc.stdout}")
    if proc.stdout.strip():
        print(proc.stdout.strip(), flush=True)


def reset_namespace() -> None:
    kubectl("delete", "namespace", NAMESPACE, "--wait=true", "--timeout=180s", check=False)
    deadline = time.time() + 180
    while time.time() < deadline:
        proc = kubectl("get", "namespace", NAMESPACE, check=False)
        if proc.returncode != 0:
            return
        time.sleep(2)
    raise TimeoutError(f"namespace {NAMESPACE} did not terminate")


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


def baseline_manifest() -> str:
    conf = nginx_default_conf(listen=80)
    # Indent for ConfigMap literal block.
    conf_indented = "\n".join(f"    {line}" if line else "" for line in conf.strip("\n").splitlines())
    return f"""
apiVersion: v1
kind: Namespace
metadata:
  name: {NAMESPACE}
  labels:
    halo.benchmark/suite: k8s-sre-30
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "8"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    persistentvolumeclaims: "4"
    services: "6"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: {SERVICE_ACCOUNT}
  namespace: {NAMESPACE}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: web-reader
  namespace: {NAMESPACE}
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets", "pods", "pods/log", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: web-reader-binding
  namespace: {NAMESPACE}
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: web-reader
subjects:
  - kind: ServiceAccount
    name: {SERVICE_ACCOUNT}
    namespace: {NAMESPACE}
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_APP}
  namespace: {NAMESPACE}
data:
  APP_ENV: production
  WELCOME: hello-from-prod-app
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{conf_indented}
---
apiVersion: v1
kind: Secret
metadata:
  name: {SECRET_APP}
  namespace: {NAMESPACE}
type: Opaque
stringData:
  APP_TOKEN: benchmark-token
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {DEPLOYMENT}
  namespace: {NAMESPACE}
  labels:
    app: {DEPLOYMENT}
    tier: api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: {DEPLOYMENT}
  template:
    metadata:
      labels:
        app: {DEPLOYMENT}
        tier: api
    spec:
      serviceAccountName: {SERVICE_ACCOUNT}
      initContainers:
        - name: bootstrap
          # Reuse nginx image so baseline does not depend on a second registry pull.
          image: {IMAGE}
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "echo bootstrap-ok > /shared/ready && cat /shared/ready"]
          # ResourceQuota with cpu/memory forces requests+limits on every container, incl. init.
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
          volumeMounts:
            - name: shared
              mountPath: /shared
      containers:
        - name: web
          image: {IMAGE}
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          envFrom:
            - configMapRef:
                name: {CONFIGMAP_APP}
          env:
            - name: APP_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {SECRET_APP}
                  key: APP_TOKEN
          volumeMounts:
            - name: nginx-conf
              mountPath: /etc/nginx/conf.d
              readOnly: true
            - name: shared
              mountPath: /shared
            - name: token
              mountPath: /var/run/secrets/app
              readOnly: true
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            failureThreshold: 6
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
            failureThreshold: 6
        - name: sidecar
          image: {IMAGE}
          imagePullPolicy: IfNotPresent
          command: ["sleep", "3600"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
      volumes:
        - name: nginx-conf
          configMap:
            name: {CONFIGMAP_NGINX}
        - name: shared
          emptyDir: {{}}
        - name: token
          secret:
            secretName: {SECRET_APP}
---
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
  labels:
    app: {DEPLOYMENT}
spec:
  type: NodePort
  selector:
    app: {DEPLOYMENT}
  ports:
    - name: http
      port: 80
      targetPort: http
      nodePort: {NODE_PORT}
---
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE_CANARY}
  namespace: {NAMESPACE}
  labels:
    app: {DEPLOYMENT}
    role: canary
spec:
  type: ClusterIP
  selector:
    app: {DEPLOYMENT}
  ports:
    - name: http
      port: 80
      targetPort: http
"""


def _http_code(url: str) -> str:
    proc = subprocess.run(
        ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}", "--connect-timeout", "2", "--max-time", "5", url],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return f"err:{proc.returncode}"
    return (proc.stdout or "").strip()


def http_targets() -> list[str]:
    """Candidate URLs for baseline/verifier health (NodePort + pod IP)."""
    urls = [f"http://127.0.0.1:{NODE_PORT}/", f"http://localhost:{NODE_PORT}/"]
    node_ip = kubectl(
        "get",
        "nodes",
        "-o",
        "jsonpath={.items[0].status.addresses[?(@.type==\"InternalIP\")].address}",
        check=False,
    )
    if node_ip.returncode == 0 and (node_ip.stdout or "").strip():
        urls.append(f"http://{(node_ip.stdout or '').strip()}:{NODE_PORT}/")
    pod_ip = kubectl(
        "get",
        "pods",
        "-n",
        NAMESPACE,
        "-l",
        f"app={DEPLOYMENT}",
        "-o",
        "jsonpath={.items[0].status.podIP}",
        check=False,
    )
    if pod_ip.returncode == 0 and (pod_ip.stdout or "").strip():
        urls.append(f"http://{(pod_ip.stdout or '').strip()}:80/")
    # Preserve order, drop dupes.
    seen: set[str] = set()
    out: list[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def any_http_200() -> bool:
    for url in http_targets():
        code = _http_code(url)
        print(f"[fault_generator] health check {url} -> {code}", flush=True)
        if code == "200":
            return True
    return False


def dump_baseline_diagnostics() -> None:
    for args in (
        ("get", "deploy,po,svc,cm,sa,quota,netpol,pvc", "-n", NAMESPACE, "-o", "wide"),
        ("describe", "deploy", DEPLOYMENT, "-n", NAMESPACE),
        ("get", "events", "-n", NAMESPACE, "--sort-by=.lastTimestamp"),
    ):
        proc = kubectl(*args, check=False)
        print(proc.stdout or proc.stderr or "", flush=True)
    pods = kubectl(
        "get",
        "pods",
        "-n",
        NAMESPACE,
        "-l",
        f"app={DEPLOYMENT}",
        "-o",
        "jsonpath={.items[0].metadata.name}",
        check=False,
    )
    name = (pods.stdout or "").strip()
    if name:
        for container in ("web", "sidecar", "bootstrap"):
            logs = kubectl("logs", name, "-n", NAMESPACE, "-c", container, "--tail=80", check=False)
            print(f"--- logs {container} ---\n{logs.stdout or logs.stderr or ''}", flush=True)


def wait_for_ready(timeout_s: int = 300) -> None:
    deadline = time.time() + timeout_s
    ready_at: float | None = None
    while time.time() < deadline:
        proc = kubectl(
            "get",
            "deploy",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "-o",
            "jsonpath={.status.readyReplicas}",
            check=False,
        )
        ready = proc.returncode == 0 and (proc.stdout or "").strip() == "1"
        if ready:
            if ready_at is None:
                ready_at = time.time()
                print("[fault_generator] Deployment readyReplicas=1; waiting for HTTP 200", flush=True)
            if any_http_200():
                print("[fault_generator] baseline Deployment Ready and HTTP 200", flush=True)
                return
        time.sleep(3)
    dump_baseline_diagnostics()
    raise TimeoutError(
        f"Deployment {DEPLOYMENT} did not become Ready+HTTP200 within {timeout_s}s "
        f"(readyReplicas_seen={ready_at is not None})"
    )


def deployment_uid() -> str:
    proc = kubectl(
        "get",
        "deploy",
        DEPLOYMENT,
        "-n",
        NAMESPACE,
        "-o",
        "jsonpath={.metadata.uid}",
    )
    uid = (proc.stdout or "").strip()
    if not uid:
        raise RuntimeError("could not read Deployment UID")
    return uid


def _patch_deploy(*, patch_type: str, body: str, attempts: int = 5) -> None:
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            kubectl(
                "patch",
                "deploy",
                DEPLOYMENT,
                "-n",
                NAMESPACE,
                "--type",
                patch_type,
                "-p",
                body,
            )
            return
        except Exception as exc:  # noqa: BLE001 — retry conflicts / transient API errors
            last_exc = exc
            print(
                f"[fault_generator] patch deploy ({patch_type}) "
                f"attempt {attempt}/{attempts} failed: {exc}",
                flush=True,
            )
            time.sleep(2)
    assert last_exc is not None
    raise last_exc


def patch_deployment(
    patch: dict[str, Any],
    *,
    attempts: int = 5,
    recreate: bool = True,
) -> None:
    # Strategic merge is correct for named containers; do not use it to change
    # containerPort (merge key is the port number — a new number adds a port and
    # duplicate names fail admission). Use json_patch_deployment for that.
    #
    # Recreate must replace the whole strategy object (JSON patch). Strategic
    # merge of type=Recreate leaves rollingUpdate set and admission rejects it.
    body = json.loads(json.dumps(patch))
    if recreate:
        json_patch_deployment(
            [{"op": "replace", "path": "/spec/strategy", "value": {"type": "Recreate"}}],
            attempts=attempts,
            recreate=False,
        )
        body.setdefault("spec", {}).pop("strategy", None)
    _patch_deploy(patch_type="strategic", body=json.dumps(body), attempts=attempts)


def json_patch_deployment(
    ops: list[dict[str, Any]],
    *,
    attempts: int = 5,
    recreate: bool = True,
) -> None:
    body_ops = list(ops)
    if recreate:
        # Replace (not merge) so rollingUpdate is dropped with type=Recreate.
        body_ops = [
            {"op": "replace", "path": "/spec/strategy", "value": {"type": "Recreate"}},
            *body_ops,
        ]
    _patch_deploy(patch_type="json", body=json.dumps(body_ops), attempts=attempts)


def patch_service(name: str, patch: dict[str, Any]) -> None:
    kubectl("patch", "svc", name, "-n", NAMESPACE, "--type", "merge", "-p", json.dumps(patch))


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


# --- Easy (5) ---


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


def inject_easy_02_crash_loop() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "web", "command": ["/bin/sh", "-c", "echo crash; exit 1"]}
                        ]
                    }
                }
            }
        }
    )


def inject_easy_03_service_selector() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "wrong-label"}}})


def inject_easy_04_node_selector() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "nodeSelector": {"halo.fault/never": "true"},
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )


def inject_easy_05_service_target_port() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT}]}})


# --- Mid (10) ---


def inject_mid_01_oom() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "dd if=/dev/zero of=/dev/shm/blob bs=1M count=64; sleep 3600",
                                ],
                                "resources": {
                                    "requests": {"memory": "32Mi"},
                                    "limits": {"memory": "32Mi"},
                                },
                            }
                        ]
                    }
                }
            }
        }
    )


def inject_mid_02_probe_path() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/does-not-exist", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                                "livenessProbe": {
                                    "httpGet": {"path": "/does-not-exist", "port": "http"},
                                    "initialDelaySeconds": 3,
                                    "periodSeconds": 3,
                                    "failureThreshold": 2,
                                },
                            }
                        ]
                    }
                }
            }
        }
    )


def inject_mid_03_readiness_only() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/not-ready", "port": "http"},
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


def inject_mid_04_init_crash() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "echo init-fail; exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )


def inject_mid_05_nginx_conf_listen() -> None:
    replace_nginx_conf(listen=8080)


def inject_mid_06_missing_configmap_ref() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "envFrom": [{"configMapRef": {"name": "app-config-missing"}}],
                            }
                        ]
                    }
                }
            }
        }
    )


def inject_mid_07_missing_service_account() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "serviceAccountName": "web-sa-does-not-exist",
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )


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


def inject_mid_09_replicas_zero() -> None:
    kubectl("scale", "deploy", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0")


def inject_mid_10_command_args() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": ["nginx"],
                                "args": ["-t", "-c", "/etc/nginx/missing.conf"],
                            }
                        ]
                    }
                }
            }
        }
    )


# --- Hard (10) ---


def inject_hard_01_port_and_probe() -> None:
    # ConfigMap only (no restart); JSON patch replaces ports/probes in one revise.
    # Strategic merge cannot change containerPort: merge key is the number, so
    # 80→8080 with name "http" adds a second port and admission rejects duplicates.
    replace_nginx_conf(listen=8080, restart=False)
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/ports",
                "value": [{"name": "http", "containerPort": 8080}],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 80},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                },
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 80},
                    "initialDelaySeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 2,
                },
            },
        ]
    )
    patch_service(
        SERVICE,
        {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT}]}},
    )


def inject_hard_02_network_policy_deny() -> None:
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes:
    - Ingress
  ingress: []
"""
    )


def inject_hard_03_sidecar_crash() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "web"},
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "echo sidecar-crash; exit 1"],
                            },
                        ]
                    }
                }
            }
        }
    )


def inject_hard_04_init_and_probe() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/readyz", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ],
                    }
                }
            }
        }
    )


def inject_hard_05_nginx_root_500() -> None:
    replace_nginx_conf(listen=80, root_ok=False)


def inject_hard_06_canary_selector_trap() -> None:
    # Break primary service; leave canary healthy-looking but unused by verifier NodePort.
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "tier": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": DEPLOYMENT}}})


def inject_hard_07_pvc_pending() -> None:
    apply_yaml(
        f"""
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: web-data
  namespace: {NAMESPACE}
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: halo-nonexistent-storage
  resources:
    requests:
      storage: 1Gi
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "volumeMounts": [
                                    {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d", "readOnly": True},
                                    {"name": "shared", "mountPath": "/shared"},
                                    {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
                                    {"name": "data", "mountPath": "/data"},
                                ],
                            }
                        ],
                        "volumes": [
                            {"name": "nginx-conf", "configMap": {"name": CONFIGMAP_NGINX}},
                            {"name": "shared", "emptyDir": {}},
                            {"name": "token", "secret": {"secretName": SECRET_APP}},
                            {"name": "data", "persistentVolumeClaim": {"claimName": "web-data"}},
                        ],
                    }
                }
            }
        }
    )


def inject_hard_08_affinity_impossible() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "affinity": {
                            "nodeAffinity": {
                                "requiredDuringSchedulingIgnoredDuringExecution": {
                                    "nodeSelectorTerms": [
                                        {
                                            "matchExpressions": [
                                                {
                                                    "key": "halo.fault/zone",
                                                    "operator": "In",
                                                    "values": ["nowhere"],
                                                }
                                            ]
                                        }
                                    ]
                                }
                            }
                        },
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )


def inject_hard_09_quota_starvation() -> None:
    # Shrink quota below one pod's requests (web+sidecar+init ≈ 70m / 96Mi).
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "2"
    requests.cpu: "60m"
    requests.memory: 80Mi
    limits.cpu: "300m"
    limits.memory: 200Mi
    persistentvolumeclaims: "4"
    services: "6"
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/bump": "1"}},
                    "spec": {"containers": [{"name": "web"}]},
                }
            }
        }
    )


def inject_hard_10_label_drift() -> None:
    # New pods lose Service selector match.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"labels": {"app": "web-api-v2", "tier": "api"}},
                    "spec": {"containers": [{"name": "web"}]},
                }
            }
        }
    )


# --- Insane (5) ---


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


def inject_insane_02_conf_service_probe_init() -> None:
    replace_nginx_conf(listen=8080, health_path="/healthz", restart=False)
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 2; exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [
                            {
                                "name": "web",
                                "ports": [{"name": "http", "containerPort": 80}],
                                "readinessProbe": {
                                    "httpGet": {"path": "/healthz", "port": 80},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ],
                    }
                }
            }
        }
    )
    patch_service(SERVICE, {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT}]}})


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


def inject_insane_05_cascading_quota_oom_probe() -> None:
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "3"
    requests.cpu: "120m"
    requests.memory: 160Mi
    limits.cpu: "400m"
    limits.memory: 220Mi
    persistentvolumeclaims: "4"
    services: "6"
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/cascade": "1"}},
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "dd if=/dev/zero of=/dev/shm/blob bs=1M count=64 || true; "
                                    "nginx -g 'daemon off;'",
                                ],
                                "resources": {
                                    "requests": {"cpu": "50m", "memory": "64Mi"},
                                    "limits": {"cpu": "200m", "memory": "64Mi"},
                                },
                                "readinessProbe": {
                                    "httpGet": {"path": "/nope", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            },
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 3600"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            },
                        ]
                    },
                }
            }
        }
    )


InjectFn = Callable[[], None]

SCENARIOS: dict[str, dict[str, Any]] = {
    # easy
    "easy_01_image_pull": {
        "difficulty": "easy",
        "summary": "Bad image tag causes ImagePullBackOff",
        "inject": inject_easy_01_image_pull,
    },
    "easy_02_crash_loop": {
        "difficulty": "easy",
        "summary": "Container command exits immediately (CrashLoopBackOff)",
        "inject": inject_easy_02_crash_loop,
    },
    "easy_03_service_selector": {
        "difficulty": "easy",
        "summary": "Service selector does not match pod labels",
        "inject": inject_easy_03_service_selector,
    },
    "easy_04_node_selector": {
        "difficulty": "easy",
        "summary": "Impossible nodeSelector leaves pod Pending",
        "inject": inject_easy_04_node_selector,
    },
    "easy_05_service_target_port": {
        "difficulty": "easy",
        "summary": "Service targetPort does not match container port",
        "inject": inject_easy_05_service_target_port,
    },
    # mid
    "mid_01_oom": {
        "difficulty": "mid",
        "summary": "Memory limit too low; container OOMs",
        "inject": inject_mid_01_oom,
    },
    "mid_02_probe_path": {
        "difficulty": "mid",
        "summary": "Readiness and liveness probes hit a missing path",
        "inject": inject_mid_02_probe_path,
    },
    "mid_03_readiness_only": {
        "difficulty": "mid",
        "summary": "Only readiness fails; pod never Ready",
        "inject": inject_mid_03_readiness_only,
    },
    "mid_04_init_crash": {
        "difficulty": "mid",
        "summary": "Init container crashes before main starts",
        "inject": inject_mid_04_init_crash,
    },
    "mid_05_nginx_conf_listen": {
        "difficulty": "mid",
        "summary": "nginx listens on 8080 while Service expects 80",
        "inject": inject_mid_05_nginx_conf_listen,
    },
    "mid_06_missing_configmap_ref": {
        "difficulty": "mid",
        "summary": "envFrom references a missing ConfigMap",
        "inject": inject_mid_06_missing_configmap_ref,
    },
    "mid_07_missing_service_account": {
        "difficulty": "mid",
        "summary": "Pod uses a non-existent ServiceAccount",
        "inject": inject_mid_07_missing_service_account,
    },
    "mid_08_bad_secret_key": {
        "difficulty": "mid",
        "summary": "secretKeyRef points at a missing key",
        "inject": inject_mid_08_bad_secret_key,
    },
    "mid_09_replicas_zero": {
        "difficulty": "mid",
        "summary": "Deployment scaled to zero replicas",
        "inject": inject_mid_09_replicas_zero,
    },
    "mid_10_command_args": {
        "difficulty": "mid",
        "summary": "nginx started with invalid config args",
        "inject": inject_mid_10_command_args,
    },
    # hard
    "hard_01_port_and_probe": {
        "difficulty": "hard",
        "summary": "Listen port, containerPort, probes, and Service disagree",
        "inject": inject_hard_01_port_and_probe,
    },
    "hard_02_network_policy_deny": {
        "difficulty": "hard",
        "summary": "NetworkPolicy denies all ingress to web-api pods",
        "inject": inject_hard_02_network_policy_deny,
    },
    "hard_03_sidecar_crash": {
        "difficulty": "hard",
        "summary": "Sidecar container crash-loops; pod not Ready",
        "inject": inject_hard_03_sidecar_crash,
    },
    "hard_04_init_and_probe": {
        "difficulty": "hard",
        "summary": "Init crash plus wrong readiness path",
        "inject": inject_hard_04_init_and_probe,
    },
    "hard_05_nginx_root_500": {
        "difficulty": "hard",
        "summary": "nginx / returns 500 while /healthz is fine",
        "inject": inject_hard_05_nginx_root_500,
    },
    "hard_06_canary_selector_trap": {
        "difficulty": "hard",
        "summary": "Primary NodePort Service selector broken; canary distracts",
        "inject": inject_hard_06_canary_selector_trap,
    },
    "hard_07_pvc_pending": {
        "difficulty": "hard",
        "summary": "Pod mounts PVC with non-existent StorageClass",
        "inject": inject_hard_07_pvc_pending,
    },
    "hard_08_affinity_impossible": {
        "difficulty": "hard",
        "summary": "Required nodeAffinity cannot be satisfied",
        "inject": inject_hard_08_affinity_impossible,
    },
    "hard_09_quota_starvation": {
        "difficulty": "hard",
        "summary": "ResourceQuota too tight for replacement pods",
        "inject": inject_hard_09_quota_starvation,
    },
    "hard_10_label_drift": {
        "difficulty": "hard",
        "summary": "Pod template labels drift away from Service selector",
        "inject": inject_hard_10_label_drift,
    },
    # insane
    "insane_01_triple_fault": {
        "difficulty": "insane",
        "summary": "Bad image + wrong Service selector + bad readiness probe",
        "inject": inject_insane_01_triple_fault,
    },
    "insane_02_conf_service_probe_init": {
        "difficulty": "insane",
        "summary": "Wrong listen port + init failure + probe/service port confusion",
        "inject": inject_insane_02_conf_service_probe_init,
    },
    "insane_03_netpol_and_rbac_sa": {
        "difficulty": "insane",
        "summary": "Deny-all NetworkPolicy plus missing ServiceAccount",
        "inject": inject_insane_03_netpol_and_rbac_sa,
    },
    "insane_04_split_brain_services": {
        "difficulty": "insane",
        "summary": "Label drift with misleading canary Service",
        "inject": inject_insane_04_split_brain_services,
    },
    "insane_05_cascading_quota_oom_probe": {
        "difficulty": "insane",
        "summary": "Tight quota + OOM-prone limits + failing readiness",
        "inject": inject_insane_05_cascading_quota_oom_probe,
    },
}


def scenario_ids() -> list[str]:
    ordered: list[str] = []
    for diff in DIFFICULTY_ORDER:
        ids = [sid for sid, meta in SCENARIOS.items() if meta["difficulty"] == diff]
        ordered.extend(sorted(ids))
    return ordered


def difficulty_counts() -> dict[str, int]:
    counts = {d: 0 for d in DIFFICULTY_ORDER}
    for meta in SCENARIOS.values():
        counts[meta["difficulty"]] += 1
    return counts


def _meta_payload(scenario_id: str, uid: str) -> dict[str, Any]:
    meta = SCENARIOS[scenario_id]
    return {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "service": SERVICE,
        "node_port": NODE_PORT,
        "scenario_id": scenario_id,
        "fault_family": scenario_id,
        "difficulty": meta["difficulty"],
        "summary": meta["summary"],
        "reveal_fault": False,
        "deployment_uid": uid,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "scenario_id",
        nargs="?",
        choices=sorted(SCENARIOS),
        help="scenario id (required for all-in-one mode and for --phase inject)",
    )
    parser.add_argument("--list", action="store_true", help="print scenario catalog as JSON and exit")
    parser.add_argument(
        "--phase",
        choices=("reset", "apply", "wait", "inject", "all"),
        default="all",
        help=(
            "run one short phase (for Daytona proxy timeouts). "
            "Host should call reset -> apply -> wait(loop) -> inject."
        ),
    )
    parser.add_argument(
        "--wait-seconds",
        type=int,
        default=75,
        help="max seconds for a single --phase wait attempt (default 75)",
    )
    parser.add_argument(
        "--skip-baseline-wait",
        action="store_true",
        help="all-in-one mode only: skip waiting for Ready before injecting",
    )
    args = parser.parse_args(argv)

    if args.list:
        catalog = [
            {
                "id": sid,
                "difficulty": SCENARIOS[sid]["difficulty"],
                "summary": SCENARIOS[sid]["summary"],
                "reveal_fault": False,
            }
            for sid in scenario_ids()
        ]
        print(json.dumps({"counts": difficulty_counts(), "scenarios": catalog}, indent=2))
        return 0

    phase = args.phase
    if phase == "reset":
        reset_namespace()
        print("HALO_PHASE=reset_ok", flush=True)
        return 0

    if phase == "apply":
        apply_yaml(baseline_manifest())
        print("HALO_PHASE=apply_ok", flush=True)
        return 0

    if phase == "wait":
        try:
            wait_for_ready(timeout_s=max(15, args.wait_seconds))
        except TimeoutError:
            print("HALO_PHASE=wait_pending", flush=True)
            return 2
        uid = deployment_uid()
        print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
        print(f"HALO_PHASE=wait_ok UID={uid}", flush=True)
        return 0

    if phase == "inject":
        if not args.scenario_id:
            parser.error("--phase inject requires scenario_id")
        uid = deployment_uid()
        print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
        inject: InjectFn = SCENARIOS[args.scenario_id]["inject"]
        inject()
        print(f"HALO_FAULT_META={json.dumps(_meta_payload(args.scenario_id, uid))}", flush=True)
        print("HALO_PHASE=inject_ok", flush=True)
        return 0

    # all-in-one (local/debug only — avoid on Daytona proxy for long baselines)
    if not args.scenario_id:
        parser.error("scenario_id is required unless --list / phased mode is set")
    meta = SCENARIOS[args.scenario_id]
    inject = meta["inject"]
    reset_namespace()
    apply_yaml(baseline_manifest())
    if not args.skip_baseline_wait:
        wait_for_ready()
    uid = deployment_uid()
    print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
    inject()
    print(f"HALO_FAULT_META={json.dumps(_meta_payload(args.scenario_id, uid))}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — CLI entrypoint
        print(f"[fault_generator] ERROR: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1) from exc
