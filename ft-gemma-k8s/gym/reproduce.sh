#!/usr/bin/env bash
# Run one model and seed on a dedicated Linux GPU node.
set -euo pipefail

usage() {
    echo 'Usage: bash ft-gemma-k8s/gym/reproduce.sh <google/gemma-3-12b-it|k8s-sre> <seed> [--preflight]'
    echo 'Set KUBECONFIG for a pre-provisioned local runtime, or run on a Linux GPU host with Docker.'
}

if [[ ${1:-} == --help ]]; then usage; exit 0; fi
if [[ $# -lt 2 || $# -gt 3 || ! $2 =~ ^[0-9]+$ || ( $# -eq 3 && $3 != --preflight ) ]]; then
    usage >&2
    exit 2
fi

model=$1
seed=$2
base_model=google/gemma-3-12b-it
if [[ $model != "$base_model" && $model != k8s-sre ]]; then usage >&2; exit 2; fi

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
output=$(mktemp -d "${TMPDIR:-/tmp}/halo-gemma-eval.XXXXXXXX")
output=$(cd -- "$output" && pwd -P)
if [[ $output == "$repo" || $output == "$repo/"* ]]; then
    echo 'Set TMPDIR to a writable directory outside the checkout.' >&2
    exit 2
fi
echo "Evaluation files: $output"

score_args=(--model "$model" --seed "$seed")
if [[ ${3:-} == --preflight ]]; then score_args+=(--preflight); fi

if [[ -n ${KUBECONFIG:-} ]]; then
    exec python -B "$repo/ft-gemma-k8s/gym/evaluate.py" "${score_args[@]}" \
        --kubeconfig "$KUBECONFIG" --output-dir "$output/results"
fi

docker info >/dev/null
k3s_image=rancher/k3s:v1.31.4-k3s1
vllm_image=vllm/vllm-openai:v0.11.0
capabilities=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader)
case ${capabilities%%$'\n'*} in
    9.0) halo_image=public.ecr.aws/whitecircle/halo:hopper-1.3.0 ;;
    10.0|10.3|12.0) halo_image=public.ecr.aws/whitecircle/halo:blackwell-1.3.0 ;;
    *) echo 'This launcher requires a supported Hopper or Blackwell GPU.' >&2; exit 2 ;;
esac

name=${output##*/}
cluster=$name-k3s
server=$name-vllm
scorer=$name-scorer
stage=$name-stage
runtime=$(mktemp -d "$output/runtime.XXXXXXXX")
cleanup() {
    docker rm -f "$scorer" "$stage" "$server" "$cluster" >/dev/null 2>&1 || true
    rm -rf -- "$runtime"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p -- "$runtime/cluster" "$runtime/tools" "$runtime/adapter" "$output/artifacts"
fetch_base=false
base_dir=${HALO_GEMMA_BASE_DIR:-}
if [[ -z $base_dir ]]; then
    fetch_base=true
    base_dir=$runtime/base
    mkdir -- "$base_dir"
elif [[ ! -f $base_dir/model.safetensors.index.json ]]; then
    echo 'HALO_GEMMA_BASE_DIR must point to the Gemma 3 12B IT snapshot directory.' >&2
    exit 2
fi
base_dir=$(cd -- "$base_dir" && pwd -P)

fetch_adapter=false
if [[ $model == k8s-sre ]]; then fetch_adapter=true; fi
if [[ $fetch_base == true || $fetch_adapter == true ]]; then
    base_mount=$base_dir:/base:ro
    if [[ $fetch_base == true ]]; then base_mount=$base_dir:/base; fi
    docker run --rm --name "$stage" --user "$(id -u):$(id -g)" --entrypoint python3 \
        -e HF_HOME=/tmp/huggingface -e HF_HUB_DISABLE_IMPLICIT_TOKEN=1 -e HF_XET_CHUNK_CACHE_SIZE_BYTES=0 \
        -v "$base_mount" -v "$runtime/adapter:/adapter" \
        -v "$repo/ft-gemma-k8s/gym/fetch_eval_models.py:/fetch_eval_models.py:ro" \
        "$vllm_image" /fetch_eval_models.py "$fetch_base" "$fetch_adapter"
fi

# Share an isolated network namespace so the scorer can reach the cluster,
# vLLM, and NodePorts over loopback without opening ports on the host.
docker run -d --name "$cluster" --privileged \
    -v "$runtime/cluster:/cluster" "$k3s_image" server \
    --snapshotter=native --disable=traefik --disable=metrics-server \
    --write-kubeconfig=/cluster/kubeconfig --write-kubeconfig-mode=600 >/dev/null

cluster_ready=false
for ((attempt = 0; attempt < 90; attempt++)); do
    if docker exec "$cluster" /bin/k3s kubectl --kubeconfig /cluster/kubeconfig --request-timeout=3s \
        wait --for=condition=Ready nodes --all --timeout=3s >/dev/null 2>&1; then
        cluster_ready=true
        break
    fi
    if [[ $(docker inspect -f '{{.State.Running}}' "$cluster") != true ]]; then break; fi
    sleep 2
done
if [[ $cluster_ready != true ]]; then
    docker logs --tail 40 "$cluster" >&2
    exit 1
fi
docker cp "$cluster:/bin/k3s" "$runtime/tools/kubectl"

lora_args=()
if [[ $model == k8s-sre ]]; then
    lora_args=(--enable-lora --max-loras 1 --max-lora-rank 32 --lora-modules k8s-sre=/adapter)
fi
docker run -d --name "$server" --gpus all --network "container:$cluster" --ipc host \
    -e HF_HUB_OFFLINE=1 -v "$base_dir:/base:ro" -v "$runtime/adapter:/adapter:ro" \
    "$vllm_image" --host 127.0.0.1 --port 8000 --model /base \
    --served-model-name "$base_model" --max-model-len 65536 --limit-mm-per-prompt '{"image":0}' \
    --enforce-eager --tensor-parallel-size 1 "${lora_args[@]}" >/dev/null

server_ready=false
for ((attempt = 0; attempt < 120; attempt++)); do
    if [[ $(docker inspect -f '{{.State.Running}}' "$server") != true ]]; then break; fi
    if docker exec "$server" python3 -c 'from urllib.request import urlopen; urlopen("http://127.0.0.1:8000/v1/models", timeout=2)' >/dev/null 2>&1; then
        server_ready=true
        break
    fi
    sleep 5
done
if [[ $server_ready != true ]]; then
    docker logs --tail 40 "$server" >&2
    exit 1
fi

docker run --rm --name "$scorer" --network "container:$cluster" \
    -v "$repo:/submission:ro" -v "$runtime/tools:/verification-tools:ro" \
    -v "$runtime/cluster:/cluster" -v "$output/artifacts:/artifacts" \
    -w /submission "$halo_image" bash -c '
        export PATH=/verification-tools:$PATH
        exec python -B ft-gemma-k8s/gym/evaluate.py "$@"
    ' evaluate "${score_args[@]}" --kubeconfig /cluster/kubeconfig --output-dir /artifacts/results
