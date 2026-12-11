#!/usr/bin/env bash
# Start k3s inside the Daytona sandbox and wait until the node is Ready.
#
# NOTE: This does NOT deploy the prod-app / web-api baseline.
# Hosts must call fault_generator --phase reset/apply/wait (or suite_runner
# per-fault reset) before expecting Ready pods + HTTP 200 on :30080.
set -euo pipefail

export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"

if pgrep -x k3s >/dev/null 2>&1; then
  echo "[start_k8s] k3s already running"
else
  echo "[start_k8s] starting k3s server"
  # native snapshotter avoids overlayfs issues in nested containers.
  nohup k3s server \
    --snapshotter=native \
    --disable=traefik \
    --disable=metrics-server \
    >/var/log/k3s.log 2>&1 &
fi

echo "[start_k8s] waiting for kubectl / node Ready"
for i in $(seq 1 120); do
  if kubectl get nodes --no-headers 2>/dev/null | awk '{print $2}' | grep -qx Ready; then
    echo "[start_k8s] node is Ready"
    kubectl get nodes -o wide
    exit 0
  fi
  sleep 2
done

echo "[start_k8s] timed out waiting for Ready node" >&2
tail -n 80 /var/log/k3s.log >&2 || true
exit 1
