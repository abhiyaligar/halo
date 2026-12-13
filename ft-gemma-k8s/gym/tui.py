#!/usr/bin/env python3
"""Interactive TUI for ft-gemma gym + Modal vLLM + Daytona (stdlib menu).

Run from gym/ or repo root:
  python tui.py
  python setup_and_run.py --tui

Does not deploy or start sandboxes until you pick a menu action.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from configparser import ConfigParser
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
REPO_ROOT = PROJECT.parent
PY = sys.executable
ENV_PATH = REPO_ROOT / ".env"
SERVE_SCRIPT = PROJECT / "sft" / "serve_vllm_modal.py"
SERVE_URL_FILE = ROOT / "modal_serve_url.txt"
TRAIN_SCRIPT = PROJECT / "sft" / "train_modal.py"
RUN_ROOT = ROOT / "detached_parallel" / "tui"
LORA_REPO = "abhiyaligar/gemma-3-12b-k8s-sre-lora"
MODAL_APP = "halo-ft-gemma-k8s-vllm"
SERVED_LORA_NAME = "k8s-sre"
BASE_MODEL_NAME = "google/gemma-3-12b-it"
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
# Lower concurrency under Modal H200 + 64k context (was 20; overloaded the serve).
DEFAULT_EVAL_PARALLEL = 8
DEFAULT_CASCADING_PARALLEL = 6
WATCH_SECONDS = 15

_MODAL_URL_RE = re.compile(r"https://[^\s\"']+\.modal\.(?:direct|run)")


def clear() -> None:
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def pause(msg: str = "Press Enter…") -> None:
    try:
        input(msg)
    except EOFError:
        pass


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        raw = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        return default
    return raw or default


def ask_int(prompt: str, default: int) -> int:
    raw = ask(prompt, str(default))
    try:
        return max(1, int(raw))
    except ValueError:
        return default


def run_py(args: list[str], *, cwd: Path = ROOT) -> int:
    return run_argv([PY, "-X", "utf8", *args], cwd=cwd)


def run_argv(argv: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> int:
    print()
    print(">", " ".join(argv))
    print("-" * 60)
    proc = subprocess.run(argv, cwd=str(cwd or ROOT), env=env)
    print("-" * 60)
    print(f"exit={proc.returncode}")
    return int(proc.returncode)


def run_capture(
    argv: list[str], *, cwd: Path, env: dict[str, str], log_path: Path
) -> tuple[int, str]:
    """Stream the CLI output and keep it with the deployment record."""
    print(f"\nModal CLI log: {log_path}", flush=True)
    with (
        log_path.open("a", encoding="utf-8") as log,
        subprocess.Popen(
            argv,
            cwd=cwd,
            env={**env, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1", "COLUMNS": "240"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        ) as process,
    ):
        assert process.stdout is not None
        chunks = []
        for line in process.stdout:
            chunks.append(line)
            log.write(line)
            log.flush()
            print(line, end="", flush=True)
        code = process.wait()
        print(f"Modal CLI exit code: {code}", flush=True)
        log.write(f"\nModal CLI exit code: {code}\n")
    return code, "".join(chunks)


def read_run(path: Path) -> dict[str, str]:
    config = ConfigParser(interpolation=None)
    config.read(path / "run.ini", encoding="utf-8")
    return dict(config["run"]) if config.has_section("run") else {}


def write_run(path: Path, **values: str) -> None:
    config = ConfigParser(interpolation=None)
    config["run"] = values
    pending = path / "run.ini.tmp"
    with pending.open("w", encoding="utf-8") as handle:
        config.write(handle)
    pending.replace(path / "run.ini")


def new_run(kind: str, **values: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = RUN_ROOT / kind / f"{stamp}-{uuid4().hex[:8]}"
    path.mkdir(parents=True)
    write_run(path, **values)
    return path


def choose_run(kind: str) -> Path | None:
    records = sorted((RUN_ROOT / kind).glob("*/run.ini"), reverse=True)
    if not records:
        print(f"No {kind} runs saved.")
        return None
    for index, record in enumerate(records, 1):
        data = read_run(record.parent)
        print(f"  {index}) {record.parent.name}  {data.get('label', '')}")
    selection = ask("Select run (0 to go back)", "0")
    if selection.isdecimal() and 1 <= int(selection) <= len(records):
        return records[int(selection) - 1].parent
    return None


def read_dotenv() -> dict[str, str]:
    if not ENV_PATH.is_file():
        return {}
    out: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        out[key.strip()] = val.strip().strip('"').strip("'")
    return out


def set_env_keys(updates: dict[str, str]) -> None:
    """Update repo-root .env keys (creates file if missing)."""
    try:
        from dotenv import set_key
    except ImportError:
        # Fallback: append/replace lines without python-dotenv.
        existing = ENV_PATH.read_text(encoding="utf-8") if ENV_PATH.is_file() else ""
        lines = existing.splitlines()
        keys_done = set()
        new_lines: list[str] = []
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                k = stripped.split("=", 1)[0].strip()
                if k in updates:
                    new_lines.append(f"{k}={updates[k]}")
                    keys_done.add(k)
                    continue
            new_lines.append(line)
        for k, v in updates.items():
            if k not in keys_done:
                new_lines.append(f"{k}={v}")
        ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        print(f"Updated {ENV_PATH}")
        return

    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ENV_PATH.is_file():
        ENV_PATH.write_text("", encoding="utf-8")
    for key, value in updates.items():
        set_key(str(ENV_PATH), key, value)
    print(f"Updated {ENV_PATH}: {', '.join(updates)}")


def load_serve_url() -> str:
    env = read_dotenv()
    for key in ("SERVE_URL", "API_BASE_URL"):
        raw = (env.get(key) or "").strip().rstrip("/")
        if "modal.direct" in raw or "modal.run" in raw:
            return raw[: -len("/v1")] if raw.endswith("/v1") else raw
    if SERVE_URL_FILE.is_file():
        return SERVE_URL_FILE.read_text(encoding="utf-8").strip().rstrip("/")
    return ""


def save_serve_url(url: str) -> None:
    root = url.strip().rstrip("/")
    if root.endswith("/v1"):
        root = root[: -len("/v1")]
    SERVE_URL_FILE.write_text(root + "\n", encoding="utf-8")
    print(f"Saved serve URL → {SERVE_URL_FILE}")


def extract_modal_url(text: str) -> str:
    unwrapped = re.sub(
        r"(https://[a-z0-9.-]+)\r?\n[ \t]+(?=[a-z0-9.-])",
        r"\1",
        text,
        flags=re.IGNORECASE,
    )
    matches = _MODAL_URL_RE.findall(unwrapped)
    for m in matches:
        # Prefer the serve web endpoint hostname.
        if "halo-ft-gemma" in m or "vllm" in m or "serve" in m:
            return m.rstrip("/")
    return matches[0].rstrip("/") if matches else ""


def modal_bin() -> str | None:
    name = "modal.exe" if os.name == "nt" else "modal"
    local = Path(sys.executable).with_name(name)
    return str(local) if local.is_file() else shutil.which("modal")


def header(extra: str = "") -> None:
    clear()
    print("=" * 64)
    print("  Halo ft-gemma  —  control panel")
    print("=" * 64)
    print(status_line())
    if extra:
        print(extra)
    print("-" * 64)


def status_line() -> str:
    values = read_dotenv()
    model = values.get("MODEL_NAME") or "not selected"
    return f"  Daytona model: {model}"


def valid_modal_root(url: str) -> str:
    root = url.strip().rstrip("/").removesuffix("/v1")
    parts = urlsplit(root)
    host = parts.hostname or ""
    if (parts.scheme != "https" or not host.endswith((".modal.direct", ".modal.run"))
        or parts.netloc != host or parts.path or parts.query or parts.fragment):
        raise ValueError("Enter a Modal HTTPS endpoint without a path, query, or credentials.")
    return root


def serve_config(record: dict[str, str]) -> dict[str, str]:
    return {
        **os.environ,
        "HALO_MODAL_SERVE_APP": record["app"],
        "HALO_MODAL_SERVE_GPU": record.get("gpu", "H200"),
        "HALO_LORA_REPO": record["repo"],
        "HALO_LORA_REVISION": record["revision"],
        "HALO_LORA_ALIAS": record["alias"],
    }


def action_modal_deploy(*, default_gpu: str = "H200") -> Path | None:
    binary = modal_bin()
    if not binary:
        print("Modal CLI is unavailable.")
        return
    repo = ask("Hugging Face adapter owner/repo", LORA_REPO)
    print(f"Open https://huggingface.co/{repo}/commits/main to copy the adapter commit.")
    revision = ask("Hugging Face adapter commit (40 hex characters)").lower()
    alias = ask("Model alias", SERVED_LORA_NAME)
    gpu = ask("Serving GPU (B200 or H200)", default_gpu).upper()
    if gpu not in {"B200", "H200"}:
        raise ValueError("Select B200 or H200.")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
        raise ValueError("Enter an owner/repo Hugging Face ID.")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Enter the adapter commit SHA from Hugging Face.")
    if not re.fullmatch(r"[\w.-]+", alias, re.ASCII):
        raise ValueError("Use letters, numbers, dots, dashes, or underscores for the alias.")
    app = f"{MODAL_APP}-{uuid4().hex[:8]}"
    print(f"Deploy {repo}@{revision} as {alias} on {app}.")
    print("Modal requires huggingface-secret and vllm-api-secret.")
    if ask(f"Deploy on Modal {gpu}? [y/N]", "N").lower() not in {"y", "yes"}:
        return
    record = dict(label=f"{alias} {repo}@{revision[:8]}", app=app, repo=repo,
                  revision=revision, alias=alias, gpu=gpu, url="")
    path = new_run("serve", **record)
    return path if deploy_modal_record(path, record, binary=binary) else None


def recover_serve_endpoint(path: Path, record: dict[str, str], output: str = "") -> str:
    """Read the registered endpoint from Modal, with CLI output as a fallback."""
    try:
        import modal

        url = modal.Function.from_name(record["app"], "serve").get_web_url()
    except Exception as exc:
        print(f"Modal endpoint lookup unavailable ({type(exc).__name__}).")
        url = None
    url = url or extract_modal_url(output)
    if not url:
        return ""
    record["url"] = valid_modal_root(url)
    record["deploy_exit_code"] = "0"
    write_run(path, **record)
    save_serve_url(record["url"])
    return record["url"]


def deploy_modal_record(path: Path, record: dict[str, str], *, binary: str) -> bool:
    log_path = path / "deploy.log"
    code, output = run_capture(
        [binary, "deploy", str(SERVE_SCRIPT)],
        cwd=REPO_ROOT,
        env=serve_config(record),
        log_path=log_path,
    )
    record["deploy_exit_code"] = str(code)
    write_run(path, **record)
    if code:
        print(f"Deployment failed. Modal CLI output is saved in {log_path}.")
        print("Choose the saved deployment to look up its endpoint or retry the same app.")
        return False
    if not recover_serve_endpoint(path, record, output):
        url = ask("Paste the deployed Modal endpoint")
        if url:
            record["url"] = valid_modal_root(url)
            write_run(path, **record)
            save_serve_url(record["url"])
    print(f"Deployment saved as {path.name}.")
    return bool(record["url"])


def smoke_and_select(
    record: dict[str, str], *, model: str, key: str = "", guided: bool = False
) -> bool:
    root = valid_modal_root(record["url"])
    values = read_dotenv()
    selected_key = values.get("MODEL_API_KEY") if values.get("API_BASE_URL") == f"{root}/v1" else None
    key = (key or os.environ.get("VLLM_API_KEY") or values.get("VLLM_API_KEY") or selected_key or "").strip()
    if not key:
        print("Paste the VLLM_API_KEY value you set in Modal Secrets > vllm-api-secret.")
        key = getpass("vLLM API key (hidden): ").strip()
    if not key:
        print("An API key is required.")
        return False
    code = run_argv(
        [PY, "-X", "utf8", str(SERVE_SCRIPT), "--url", root, "--model", model],
        cwd=REPO_ROOT,
        env={**serve_config(record), "VLLM_API_KEY": key},
    )
    if code:
        return False
    if not guided and ask("Select verified endpoint for Daytona? [y/N]", "N").lower() not in {"y", "yes"}:
        return False
    set_env_keys({"API_BASE_URL": f"{root}/v1", "MODEL_NAME": model, "MODEL_API_KEY": key})
    save_serve_url(root)
    return True


def action_serve_manage() -> None:
    path = choose_run("serve")
    binary = modal_bin()
    if not path or not binary:
        return
    record = read_run(path)
    while True:
        print(f"\n{record['app']}  {record['alias']}  {record['url'] or '(no endpoint)'}")
        print("  1) Authenticated smoke and select for Daytona\n"
              "  2) Status\n  3) Stream logs\n  4) Stop deployment\n  5) Set endpoint\n"
              "  6) Smoke and select the base model on this deployment\n"
              "  7) Show local deployment log\n  8) Recover endpoint from Modal\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        if choice == "1":
            smoke_and_select(record, model=record["alias"])
        elif choice == "6":
            smoke_and_select(record, model=BASE_MODEL_NAME)
        elif choice == "2":
            run_argv([binary, "app", "info", record["app"]], cwd=REPO_ROOT)
        elif choice == "3":
            run_argv([binary, "app", "logs", record["app"], "-f"], cwd=REPO_ROOT)
        elif choice == "4":
            if ask(f"Stop {record['app']}? [y/N]", "N").lower() in {"y", "yes"}:
                run_argv([binary, "app", "stop", record["app"]], cwd=REPO_ROOT)
                return
        elif choice == "8":
            if not recover_serve_endpoint(path, record):
                print("Modal has no endpoint registered for this app.")
        elif choice == "7":
            log = path / "deploy.log"
            if log.is_file():
                with log.open("rb") as handle:
                    handle.seek(max(0, log.stat().st_size - 16000))
                    print(handle.read().decode("utf-8", errors="replace"))
            else:
                print("No local CLI log was recorded for this deployment.")
        elif choice == "5":
            url = ask("Modal HTTPS endpoint", record["url"])
            if url:
                record["url"] = valid_modal_root(url)
                write_run(path, **record)


def action_wire_openrouter() -> None:
    key = read_dotenv().get("OPENROUTER_API_KEY")
    if key in {None, "", "modal-vllm", "unused-but-nonempty"}:
        key = getpass("OpenRouter API key: ").strip()
    if key:
        set_env_keys({"API_BASE_URL": OPENROUTER_BASE, "MODEL_NAME": BASE_MODEL_NAME,
                      "OPENROUTER_API_KEY": key, "MODEL_API_KEY": key})


def menu_modal() -> None:
    while True:
        header("Serve from Hugging Face on Modal")
        print("  1) Deploy a pinned adapter\n  2) Manage a deployment\n"
              "  3) Select OpenRouter base for Daytona\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        try:
            if choice == "1":
                action_modal_deploy()
            elif choice == "2":
                action_serve_manage()
            elif choice == "3":
                action_wire_openrouter()
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            print(f"\nServing action interrupted: {exc}")
        pause()


def train_worker(path: Path) -> int:
    run = read_run(path)
    argv = [run["modal"], "run", "--detach", "--name", run["app"], str(TRAIN_SCRIPT)]
    if run["mode"] == "smoke":
        argv.append("--smoke")
    elif run["repo"]:
        argv.extend(["--hub-model-id", run["repo"]])
    try:
        code = subprocess.run(argv, cwd=REPO_ROOT, check=False).returncode
    except OSError as exc:
        print(f"Modal launch failed: {exc}", flush=True)
        code = 1
    write_run(path, **{**run, "exit_code": str(code)})
    return code


def action_train_launch(mode: str) -> None:
    binary = modal_bin()
    if not binary:
        print("Modal CLI is unavailable.")
        return
    repo = ""
    if mode == "full":
        repo = ask("Optional Hugging Face destination owner/repo (blank keeps checkpoint on Modal)")
        if repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError("Enter an owner/repo Hugging Face ID.")
    target = f" and push to {repo}" if repo else ""
    if ask(f"Start {mode} on Modal H200{target}? [y/N]", "N").lower() not in {"y", "yes"}:
        return
    app = f"halo-ft-gemma-sft-{uuid4().hex[:8]}"
    path = new_run("training", label=f"{mode} {repo or 'Modal only'}",
                   modal=binary, app=app, mode=mode, repo=repo)
    options = ({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt"
               else {"start_new_session": True})
    try:
        with (path / "train.log").open("wb") as log:
            subprocess.Popen(
                [PY, "-u", str(Path(__file__).resolve()), "--training-worker", str(path)],
                cwd=REPO_ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **options,
            )
    except OSError:
        write_run(path, **{**read_run(path), "exit_code": "1"})
        raise
    print(f"Training submitted locally. Select {path.name} for logs and status.")


def training_app_id(path: Path) -> str:
    log = path / "train.log"
    if log.is_file():
        with log.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                match = re.search(r"https?://modal\.com/apps/[^\s]+?/(ap-[A-Za-z0-9]+)", line)
                if match:
                    return match.group(1)
    return ""


def action_train_manage() -> None:
    path = choose_run("training")
    binary = modal_bin()
    if not path or not binary:
        return
    while True:
        run = read_run(path)
        app_id = training_app_id(path)
        status = f"exit {run['exit_code']}" if "exit_code" in run else "awaiting exit"
        print(f"\n{run['app']}  {app_id or '(waiting for Modal app ID)'}  {status}")
        print("  1) Show local log tail\n  2) Remote status\n"
              "  3) Stream remote logs\n  4) Cancel this training run\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        if choice == "1":
            log = path / "train.log"
            if log.is_file():
                with log.open("rb") as handle:
                    handle.seek(max(0, log.stat().st_size - 12000))
                    print(handle.read().decode("utf-8", errors="replace"))
        elif choice in {"2", "3", "4"}:
            if not app_id:
                print("The training log has not reported a Modal app ID.")
                continue
            if choice == "2":
                run_argv([binary, "app", "info", app_id], cwd=REPO_ROOT)
            elif choice == "3":
                run_argv([binary, "app", "logs", app_id, "-f"], cwd=REPO_ROOT)
            elif ask(f"Cancel {app_id}? [y/N]", "N").lower() in {"y", "yes"}:
                run_argv([binary, "app", "stop", app_id], cwd=REPO_ROOT)


def menu_training() -> None:
    while True:
        header("LoRA training on Modal")
        print("  1) Run five-step smoke\n  2) Run full SFT\n  3) Manage a training run\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        try:
            if choice in {"1", "2"}:
                action_train_launch("smoke" if choice == "1" else "full")
            elif choice == "3":
                action_train_manage()
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            print(f"\nTraining action interrupted: {exc}")
        pause()


def action_eval_detach(*, catalog: str, deployment: Path | None = None) -> Path | None:
    default_n = DEFAULT_CASCADING_PARALLEL if catalog == "cascading" else DEFAULT_EVAL_PARALLEL
    n = ask_int(f"Daytona sandboxes for {catalog}", default_n)
    case_count = {"eval": 40, "frozen": 30, "cascading": 10}[catalog]
    if n > case_count:
        raise ValueError(f"Choose at most {case_count} sandboxes for this case set.")
    per_worker, remainder = divmod(case_count, n)
    if remainder:
        print(f"{case_count} distinct cases across {n} sandboxes, "
              f"{per_worker} or {per_worker + 1} cases each.")
    else:
        print(f"{case_count} distinct cases across {n} sandboxes, {per_worker} cases each.")
    env = read_dotenv()
    model = env.get("MODEL_NAME", "")
    endpoint = env.get("API_BASE_URL", "")
    if not model or not endpoint:
        print("Select a model and endpoint in the serving menu first.")
        return
    parts = urlsplit(endpoint)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.query:
        raise ValueError("Configure an HTTPS API URL without embedded credentials.")
    print(f"Daytona model: {model}  Endpoint: {endpoint}")
    if ask(f"Launch {catalog} on {n} Daytona sandboxes? [y/N]", "N").lower() not in {"y", "yes"}:
        return
    if (parts.hostname or "").endswith((".modal.direct", ".modal.run")):
        root = valid_modal_root(endpoint)
        key = env.get("MODEL_API_KEY") or env.get("VLLM_API_KEY")
        if not key:
            print("Select the Modal deployment from serving and run its authenticated smoke.")
            return
        req = urllib.request.Request(
            f"{root}/v1/models", headers={"Authorization": f"Bearer {key}"}
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            models = json.load(response)
        if not any(row.get("id") == model for row in models.get("data", [])):
            print(f"The selected endpoint does not serve {model}.")
            return
    path = new_run(
        "eval", label=f"{catalog} {model}", catalog=catalog, model=model, endpoint=endpoint,
        deployment=deployment.name if deployment else "",
    )
    print(f"Eval run: {path.name}")
    code = run_py([
        "parallel_runner.py", "--mode", "suite-detach", "--suite-mode", "2",
        "--catalog", catalog, "--sandboxes", str(n), "--yes",
        "--state-file", str(path / "state.json"),
    ])
    if code and (path / "state.json").is_file():
        print("The launch stopped early. Open this run to observe any workers that started.")
    return path if (path / "state.json").is_file() else None


def render_eval_report(state: Path, baseline_state: Path | None = None) -> None:
    from host.eval_runs import summarize_state

    report = summarize_state(state, baseline_state_path=baseline_state)
    print(f"\n{report['model'] or '(model not recorded)'}  {report['catalog']}")
    current_endpoint = read_run(state.parent).get("endpoint")
    if current_endpoint:
        print(f"  Endpoint: {current_endpoint}")
    for key, label in (("frozen", "Frozen"), ("cascading", "Cascading"), ("overall", "Total")):
        bucket = report.get(key)
        if bucket is None:
            continue
        expected = bucket["expected"]
        passed = bucket["passed"]
        rate = f" ({passed / expected:.1%})" if expected else ""
        print(f"  {label:10} {passed}/{expected}{rate}  failed={bucket['failed']} "
              f"infra={bucket['infra']} incomplete={bucket['incomplete']}")
    if report["unexpected_cases"]:
        print("  Unexpected cases: " + ", ".join(report["unexpected_cases"]))
    if baseline_state is None:
        print("\n  Case results")
        for row in report["results"]:
            print(f"  {row['case_id']:42} {row['status']}")
        return
    baseline_endpoint = read_run(baseline_state.parent).get("endpoint")
    if baseline_endpoint:
        print(f"  Baseline endpoint: {baseline_endpoint}")
    baseline_rows = {row["case_id"]: row["status"] for row in report["baseline"]["results"]}
    comparisons = report["comparison"]
    comparable = comparisons["comparable"]
    print(f"\n  Matched completed cases: {comparable}/{comparisons['common_expected']}")
    if comparable != report["overall"]["expected"] or comparable != report["baseline"]["overall"]["expected"]:
        print("  Partial comparison. Only cases completed in both runs contribute to the delta.")
    for key, label in (("frozen", "Frozen"), ("cascading", "Cascading"), ("overall", "Total")):
        pair = comparisons[key]
        if pair["comparable"]:
            print(f"  {label:10} {pair['baseline_passed']} -> {pair['current_passed']} "
                  f"of {pair['comparable']} ({pair['passed_delta']:+d} passed)")
    for row in report["results"]:
        previous = baseline_rows.get(row["case_id"])
        current = row["status"]
        if previous in {"failed", "passed"} and current in {"failed", "passed"} and previous != current:
            print(f"  {row['case_id']:42} {previous} -> {current}")


def action_eval_manage(path: Path | None = None) -> None:
    path = path or choose_run("eval")
    if not path:
        return
    state = path / "state.json"
    if not state.is_file():
        print("No Daytona state was saved for this run.")
        return
    while True:
        print(f"\n{path.name}  {read_run(path).get('label', '')}")
        print("  1) Status\n  2) Fetch\n  3) Fetch and delete these sandboxes\n"
              "  4) Score this run\n  5) Compare against another run\n"
              "  6) Stop this run's Modal deployment\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        if choice == "6":
            deployment = read_run(path).get("deployment", "")
            if not deployment or Path(deployment).name != deployment:
                print("No Modal deployment is linked to this run. Use the infrastructure menu.")
                continue
            app = read_run(RUN_ROOT / "serve" / deployment).get("app", "")
            binary = modal_bin()
            if app and binary and ask(f"Stop Modal deployment {app}? [y/N]", "N").lower() in {"y", "yes"}:
                run_argv([binary, "app", "stop", app], cwd=REPO_ROOT)
            continue
        if choice == "4":
            render_eval_report(state)
            continue
        if choice == "5":
            print("Choose the baseline run.")
            baseline = choose_run("eval")
            if not baseline or not (baseline / "state.json").is_file():
                print("Select a run with saved Daytona state.")
                continue
            render_eval_report(state, baseline / "state.json")
            continue
        modes = {"1": "status", "2": "fetch", "3": "fetch"}
        if choice not in modes or not ensure_eval_credentials():
            continue
        argv = ["parallel_runner.py", "--mode", modes[choice], "--state-file", str(state), "--yes"]
        if modes[choice] == "fetch":
            argv.append("--no-merge-sft")
        if choice == "3":
            if ask("Delete this run's sandboxes after fetch? [y/N]", "N").lower() not in {"y", "yes"}:
                continue
            argv.append("--delete-sandboxes")
        run_py(argv)


def menu_daytona() -> None:
    while True:
        header("Daytona evaluation")
        print("  1) Launch combined 40-case eval\n  2) Launch frozen 30-case eval\n"
              "  3) Launch 10 cascading cases\n  4) Manage or compare saved runs\n"
              "  5) Legacy sandbox status\n  6) Legacy sandbox fetch\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        try:
            catalogs = {"1": "eval", "2": "frozen", "3": "cascading"}
            if choice in catalogs:
                action_eval_detach(catalog=catalogs[choice])
            elif choice == "4":
                action_eval_manage()
            elif choice == "5":
                run_py(["setup_and_run.py", "--status", "--yes"])
            elif choice == "6":
                run_py(["setup_and_run.py", "--fetch", "--yes"])
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            print(f"\nEval action interrupted: {exc}")
        pause()


def menu_teacher() -> None:
    while True:
        header()
        print(
            """
  Teacher / gym data
  1) Smoke — OpenAI + Mistral Ready/HTTP200
  2) Pilot — 5 hard OpenAI (detach)
  3) Pilot — 5 hard Mistral (detach)
  4) EXTRA300 SPLIT — g101–400 overnight (30 boxes)
  5) Full split — 20 OpenAI hard + 80 Mistral

  0) Back
"""
        )
        choice = ask("Choose", "0")
        if choice in {"0", "b", "B"}:
            return
        actions = {
            "1": ["setup_and_run.py", "--smoke", "--yes"],
            "2": [
                "setup_and_run.py",
                "--pilot",
                "--pilot-count",
                "5",
                "--openai",
                "--yes",
            ],
            "3": [
                "setup_and_run.py",
                "--pilot",
                "--pilot-count",
                "5",
                "--mistral",
                "--yes",
            ],
            "4": [
                "setup_and_run.py",
                "--extra300-split",
                "--yes",
                "--parallel-sandboxes",
                "30",
            ],
            "5": [
                "setup_and_run.py",
                "--full-split",
                "--yes",
                "--parallel-sandboxes",
                "10",
            ],
        }
        if choice not in actions:
            print("  Invalid.")
            pause()
            continue
        try:
            run_py(actions[choice])
        except KeyboardInterrupt:
            print("\n(interrupted)")
        pause()


# ── Suggested LoRA path ──────────────────────────────────────────────


def ensure_eval_credentials(*, update: bool = False) -> bool:
    values = read_dotenv()
    missing = {
        "DAYTONA_API_KEY": "Create a key at https://app.daytona.io/dashboard/keys.",
        "WHITECIRCLE_API_KEY": (
            "Create an API key in White Circle. See "
            "https://whitecircle.com/docs/latest/first-steps/introduction."
        ),
        "WHITECIRCLE_ENVIRONMENT_ID": (
            "Copy the ID from the White Circle Environments page. See "
            "https://whitecircle.com/docs/latest/first-steps/environments."
        ),
    }
    updates: dict[str, str] = {}
    for name, instructions in missing.items():
        current = (values.get(name) or os.environ.get(name) or "").strip()
        if current and not update:
            continue
        print(instructions)
        blank = "blank keeps current value" if current else "blank goes back"
        value = getpass(f"Paste {name} (hidden, {blank}): ").strip()
        if value:
            updates[name] = value
        elif not current:
            print("Setup paused. The evaluation has not started.")
            return False
    key_name = "WHITECIRCLE_API_KEY"
    key = updates.get(key_name) or values.get(key_name) or os.environ.get(key_name, "")
    region = {"wceu": "eu", "wcus": "us"}.get(key.partition("-")[0])
    if key_name in updates and region:
        updates["WHITECIRCLE_REGION"] = region
    elif not values.get("WHITECIRCLE_REGION"):
        selected_region = os.environ.get("WHITECIRCLE_REGION") or region
        if selected_region:
            updates["WHITECIRCLE_REGION"] = selected_region
    if updates:
        set_env_keys(updates)
    return True


def ensure_daytona_snapshot() -> bool:
    try:
        from daytona import DaytonaNotFoundError
    except ImportError as exc:
        raise ValueError("Install the gym requirements in this Python environment first.") from exc

    from setup_and_run import SNAPSHOT_NAME, build_daytona_client

    client = build_daytona_client(read_dotenv())
    try:
        snapshot = client.v0.snapshot.get(SNAPSHOT_NAME)
    except DaytonaNotFoundError:
        snapshot = None
    finally:
        client.close()
    if snapshot is not None:
        phase = getattr(snapshot.state, "value", snapshot.state)
        if str(phase).lower() == "active":
            return True
        print(f"Daytona snapshot {SNAPSHOT_NAME} is {phase}. Wait until it is active and start again.")
        return False
    print(f"Daytona needs the {SNAPSHOT_NAME} snapshot to provision the Kubernetes sandboxes.")
    if ask("Build the snapshot now? [y/N]", "N").lower() not in {"y", "yes"}:
        return False
    return run_py(["setup_and_run.py", "--mode", "1", "--yes"]) == 0


def ensure_modal_secrets() -> bool:
    try:
        import modal
    except ImportError as exc:
        raise ValueError("Install modal in this Python environment and run modal setup.") from exc

    if not modal_bin():
        print("Install the Modal CLI and sign in with modal setup. See https://modal.com/docs/guide/getting-started.")
        return False
    for name, env_key in (("huggingface-secret", "HF_TOKEN"), ("vllm-api-secret", "VLLM_API_KEY")):
        try:
            modal.Secret.from_name(name).hydrate()
            continue
        except modal.exception.NotFoundError:
            pass
        except modal.exception.AuthError:
            print("Sign in to the correct Modal workspace with modal setup, then start again.")
            return False
        if env_key == "HF_TOKEN":
            print("Create a read token at https://huggingface.co/settings/tokens with access to the adapter and Gemma.")
            value = getpass("Paste Hugging Face token (hidden, blank to go back): ").strip()
            if not value:
                return False
        else:
            print("The serving key is a shared secret for vLLM and Daytona. You can choose it or generate one here.")
            if ask("Create the vllm-api-secret in this Modal workspace? [y/N]", "N").lower() not in {"y", "yes"}:
                return False
            value = getpass("Paste a serving key (hidden, blank to generate): ").strip() or token_urlsafe(32)
        modal.Secret.objects.create(name, {env_key: value})
        print(f"Created {name} in the current Modal workspace.")
        if env_key == "VLLM_API_KEY":
            set_env_keys({env_key: value})
    return True


def show_eval_progress(state: Path, *, repeat: bool) -> None:
    from parallel_runner import status_all_parallel
    from setup_and_run import load_or_prompt_env

    values = load_or_prompt_env(interactive=False)
    try:
        while True:
            tick = time.monotonic()
            status = status_all_parallel(values, state_path=state, quiet=True, backup_artifacts=True)
            if repeat:
                clear()
            episodes = status["episodes"]
            print(f"\n{state.parent.name}  {datetime.now().strftime('%H:%M:%S')}")
            print(
                f"Daytona launched {status['launched_workers']}/{status['expected_workers']} "
                f"| Running {status['running']} | Reports ready {status['ready_workers']} | "
                f"Launch {status.get('launch_status') or 'unknown'}"
            )
            print(
                f"Cases complete {episodes['completed']}/{episodes['total']} "
                f"| Passed {episodes['passed']} | Failed {episodes['failed']} "
                f"| Startup failed {episodes['startup_failed']}"
            )
            print(f"Workers with errors {status['errors']} | Gone {status['gone']}")
            for worker in status["workers"]:
                print(
                    f"  {worker.get('sandbox_id', '')[:8]}  {worker.get('phase', 'unknown'):15} "
                    f"{worker.get('completed') or 0}/{worker.get('total') or len(worker.get('faults') or [])} "
                    f"{worker.get('current') or worker.get('current_fault') or ''}"
                )
            finished = status.get("all_reports_ready")
            terminal = (
                status.get("launch_status") in {"partial", "complete"}
                and not status["running"]
                and not status["unknown"]
                and status["ready_workers"] + status["gone"] >= status["launched_workers"]
            )
            if finished:
                print("Reports are ready. Go to Results and cleanup to fetch and score them.")
                return
            if terminal:
                print("No active workers remain. Check Results and cleanup for available artifacts.")
                return
            if not repeat:
                return
            print(f"Refresh every {WATCH_SECONDS}s. Ctrl+C returns to the menu.", flush=True)
            time.sleep(max(0, WATCH_SECONDS - (time.monotonic() - tick)))
    except KeyboardInterrupt:
        print("\nReturned to the menu. The selected evaluation is still detached.")


def menu_run_feed(path: Path | None = None) -> None:
    path = path or choose_run("eval")
    if not path:
        return
    state = path / "state.json"
    if not state.is_file():
        print("No Daytona state is available for this run.")
        return
    while True:
        print(f"\n{path.name}")
        print("  1) Observe now\n  2) Observe every 15 seconds\n  3) Results and cleanup\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        if choice in {"1", "2"}:
            if ensure_eval_credentials():
                show_eval_progress(state, repeat=choice == "2")
        elif choice == "3":
            action_eval_manage(path)


def run_guided_eval() -> None:
    print("\n40 cases: 30 frozen + 10 cascading. The default of 8 sandboxes gives each 5 distinct cases.")
    print("The wizard verifies the Modal endpoint before starting any evaluation sandbox.")
    if not ensure_eval_credentials() or not ensure_daytona_snapshot():
        return
    print("  1) Deploy an adapter on Modal\n  2) Reuse or retry a saved Modal deployment\n  0) Back")
    choice = ask("Serving", "1")
    if choice == "1":
        if not ensure_modal_secrets():
            return
        deployment = action_modal_deploy(default_gpu="B200")
    elif choice == "2":
        deployment = choose_run("serve")
    else:
        return
    if not deployment:
        return
    record = read_run(deployment)
    if not record["url"] and not recover_serve_endpoint(deployment, record):
        binary = modal_bin()
        if not binary or ask(f"Retry deployment {record['app']}? [y/N]", "N").lower() not in {"y", "yes"}:
            return
        if not deploy_modal_record(deployment, record, binary=binary):
            return
    print("Running the authenticated Modal smoke test.")
    if not smoke_and_select(record, model=record["alias"], guided=True):
        print("Resolve the smoke failure, then reuse the saved deployment to try again.")
        return
    path = action_eval_detach(catalog="eval", deployment=deployment)
    if path:
        menu_run_feed(path)


def menu_infrastructure() -> None:
    while True:
        header("Modal and Daytona setup")
        print("  1) Serve a Hugging Face adapter on Modal\n  2) Modal LoRA training\n"
              "  3) Build the Daytona snapshot\n  4) Teacher / gym data\n"
              "  5) Advanced Daytona eval\n  6) Update eval credentials\n  0) Back")
        choice = ask("Choose", "0")
        if choice == "0":
            return
        if choice == "1":
            menu_modal()
        elif choice == "2":
            menu_training()
        elif choice == "3":
            if ensure_eval_credentials() and ask("Build the Daytona snapshot? [y/N]", "N").lower() in {"y", "yes"}:
                run_py(["setup_and_run.py", "--mode", "1", "--yes"])
                pause()
        elif choice == "4":
            menu_teacher()
        elif choice == "5":
            menu_daytona()
        elif choice == "6":
            ensure_eval_credentials(update=True)
            pause()


def main() -> int:
    actions = {
        "1": run_guided_eval,
        "2": menu_run_feed,
        "3": action_eval_manage,
        "4": menu_infrastructure,
    }
    while True:
        header()
        print("  1) Run the 40-case eval\n  2) Observe a run\n"
              "  3) Results and cleanup\n  4) Infrastructure and training\n  0) Quit")
        choice = ask("Choose", "0")
        if choice in {"0", "q", "Q", "b", "B"}:
            print("Bye.")
            return 0
        action = actions.get(choice)
        if not action:
            continue
        try:
            action()
        except KeyboardInterrupt:
            print("\nReturned to the menu.")
        except (ValueError, SystemExit, OSError) as exc:
            print(f"\nAction stopped: {exc}")
            pause()
        except Exception as exc:
            print(f"\nAction failed ({type(exc).__name__}). Check the selected service credentials and logs.")
            pause()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if len(sys.argv) == 3 and sys.argv[1] == "--training-worker":
        raise SystemExit(train_worker(Path(sys.argv[2])))
    raise SystemExit(main())
