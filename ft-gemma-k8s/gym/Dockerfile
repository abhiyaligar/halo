FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    KUBECONFIG=/etc/rancher/k3s/k3s.yaml \
    PATH="/usr/local/bin:${PATH}" \
    PYTHONPATH=/opt/halo

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        python3 \
        python3-pip \
        jq \
        iproute2 \
        iptables \
        procps \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir \
        openai \
        requests \
        pydantic

# Install k3s binary directly (get.k3s.io fails in many container builds).
# kubectl is the same binary invoked as `k3s kubectl` / symlink.
ARG K3S_VERSION=v1.31.4+k3s1
RUN set -eux; \
    arch="$(dpkg --print-architecture)"; \
    case "$arch" in \
      amd64) artifact="k3s" ;; \
      arm64) artifact="k3s-arm64" ;; \
      *) echo "unsupported arch: $arch" >&2; exit 1 ;; \
    esac; \
    ver_enc="$(printf '%s' "$K3S_VERSION" | sed 's/+/%2B/g')"; \
    curl -fL "https://github.com/k3s-io/k3s/releases/download/${ver_enc}/${artifact}" \
      -o /usr/local/bin/k3s; \
    chmod +x /usr/local/bin/k3s; \
    ln -sf /usr/local/bin/k3s /usr/local/bin/kubectl; \
    mkdir -p /etc/rancher/k3s /var/lib/rancher/k3s /var/log; \
    k3s --version

WORKDIR /opt/halo

# Independent fault package (utils + eval set + empty train gym).
COPY faults /opt/halo/faults
COPY snapshot/fault_generator.py /opt/halo/fault_generator.py
COPY snapshot/start_k8s.sh /opt/halo/start_k8s.sh
COPY snapshot/sandbox_agent.py /opt/halo/sandbox_agent.py
COPY snapshot/manifest_action.py /opt/halo/manifest_action.py
COPY snapshot/suite_runner.py /opt/halo/suite_runner.py

RUN chmod +x /opt/halo/start_k8s.sh \
    && ln -sf /usr/bin/python3 /usr/local/bin/python

CMD ["bash"]
