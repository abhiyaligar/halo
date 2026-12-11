"""Baseline prod-app manifest and readiness waits."""

from __future__ import annotations

import subprocess
import time

from faults.utils.constants import (
    CONFIGMAP_APP,
    CONFIGMAP_NGINX,
    DEPLOYMENT,
    IMAGE,
    NAMESPACE,
    NODE_PORT,
    SECRET_APP,
    SERVICE,
    SERVICE_ACCOUNT,
    SERVICE_CANARY,
)
from faults.utils.k8s import kubectl
from faults.utils.nginx import nginx_default_conf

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


def http_targets(*, include_pod_ip: bool = False) -> list[str]:
    """Candidate URLs for health checks.

    Default is **NodePort / service path only**. Pod-IP probes bypass Service
    selectors and NetworkPolicies that still leave the pod listening — that made
    inject hard-checks think hard_g01/g02 were still hosted.
    """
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
    if include_pod_ip:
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


def any_http_200(*, include_pod_ip: bool = False) -> bool:
    """True if the Service NodePort path returns HTTP 200 (hosted)."""
    for url in http_targets(include_pod_ip=include_pod_ip):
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


def deployment_ready_replica() -> bool:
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
    return proc.returncode == 0 and (proc.stdout or "").strip() == "1"


def cluster_health_snapshot() -> dict:
    """Hard health checks used after inject and after agent FIXED claims.

    - pod_healthy: Deployment has readyReplicas==1
    - hosted: any HTTP 200 on NodePort / pod IP targets
    """
    pod_healthy = deployment_ready_replica()
    hosted = any_http_200()
    return {
        "pod_healthy": pod_healthy,
        "pod_ready": pod_healthy,
        "hosted": hosted,
        "http_200": hosted,
        "healthy": bool(pod_healthy and hosted),
        "broken": not (pod_healthy and hosted),
    }


def assert_inject_broken(
    *,
    scenario_id: str = "",
    settle_s: float = 8.0,
    timeout_s: float = 60.0,
    interval_s: float = 3.0,
) -> dict:
    """Require inject to take the baseline unhealthy (not Ready+hosted via NodePort).

    ``hosted`` is Service NodePort only — pod-IP curl is ignored so selector /
    netpol+empty-endpoints faults register as broken. Polls until broken or timeout.
    """
    if settle_s > 0:
        time.sleep(settle_s)
    deadline = time.time() + max(5.0, timeout_s)
    last: dict = {}
    while time.time() < deadline:
        last = cluster_health_snapshot()
        # Prefer hosted=False (service path) even if pods still Ready — that is a
        # valid break for selector / netpol+endpoints faults.
        if last.get("broken") or not last.get("hosted"):
            label = f" for {scenario_id}" if scenario_id else ""
            print(
                f"[fault_generator] inject hard-check OK{label}: "
                f"pod_healthy={last['pod_healthy']} hosted={last['hosted']}",
                flush=True,
            )
            # Normalize broken flag when only hosted failed.
            last = dict(last)
            last["broken"] = True
            return last
        time.sleep(interval_s)
    label = f" {scenario_id}" if scenario_id else ""
    raise RuntimeError(
        f"inject{label} did not break the workload "
        f"(still pod_healthy={last.get('pod_healthy')} hosted={last.get('hosted')}). "
        "Refusing to start the agent on a green cluster."
    )


