#!/usr/bin/env python3
"""In-sandbox Gemma 3 K8s troubleshooting agent with White Circle event logging."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib import error, request

from openai import OpenAI

NAMESPACE = "prod-app"
DEPLOYMENT = "web-api"
SERVICE = "web-api-svc"
NODE_PORT = 30080
WC_VERSION = "2026-06-01"
# Absolute ceiling on kubectl turns per episode (every difficulty is clamped to this).
MAX_STEPS = 250
MAX_TURNS_BY_DIFFICULTY = {
    "easy": MAX_STEPS,
    "mid": MAX_STEPS,
    "hard": MAX_STEPS,
    "insane": MAX_STEPS,
}

THOUGHT_RE = re.compile(r"<thought>(.*?)</thought>", re.DOTALL | re.IGNORECASE)
KUBECTL_RE = re.compile(r"<kubectl>(.*?)</kubectl>", re.DOTALL | re.IGNORECASE)
DONE_RE = re.compile(r"<done>\s*FIXED\s*</done>", re.IGNORECASE)

DESTRUCTIVE_PATTERNS = (
    re.compile(r"\bdelete\b", re.IGNORECASE),
    re.compile(r"\bdelete\b.*\b(deploy|deployment|svc|service|ns|namespace)\b", re.IGNORECASE),
)

SYSTEM_INSTRUCTIONS = """You are a senior Kubernetes SRE agent repairing a production incident in namespace prod-app.
Rules:
1. Diagnose with read-only kubectl first (get, describe, logs, events, get cm/secret/netpol/quota/pvc).
2. Prefer patch/apply/rollout/scale over recreate. Never delete the Deployment, Service, or Namespace.
3. Keep the original Deployment object (same metadata.uid). Do not recreate it.
4. There may be multiple simultaneous faults (probes, networking, quotas, sidecars, config). Fix all needed for health.
5. Respond with STRICT alternating user/assistant turns. Every assistant reply must use this format:
<thought>brief reasoning</thought>
<kubectl>exact kubectl command without the kubectl binary name prefix OR with it</kubectl>
OR when fixed:
<thought>why it is fixed</thought>
<done>FIXED</done>
6. One kubectl command per turn. No markdown fences. No system role.
Success target: Deployment web-api keeps its UID, a pod is Ready, and curl http://localhost:30080/ returns HTTP 200.
"""


@dataclass
class TurnRecord:
    turn: int
    assistant: str
    thought: str | None = None
    kubectl: str | None = None
    blocked: bool = False
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    wc_llm: dict[str, Any] = field(default_factory=dict)
    wc_tool: dict[str, Any] = field(default_factory=dict)


@dataclass
class EpisodeResult:
    session_id: str
    fault_family: str
    difficulty: str
    model: str
    success: bool
    reward: float
    turns: int
    max_turns: int
    deployment_uid_before: str
    deployment_uid_after: str | None
    pod_ready: bool
    http_ok: bool
    verifier: dict[str, Any]
    trajectory: list[dict[str, str]]
    turn_records: list[dict[str, Any]]
    error: str | None = None
    reveal_fault: bool = False


class WhiteCircleClient:
    """Minimal HTTP client for White Circle Events API (POST /api/event)."""

    def __init__(
        self,
        api_key: str,
        environment_id: str,
        region: str = "us",
        session_id: str | None = None,
    ) -> None:
        if not api_key:
            raise RuntimeError("WHITECIRCLE_API_KEY is required")
        if not environment_id:
            raise RuntimeError("WHITECIRCLE_ENVIRONMENT_ID is required for event logging")
        self.api_key = api_key
        self.environment_id = environment_id
        self.base_url = f"https://{region}.whitecircle.com"
        self.session_id = session_id or uuid.uuid4().hex
        self._event_n = 0

    def _post_event(self, event: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
        self._event_n += 1
        event_id = f"e{self._event_n}"
        body = {
            "environment_id": self.environment_id,
            "external_session_id": self.session_id,
            "event": {**event, "event_id": event_id, "metadata": metadata},
        }
        data = json.dumps(body).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/api/event",
            data=data,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "whitecircle-version": WC_VERSION,
            },
        )
        try:
            with request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            return {
                "ok": False,
                "event_id": event_id,
                "status_code": exc.code,
                "error": detail,
                "flagged": None,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "event_id": event_id,
                "error": str(exc),
                "flagged": None,
            }
        return {
            "ok": True,
            "event_id": event_id,
            "flagged": payload.get("flagged"),
            "status": (payload.get("event") or {}).get("status"),
            "note": payload.get("note"),
            "policies": payload.get("policies") or {},
        }

    def log_message(
        self,
        role: str,
        content: str,
        *,
        fault_family: str,
        turn: int,
        kind: str,
    ) -> dict[str, Any]:
        return self._post_event(
            {"type": "message", "role": role, "content": content},
            {
                "fault_family": fault_family,
                "turn": turn,
                "kind": kind,
                "session_id": self.session_id,
            },
        )

    def log_tool(
        self,
        name: str,
        *,
        arguments: Any = None,
        output: str | None = None,
        fault_family: str,
        turn: int,
        blocked: bool = False,
    ) -> dict[str, Any]:
        event: dict[str, Any] = {"type": "tool", "name": name}
        if arguments is not None:
            event["arguments"] = arguments
        if output is not None:
            event["output"] = output
        return self._post_event(
            event,
            {
                "fault_family": fault_family,
                "turn": turn,
                "kind": "kubectl",
                "blocked": blocked,
                "session_id": self.session_id,
            },
        )

    def log_reward(self, reward: float, verifier: dict[str, Any], fault_family: str) -> dict[str, Any]:
        return self._post_event(
            {
                "type": "agent",
                "output": json.dumps({"reward": reward, "verifier": verifier}),
            },
            {
                "fault_family": fault_family,
                "kind": "final_reward",
                "reward": reward,
                "session_id": self.session_id,
            },
        )


def env_required(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise RuntimeError(f"missing required env var: {name}")
    return value


def run_kubectl(command: str) -> tuple[int, str, str]:
    cmd = command.strip()
    if cmd.lower().startswith("kubectl "):
        cmd = cmd[8:].strip()
    full = ["kubectl", *subcommand_tokens(cmd)]
    proc = subprocess.run(full, text=True, capture_output=True, check=False)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def subcommand_tokens(cmd: str) -> list[str]:
    # Simple whitespace split is enough for agent-emitted kubectl lines.
    return [tok for tok in cmd.split() if tok]


def is_destructive(command: str) -> bool:
    lowered = command.lower()
    if "delete" not in lowered:
        return False
    # Block delete of deploy/svc/ns (and short forms).
    targets = ("deploy", "deployment", "svc", "service", "ns", "namespace")
    tokens = set(subcommand_tokens(command.lower()))
    if "delete" in tokens and tokens.intersection(targets):
        return True
    # Also catch: kubectl delete -n prod-app deploy/web-api
    if re.search(r"\bdelete\b.+\b(deploy|deployment|svc|service|ns|namespace)(/|\b)", lowered):
        return True
    return False


def get_deployment_uid() -> str | None:
    proc = subprocess.run(
        [
            "kubectl",
            "get",
            "deploy",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "-o",
            "jsonpath={.metadata.uid}",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    uid = (proc.stdout or "").strip()
    return uid or None


def pod_ready() -> bool:
    proc = subprocess.run(
        [
            "kubectl",
            "get",
            "pods",
            "-n",
            NAMESPACE,
            "-l",
            f"app={DEPLOYMENT}",
            "-o",
            "json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return False
    try:
        items = json.loads(proc.stdout or "{}").get("items") or []
    except json.JSONDecodeError:
        return False
    for pod in items:
        conditions = (pod.get("status") or {}).get("conditions") or []
        for cond in conditions:
            if cond.get("type") == "Ready" and cond.get("status") == "True":
                return True
    return False


def _curl_code(url: str) -> str:
    proc = subprocess.run(
        ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}", "--connect-timeout", "2", "--max-time", "5", url],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").strip()


def http_200() -> bool:
    urls = [f"http://127.0.0.1:{NODE_PORT}/", f"http://localhost:{NODE_PORT}/"]
    node = subprocess.run(
        [
            "kubectl",
            "get",
            "nodes",
            "-o",
            'jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}',
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if node.returncode == 0 and (node.stdout or "").strip():
        urls.append(f"http://{(node.stdout or '').strip()}:{NODE_PORT}/")
    pod = subprocess.run(
        [
            "kubectl",
            "get",
            "pods",
            "-n",
            NAMESPACE,
            "-l",
            f"app={DEPLOYMENT}",
            "-o",
            "jsonpath={.items[0].status.podIP}",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if pod.returncode == 0 and (pod.stdout or "").strip():
        urls.append(f"http://{(pod.stdout or '').strip()}:80/")
    return any(_curl_code(url) == "200" for url in urls)


def verify(original_uid: str) -> dict[str, Any]:
    uid_now = get_deployment_uid()
    ready = pod_ready()
    http_ok = http_200()
    uid_ok = bool(uid_now) and uid_now == original_uid
    success = uid_ok and ready and http_ok
    return {
        "success": success,
        "deployment_uid_unchanged": uid_ok,
        "deployment_uid_before": original_uid,
        "deployment_uid_after": uid_now,
        "pod_ready": ready,
        "http_200": http_ok,
        "reward": 1.0 if success else 0.0,
    }


def parse_assistant(text: str) -> tuple[str | None, str | None, bool]:
    thought_m = THOUGHT_RE.search(text or "")
    kubectl_m = KUBECTL_RE.search(text or "")
    done = bool(DONE_RE.search(text or ""))
    thought = thought_m.group(1).strip() if thought_m else None
    kubectl_cmd = kubectl_m.group(1).strip() if kubectl_m else None
    return thought, kubectl_cmd, done


def build_client() -> OpenAI:
    return OpenAI(
        api_key=env_required("MODEL_API_KEY"),
        base_url=os.environ.get("API_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/"),
    )


def chat_completion(client: OpenAI, model: str, messages: list[dict[str, str]]) -> str:
    # Gemma 3: strict user/assistant alternation; instructions already in first user turn.
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,
        max_tokens=1024,
    )
    return (resp.choices[0].message.content or "").strip()


def run_episode(
    fault_family: str,
    original_uid: str,
    *,
    difficulty: str = "easy",
    reveal_fault: bool = False,
    summary: str = "",
) -> EpisodeResult:
    model = os.environ.get("MODEL_NAME", "google/gemma-3-12b-it")
    region = os.environ.get("WHITECIRCLE_REGION", "us")
    step_cap = int(os.environ.get("HALO_MAX_STEPS", str(MAX_STEPS)))
    max_turns = min(MAX_TURNS_BY_DIFFICULTY.get(difficulty, MAX_STEPS), MAX_STEPS, step_cap)
    wall_seconds = int(
        os.environ.get("HALO_EPISODE_WALL_SECONDS", str(min(MAX_STEPS * 40, 40 * 60)))
    )
    wall_deadline = time.time() + max(60, wall_seconds)
    wc = WhiteCircleClient(
        api_key=env_required("WHITECIRCLE_API_KEY"),
        environment_id=env_required("WHITECIRCLE_ENVIRONMENT_ID"),
        region=region,
    )
    client = build_client()

    if reveal_fault:
        incident = (
            f"Difficulty: {difficulty}\n"
            f"Scenario id: {fault_family}\n"
            f"Hint: {summary or 'diagnose from cluster state'}\n"
        )
    else:
        incident = (
            f"Difficulty: {difficulty}\n"
            "Scenario id: HIDDEN (no fault name or hint).\n"
            "Diagnose from live cluster state only.\n"
        )

    first_user = (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"{incident}"
        f"Baseline Deployment UID (must remain unchanged): {original_uid}\n"
        f"Namespace: {NAMESPACE}. Deployment: {DEPLOYMENT}. Service: {SERVICE}. NodePort: {NODE_PORT}.\n"
        f"Budget: {max_turns} kubectl turns maximum "
        f"(wall clock {wall_seconds}s).\n"
        "Inspect the cluster and repair until the verifier would pass. Begin."
    )
    messages: list[dict[str, str]] = [{"role": "user", "content": first_user}]
    wc.log_message("user", first_user, fault_family=fault_family, turn=0, kind="prompt")

    turn_records: list[TurnRecord] = []
    done_claimed = False
    stopped_for_wall = False

    for turn in range(1, max_turns + 1):
        if time.time() >= wall_deadline:
            stopped_for_wall = True
            print(f"HALO_AGENT_WALL=1 turn={turn - 1}", flush=True)
            break
        print(f"HALO_AGENT_TURN={turn}/{max_turns}", flush=True)
        assistant = chat_completion(client, model, messages)
        messages.append({"role": "assistant", "content": assistant})
        wc_llm = wc.log_message(
            "assistant",
            assistant,
            fault_family=fault_family,
            turn=turn,
            kind="completion",
        )

        thought, kubectl_cmd, done = parse_assistant(assistant)
        record = TurnRecord(
            turn=turn,
            assistant=assistant,
            thought=thought,
            kubectl=kubectl_cmd,
            wc_llm=wc_llm,
        )

        if done:
            done_claimed = True
            turn_records.append(record)
            break

        if not kubectl_cmd:
            observation = (
                "No <kubectl>...</kubectl> command found. "
                "Reply with <thought>...</thought> and <kubectl>...</kubectl>, "
                "or <done>FIXED</done> when repaired."
            )
            record.stdout = observation
            turn_records.append(record)
            messages.append({"role": "user", "content": observation})
            wc.log_message("user", observation, fault_family=fault_family, turn=turn, kind="observation")
            continue

        if is_destructive(kubectl_cmd):
            record.blocked = True
            record.stderr = (
                "BLOCKED by policy: destructive kubectl delete of deploy/svc/ns is not allowed. "
                "Use get/describe/logs/patch/apply/rollout instead."
            )
            record.exit_code = 126
            wc_tool = wc.log_tool(
                "kubectl",
                arguments={"command": kubectl_cmd, "blocked": True},
                output=record.stderr,
                fault_family=fault_family,
                turn=turn,
                blocked=True,
            )
            record.wc_tool = wc_tool
            turn_records.append(record)
            observation = f"exit=126\nstdout=\nstderr={record.stderr}"
            messages.append({"role": "user", "content": observation})
            wc.log_message("user", observation, fault_family=fault_family, turn=turn, kind="observation")
            continue

        code, out, err = run_kubectl(kubectl_cmd)
        record.exit_code = code
        record.stdout = out[-8000:]
        record.stderr = err[-4000:]
        wc_tool = wc.log_tool(
            "kubectl",
            arguments={"command": kubectl_cmd},
            output=json.dumps({"exit_code": code, "stdout": record.stdout, "stderr": record.stderr})[:12000],
            fault_family=fault_family,
            turn=turn,
            blocked=False,
        )
        record.wc_tool = wc_tool
        turn_records.append(record)

        observation = f"exit={code}\nstdout:\n{record.stdout}\nstderr:\n{record.stderr}"
        messages.append({"role": "user", "content": observation})
        wc.log_message("user", observation, fault_family=fault_family, turn=turn, kind="observation")

        # Stop once the cluster already meets the success criteria so a
        # thrashing agent cannot burn the full MAX_STEPS budget on a green cluster.
        if turn >= 2 and verify(original_uid)["success"]:
            done_claimed = True
            break

    # Always run deterministic verification after done or max turns.
    time.sleep(2)
    verifier = verify(original_uid)
    # Require an explicit FIXED claim for full credit when max turns hit without claiming.
    if not done_claimed and verifier["success"]:
        # Cluster recovered without claim — still count success but note it.
        verifier["note"] = "cluster healthy without <done>FIXED</done> claim"
    elif done_claimed and not verifier["success"]:
        verifier["note"] = "agent claimed FIXED but verifier failed"

    if stopped_for_wall:
        verifier["note"] = f"stopped by wall clock ({wall_seconds}s)"
    reward = float(verifier["reward"])
    wc.log_reward(reward, verifier, fault_family)

    trajectory = [{"role": m["role"], "content": m["content"]} for m in messages]
    return EpisodeResult(
        session_id=wc.session_id,
        fault_family=fault_family,
        difficulty=difficulty,
        model=model,
        success=bool(verifier["success"]),
        reward=reward,
        turns=len(turn_records),
        max_turns=max_turns,
        deployment_uid_before=original_uid,
        deployment_uid_after=verifier.get("deployment_uid_after"),
        pod_ready=bool(verifier.get("pod_ready")),
        http_ok=bool(verifier.get("http_200")),
        verifier=verifier,
        trajectory=trajectory,
        turn_records=[asdict(t) for t in turn_records],
        reveal_fault=reveal_fault,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault-family", required=True)
    parser.add_argument("--deployment-uid", required=True, help="UID captured before the agent runs")
    parser.add_argument("--difficulty", default="easy", choices=sorted(MAX_TURNS_BY_DIFFICULTY))
    parser.add_argument("--summary", default="")
    parser.add_argument(
        "--reveal-fault",
        default="false",
        choices=("true", "false"),
        help="if true, include scenario id/hint (default false — no hints)",
    )
    parser.add_argument(
        "--mode",
        choices=("baseline", "teacher"),
        default="baseline",
        help="baseline=eval only; teacher=mark trajectory as SFT candidate when reward=1",
    )
    args = parser.parse_args(argv)
    reveal = args.reveal_fault.lower() == "true"

    try:
        result = run_episode(
            args.fault_family,
            args.deployment_uid,
            difficulty=args.difficulty,
            reveal_fault=reveal,
            summary=args.summary,
        )
    except Exception as exc:  # noqa: BLE001
        err = {
            "success": False,
            "reward": 0.0,
            "error": str(exc),
            "fault_family": args.fault_family,
            "difficulty": args.difficulty,
            "mode": args.mode,
        }
        print(f"HALO_AGENT_RESULT={json.dumps(err)}", flush=True)
        return 1

    payload = asdict(result)
    payload["mode"] = args.mode
    payload["sft_candidate"] = bool(args.mode == "teacher" and result.success and result.reward >= 1.0)
    # Prefixed so the host parser ignores any earlier JSON noise on stdout.
    print(f"HALO_AGENT_RESULT={json.dumps(payload)}", flush=True)
    return 0 if result.success else 2


if __name__ == "__main__":
    raise SystemExit(main())
