#!/usr/bin/env python3
"""Score one model on all frozen cases using local vLLM and a disposable cluster."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from faults import scenario_ids
from faults.utils.constants import NAMESPACE


def loopback_url(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme not in {"http", "https"}
        or url.hostname not in {"localhost", "127.0.0.1", "::1"}
        or url.username is not None
        or url.query
        or url.fragment
    ):
        raise ValueError("expected an HTTP(S) URL on loopback without credentials")
    return value.rstrip("/")


def check_cluster(env: dict[str, str]) -> None:
    def kubectl(*args: str) -> str:
        result = subprocess.run(
            ["kubectl", "--request-timeout=15s", *args],
            text=True, capture_output=True, check=True, env=env, timeout=30,
        )
        return result.stdout.strip()

    server = kubectl("config", "view", "--minify", "-o", "jsonpath={.clusters[0].cluster.server}")
    loopback_url(server)
    if kubectl("get", "namespace", NAMESPACE, "--ignore-not-found", "-o", "name"):
        raise ValueError(f"use a fresh disposable cluster without an existing {NAMESPACE} namespace")


def check_runtime(model_url: str, model: str, seed: int) -> None:
    for executable in ("kubectl", "curl"):
        if shutil.which(executable) is None:
            raise ValueError(f"the evaluation runtime needs {executable} on PATH")
    if find_spec("openai") is None:
        raise ValueError("the evaluation runtime needs the OpenAI Python client already installed")
    body = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "seed": seed,
        "max_tokens": 8,
        "temperature": 0.2,
        "repetition_penalty": 1.12,
        "stop": ["<end_of_turn>"],
    }
    probe = Request(
        f"{model_url}/chat/completions", data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
    )
    with build_opener(ProxyHandler({})).open(probe, timeout=60) as response:
        if not json.load(response).get("choices"):
            raise ValueError(f"local vLLM returned no completion for {model!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Base or adapter model ID advertised by vLLM")
    parser.add_argument("--seed", required=True, type=int, help="Sampling seed for this full 40-case run")
    parser.add_argument("--output-dir", type=Path, help="New directory for reports and traces")
    parser.add_argument("--kubeconfig", required=True, type=Path, help="Kubeconfig for a fresh local test cluster")
    parser.add_argument("--model-url", default="http://127.0.0.1:8000/v1", help="Local vLLM API base URL")
    parser.add_argument("--preflight", action="store_true", help="Check the runtime and run one small model request")
    args = parser.parse_args(argv)
    if not args.preflight and args.output_dir is None:
        parser.error("--output-dir is required when scoring cases")
    if not args.kubeconfig.is_file():
        parser.error("--kubeconfig must be a file")

    try:
        model_url = loopback_url(args.model_url)
    except ValueError as exc:
        parser.error(str(exc))
    # Use the same episode defaults for each model, independent of cloud-run tuning overrides.
    env = {key: value for key, value in os.environ.items() if not key.startswith("HALO_")}
    env.update(
        KUBECONFIG=str(args.kubeconfig.resolve()),
        API_BASE_URL=model_url,
        MODEL_API_KEY="local",
        MODEL_NAME=args.model,
        PROVIDER="local-vllm",
        HALO_DISABLE_WHITECIRCLE_LOGGING="1",
        HALO_EVAL_SEED=str(args.seed),
        NO_PROXY="localhost,127.0.0.1,::1",
        no_proxy="localhost,127.0.0.1,::1",
    )

    try:
        with build_opener(ProxyHandler({})).open(f"{model_url}/models", timeout=15) as response:
            models = {entry["id"] for entry in json.load(response)["data"]}
        if args.model not in models:
            raise ValueError(f"local vLLM server does not advertise model {args.model!r}")
        check_cluster(env)
        if args.preflight:
            check_runtime(model_url, args.model, args.seed)
            print(f"Preflight passed for {args.model} (seed {args.seed})")
            return 0
        faults = scenario_ids(catalog="eval")
        output_dir = args.output_dir.resolve()
        output_dir.mkdir(parents=True, exist_ok=False)
        env["HALO_SUITE_DIR"] = str(output_dir)
        suite = Path(__file__).resolve().parent / "snapshot" / "suite_runner.py"
        subprocess.run(
            [sys.executable, str(suite), "--mode", "baseline", "--faults", ",".join(faults)],
            env=env, check=True,
        )
        report_path = output_dir / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        rows = report["results"]
        complete = (
            [row["fault_family"] for row in rows] == faults
            and not report["credit_exhausted"]
            and all(row.get("verifier") is not None for row in rows)
        )
        report.update(model=args.model, seed=args.seed, complete=complete)
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if not complete:
            raise ValueError(f"evaluation incomplete; see {report_path}")
        print(f"{args.model} (seed {args.seed}): {report['passed']}/{len(faults)} verified repairs")
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
