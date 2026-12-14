#!/usr/bin/env python3
"""Run matched Base vs. LoRA evaluations on Modal and Daytona."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen

import parallel_runner as runner
import setup_and_run as host
from host.eval_runs import summarize_run
from host.providers import read_dotenv
from host.run_state import write_json_atomic
from tui import BASE_MODEL_NAME, valid_modal_root

SEEDS = (42, 43, 44)
WORKERS = 8
POLL_SECONDS = 15


def verified_score(state_path: Path, expected: int = 40) -> int:
    report = summarize_run(state_path)
    counts = report["overall"]
    if (
        counts["expected"] != expected
        or counts["passed"] + counts["failed"] != expected
        or report["unexpected_cases"]
    ):
        raise RuntimeError(f"unscorable run {state_path}: {counts}")
    return counts["passed"]


def model_values(root: str, adapter: str) -> dict[str, str]:
    values = host.load_or_prompt_env(interactive=False)
    key = os.environ.get("VLLM_API_KEY") or read_dotenv(host.ENV_PATH).get("VLLM_API_KEY")
    if not key:
        raise ValueError("set VLLM_API_KEY in the repo .env or the process environment")
    for name in ("DAYTONA_API_KEY", "WHITECIRCLE_API_KEY", "WHITECIRCLE_ENVIRONMENT_ID"):
        if not values.get(name):
            raise ValueError(f"missing {name} in the repo .env or process environment")
    probe = Request(f"{root}/v1/models", headers={"Authorization": f"Bearer {key}"})
    with urlopen(probe, timeout=180) as response:
        served = {model["id"] for model in json.load(response)["data"]}
    missing = {BASE_MODEL_NAME, adapter} - served
    if missing:
        raise ValueError(f"Modal endpoint is missing models: {', '.join(sorted(missing))}")
    return dict(values, PROVIDER="modal", API_BASE_URL=f"{root}/v1", MODEL_API_KEY=key)


def run_wave(values: dict[str, str], state_path: Path, *, faults: list[str] | None = None) -> int:
    model, seed = values["MODEL_NAME"], values["HALO_EVAL_SEED"]
    case_count = 40 if faults is None else len(faults)
    workers = min(WORKERS, case_count)
    print(f"Seed {seed}, {model}: launching {workers} workers for {case_count} cases", flush=True)
    launch = runner.run_parallel_suite(
        catalog="eval", sandboxes=workers, mode="2", values=values, faults=faults,
        provider="modal", state_path=state_path,
    )
    if launch["launch_status"] != "complete":
        raise RuntimeError(f"partial Daytona launch; tracked workers are listed in {state_path}")
    return finish_wave(values, state_path, case_count=case_count, workers=workers)


def finish_wave(values: dict[str, str], state_path: Path, *, case_count: int = 40, workers: int = WORKERS) -> int:
    model, seed = values["MODEL_NAME"], values["HALO_EVAL_SEED"]
    deadline = time.monotonic() + 4 * 60 * 60
    while time.monotonic() < deadline:
        status = runner.status_all_parallel(values, workers=workers, state_path=state_path, quiet=True)
        print(
            f"Seed {seed}, {model}: {status['episodes']['completed']}/{case_count} complete, "
            f"{status['ready_workers']}/{workers} reports ready",
            flush=True,
        )
        if status["gone"] or any(row.get("phase") == "stopped_credits" for row in status["workers"]):
            raise RuntimeError(f"a worker disappeared or ran out of credits; see {state_path}")
        if status["all_reports_ready"]:
            break
        time.sleep(POLL_SECONDS)
    else:
        raise TimeoutError(f"waiting for Daytona reports timed out; see {state_path}")

    for attempt in range(3):
        fetched = runner.fetch_all_parallel(
            values, delete=True, workers=workers, state_path=state_path, merge_sft=False,
        )
        if fetched["ok"] == workers and not fetched["delete_blocked"]:
            if fetched["delete_errors"]:
                raise RuntimeError(f"some completed sandboxes could not be deleted; see {state_path}")
            return verified_score(state_path, case_count)
        if fetched["gone"]:
            break
        if attempt < 2:
            time.sleep(POLL_SECONDS)
    raise RuntimeError(f"unable to verify all downloaded reports; see {state_path}")


def resume_wave(values: dict[str, str], state_path: Path) -> int:
    report = summarize_run(state_path)
    counts = report["overall"]
    if counts["expected"] != 40 or counts["incomplete"] or report["unexpected_cases"]:
        return finish_wave(values, state_path)
    faults = [case["case_id"] for case in report["results"] if case["status"] == "infra"]
    if not faults:
        return verified_score(state_path)
    retry_path = state_path.parent / "infrastructure-retry" / "state.json"
    print(f"Retrying only infrastructure failures: {', '.join(faults)}", flush=True)
    if retry_path.exists():
        try:
            recovered = verified_score(retry_path, len(faults))
        except RuntimeError:
            recovered = finish_wave(values, retry_path, case_count=len(faults), workers=min(WORKERS, len(faults)))
    else:
        recovered = run_wave(values, retry_path, faults=faults)
    return counts["passed"] + recovered


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="HTTPS URL of the Modal deployment serving both models")
    parser.add_argument("--adapter", default="k8s-sre", help="LoRA ID advertised by that Modal deployment")
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory for runs and comparison")
    parser.add_argument("--seed", type=int, action="append", help="Seed to run, repeatable (default: 42, 43, 44)")
    continuation = parser.add_mutually_exclusive_group()
    continuation.add_argument("--finish-existing", action="store_true", help="Collect an existing seed pair without launching workers")
    continuation.add_argument("--resume", action="store_true", help="Continue a seed pair, retrying only recorded infrastructure failures")
    args = parser.parse_args(argv)
    if args.adapter == BASE_MODEL_NAME:
        parser.error("--adapter must differ from the base model ID")
    seeds = args.seed or SEEDS
    if len(set(seeds)) != len(seeds):
        parser.error("supply each seed only once")
    if (args.finish_existing or args.resume) and len(seeds) != 1:
        parser.error("continuing an existing evaluation requires one --seed")

    try:
        root = valid_modal_root(args.url)
        values = model_values(root, args.adapter)
        output = args.output_dir.resolve()
        if not (args.finish_existing or args.resume):
            output.mkdir(parents=True, exist_ok=False)
        comparison = {"endpoint": root, "base_model": BASE_MODEL_NAME, "adapter": args.adapter, "pairs": []}
        report_path = output / "comparison.json"
        if not (args.finish_existing or args.resume):
            write_json_atomic(report_path, comparison)
        for index, seed in enumerate(seeds):
            scores: dict[str, int] = {}
            # Alternate which model goes first so the same model does not always start cold.
            variants = [("base", BASE_MODEL_NAME), ("lora", args.adapter)]
            if index % 2:
                variants.reverse()
            for label, model in variants:
                wave = dict(values, MODEL_NAME=model, HALO_EVAL_SEED=str(seed))
                state_path = output / f"seed-{seed}-{label}" / "state.json"
                if args.finish_existing or (args.resume and state_path.exists()):
                    recorded = json.loads(state_path.read_text(encoding="utf-8"))
                    if (recorded.get("eval_seed"), recorded.get("model"), recorded.get("launch_status")) != (
                        seed, model, "complete",
                    ):
                        raise ValueError(f"expected a matching, fully launched wave in {state_path}")
                    if args.resume:
                        scores[label] = resume_wave(wave, state_path)
                    else:
                        try:
                            scores[label] = verified_score(state_path)
                        except RuntimeError:
                            scores[label] = finish_wave(wave, state_path)
                else:
                    scores[label] = run_wave(wave, state_path)
            delta = scores["lora"] - scores["base"]
            comparison["pairs"].append({"seed": seed, **scores, "delta": delta, "cases_per_model": 40})
            write_json_atomic(report_path, comparison)
            print(f"Seed {seed}: Base {scores['base']}/40, LoRA {scores['lora']}/40 ({delta:+d})", flush=True)
        total = len(seeds) * 40
        base = sum(pair["base"] for pair in comparison["pairs"])
        lora = sum(pair["lora"] for pair in comparison["pairs"])
        comparison["overall"] = {"base": base, "lora": lora, "cases_per_model": total}
        write_json_atomic(report_path, comparison)
        print(f"Across all seeds: Base {base}/{total}, LoRA {lora}/{total}", flush=True)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Comparison stopped: {exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
