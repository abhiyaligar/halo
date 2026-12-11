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
MAX_STEPS = 400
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

SYSTEM_INSTRUCTIONS = """You are a senior Kubernetes SRE agent. The workload in namespace prod-app is unhealthy. Repair it.
Rules:
1. Diagnose with read-only kubectl first (get, describe, logs, events, get cm/secret/netpol/quota/pvc).
2. Prefer patch/apply/rollout/scale over recreate. Never delete the Deployment, Service, or Namespace.
3. Keep the original Deployment object (same metadata.uid). Do not recreate it.
4. Fix whatever is needed for health. Do not assume a single root cause.
5. Respond with STRICT alternating user/assistant turns. Every assistant reply must use this format:
<thought>brief reasoning</thought>
<kubectl>exact kubectl command without the kubectl binary name prefix OR with it</kubectl>
OR when fixed (see rule 7):
<thought>why it is fixed — cite the checks you ran</thought>
<done>FIXED</done>
6. One kubectl command per turn. No markdown fences. No system role.
7. FIXED claim policy (mandatory):
   - After you repair, VERIFY with kubectl before claiming FIXED. Check at least:
     (a) Deployment web-api still has the same baseline UID,
     (b) a web-api pod is Ready,
     (c) the service is hosted — HTTP 200 on localhost:30080 (or equivalent NodePort check).
   - Output <done>FIXED</done> ONLY after those checks have been run and the results show everything is correct.
   - Do NOT claim FIXED from a guess, a partial fix, or before you have confirmed Ready + HTTP 200.
   - If anything is still wrong, keep diagnosing/repairing with <kubectl> — never claim FIXED.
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


class CreditExhaustedError(RuntimeError):
    """Provider/billing/quota credits are gone — stop the episode/suite cleanly."""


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
    credit_exhausted: bool = False


def is_credit_exhausted_error(exc: BaseException) -> bool:
    """Detect OpenAI/Mistral/OpenRouter/Daytona-style credit/quota failures."""
    text = str(exc).lower()
    code = ""
    status = None
    body = ""
    for attr in ("code", "type", "status_code", "status"):
        val = getattr(exc, attr, None)
        if val is not None:
            if attr in {"status_code", "status"}:
                status = val
            else:
                code = str(val).lower()
    resp = getattr(exc, "response", None)
    if resp is not None:
        status = status or getattr(resp, "status_code", None)
        try:
            body = str(getattr(resp, "text", "") or "").lower()
        except Exception:  # noqa: BLE001
            body = ""
    blob = f"{code} {text} {body}"
    needles = (
        "insufficient_quota",
        "insufficient_funds",
        "exceeded your current quota",
        "billing_hard_limit",
        "billing hard limit",
        "credit balance is too low",
        "credits exhausted",
        "out of credits",
        "no credits",
        "payment required",
        "budget has been exceeded",
        "spend limit",
        "quota exceeded",
        "quota_exceeded",
        "account_deactivated",
        "billing_hard_limit",
        "billing hard limit",
        "prepay",
        "balance is insufficient",
    )
    if status in {402, 403} and any(
        n in blob for n in ("quota", "credit", "billing", "balance", "payment", "fund")
    ):
        return True
    if status == 429 and any(n in blob for n in ("quota", "insufficient", "billing", "credit")):
        return True
    return any(n in blob for n in needles)


class WhiteCircleClient:
    """White Circle Events API client — one session/run graph per episode.

    Tree shape on the Runs page::

        episode-root
        ├── episode-prompt          (user message)
        ├── turn-1                  (agent parent)
        │   ├── turn-1-message      (assistant message)
        │   ├── turn-1-reasoning    (thought)
        │   ├── turn-1-tool-args    (kubectl arguments)
        │   └── turn-1-tool-out     (kubectl output; call_id + link to args)
        ├── turn-2 …
        └── episode-reward

    external_session_id = run_id = episode id so the whole repair is one group.
    Events must include metadata.halo.product=k8s-sre (see setup_whitecircle.py).
    """

    HALO_PRODUCT = "k8s-sre"

    @staticmethod
    def make_episode_id(fault_family: str) -> str:
        """Stable, readable id: ep-<fault>-<8hex> (WC allows . _ : -)."""
        safe = re.sub(r"[^a-zA-Z0-9._:-]+", "-", fault_family).strip("-")[:48] or "fault"
        return f"ep-{safe}-{uuid.uuid4().hex[:8]}"

    def __init__(
        self,
        api_key: str,
        environment_id: str,
        region: str = "us",
        session_id: str | None = None,
        *,
        fault_family: str = "",
        difficulty: str = "",
        mode: str = "",
        model: str = "",
    ) -> None:
        if not api_key:
            raise RuntimeError("WHITECIRCLE_API_KEY is required")
        if not environment_id:
            raise RuntimeError("WHITECIRCLE_ENVIRONMENT_ID is required for event logging")
        self.api_key = api_key
        self.environment_id = environment_id
        self.base_url = f"https://{region}.whitecircle.com"
        # One id for both session + run so the UI shows a single episode group.
        self.session_id = session_id or self.make_episode_id(fault_family or "episode")
        self.run_id = self.session_id
        self.fault_family = fault_family
        self.difficulty = difficulty
        self.mode = mode
        self.model = model
        self._event_n = 0
        self._last_event_id: str | None = None
        self._episode_root_id: str | None = None
        self._turn_id: str | None = None
        self._turn_n: int = 0
        self._turn_message_id: str | None = None
        self._turn_reasoning_id: str | None = None
        self._turn_tool_args_id: str | None = None
        self._turn_tool_out_id: str | None = None

    def _base_metadata(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "session_id": self.session_id,
            "run_id": self.run_id,
            "episode_id": self.session_id,
            "fault_family": self.fault_family,
            "halo": {
                "product": self.HALO_PRODUCT,
                "difficulty": self.difficulty,
                "mode": self.mode,
                "model": self.model,
                "episode_id": self.session_id,
            },
        }
        if extra:
            # Nested halo merge if caller passes halo=...
            if "halo" in extra and isinstance(extra["halo"], dict):
                meta["halo"] = {**meta["halo"], **extra["halo"]}
                extra = {k: v for k, v in extra.items() if k != "halo"}
            meta.update(extra)
        return meta

    def _post_event(
        self,
        event: dict[str, Any],
        metadata: dict[str, Any],
        *,
        parent_event_id: str | None = None,
        event_id: str | None = None,
        root: bool = False,
    ) -> dict[str, Any]:
        self._event_n += 1
        eid = event_id or f"e{self._event_n}"
        if root:
            parent = None
        elif parent_event_id is not None:
            parent = parent_event_id or None
        else:
            parent = self._last_event_id
        event_body: dict[str, Any] = {
            **event,
            "event_id": eid,
            "run_id": self.run_id,
            "external_session_id": self.session_id,
            "metadata": self._base_metadata(metadata),
        }
        if parent:
            event_body["parent_event_id"] = parent
        # Top-level ids are what the Runs UI groups on; also set on the Event.
        body = {
            "environment_id": self.environment_id,
            "external_session_id": self.session_id,
            "run_id": self.run_id,
            "event": event_body,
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
                "event_id": eid,
                "status_code": exc.code,
                "error": detail,
                "flagged": None,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "event_id": eid,
                "error": str(exc),
                "flagged": None,
            }
        self._last_event_id = eid
        return {
            "ok": True,
            "event_id": eid,
            "flagged": payload.get("flagged"),
            "status": (payload.get("event") or {}).get("status"),
            "note": payload.get("note"),
            "policies": payload.get("policies") or {},
        }

    def begin_episode(self) -> dict[str, Any]:
        """Root agent node for the episode — all turns hang under this."""
        eid = "episode-root"
        row = self._post_event(
            {
                "type": "agent",
                "state": json.dumps(
                    {
                        "phase": "episode",
                        "episode_id": self.session_id,
                        "fault_family": self.fault_family,
                        "difficulty": self.difficulty,
                        "mode": self.mode,
                        "model": self.model,
                    }
                ),
            },
            {"kind": "episode_root", "fault_family": self.fault_family, "turn": 0},
            event_id=eid,
            root=True,
        )
        self._episode_root_id = eid
        self._last_event_id = eid
        return row

    def begin_turn(self, turn: int) -> dict[str, Any]:
        """Open a turn parent. Children: message / reasoning / tool-args / tool-out."""
        self._turn_n = turn
        self._turn_id = f"turn-{turn}"
        self._turn_message_id = None
        self._turn_reasoning_id = None
        self._turn_tool_args_id = None
        self._turn_tool_out_id = None
        return self._post_event(
            {
                "type": "agent",
                "state": json.dumps(
                    {
                        "phase": "turn",
                        "turn": turn,
                        "episode_id": self.session_id,
                        "children": [
                            "message",
                            "reasoning",
                            "tool-args",
                            "tool-out",
                        ],
                    }
                ),
            },
            {
                "kind": "turn_parent",
                "fault_family": self.fault_family,
                "turn": turn,
            },
            parent_event_id=self._episode_root_id or self._last_event_id,
            event_id=self._turn_id,
        )

    def log_message(
        self,
        role: str,
        content: str,
        *,
        fault_family: str,
        turn: int,
        kind: str,
    ) -> dict[str, Any]:
        """Message child under the current turn (or episode root for the initial prompt)."""
        if role == "assistant" and self._turn_id:
            parent = self._turn_id
            eid = f"turn-{turn}-message"
        elif turn == 0 or kind == "prompt":
            parent = self._episode_root_id
            eid = "episode-prompt"
        else:
            # Observations / Not Fixed — still under the open turn when possible.
            parent = self._turn_id or self._episode_root_id or self._last_event_id
            eid = f"turn-{turn or self._turn_n}-{kind or 'user'}-{self._event_n + 1}"

        row = self._post_event(
            {"type": "message", "role": role, "content": content},
            {
                "fault_family": fault_family or self.fault_family,
                "turn": turn,
                "kind": kind,
                "slot": "message",
            },
            parent_event_id=parent,
            event_id=eid,
        )
        if role == "assistant":
            self._turn_message_id = row.get("event_id")
        return row

    def log_reasoning(
        self,
        content: str,
        *,
        fault_family: str,
        turn: int,
    ) -> dict[str, Any]:
        """Reasoning child under the turn parent (sibling of message / tool slots)."""
        if not (content or "").strip():
            return {"ok": True, "skipped": True, "flagged": None}
        eid = f"turn-{turn}-reasoning"
        row = self._post_event(
            {"type": "reasoning", "content": content.strip()},
            {
                "fault_family": fault_family or self.fault_family,
                "turn": turn,
                "kind": "thought",
                "slot": "reasoning",
            },
            parent_event_id=self._turn_id or self._last_event_id,
            event_id=eid,
        )
        self._turn_reasoning_id = row.get("event_id")
        return row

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
        """Tool-args and tool-out as separate siblings under the turn parent."""
        call_id = f"kubectl-turn-{turn}"
        turn_parent = self._turn_id or self._last_event_id
        meta_base = {
            "fault_family": fault_family or self.fault_family,
            "turn": turn,
            "blocked": blocked,
        }
        results: list[dict[str, Any]] = []

        if arguments is not None:
            args_id = f"turn-{turn}-tool-args"
            row_args = self._post_event(
                {
                    "type": "tool",
                    "name": name,
                    "arguments": arguments,
                    "call_id": call_id,
                },
                {**meta_base, "kind": "kubectl", "slot": "tool-args"},
                parent_event_id=turn_parent,
                event_id=args_id,
            )
            self._turn_tool_args_id = args_id
            results.append(row_args)

        if output is not None:
            out_id = f"turn-{turn}-tool-out"
            # Parent = turn (sibling slot). Link + call_id pair it with tool-args.
            event: dict[str, Any] = {
                "type": "tool",
                "name": name,
                "output": output,
                "call_id": call_id,
            }
            if self._turn_tool_args_id:
                event["links"] = [{"event_id": self._turn_tool_args_id}]
            row_out = self._post_event(
                event,
                {**meta_base, "kind": "kubectl_output", "slot": "tool-out"},
                parent_event_id=turn_parent,
                event_id=out_id,
            )
            self._turn_tool_out_id = out_id
            results.append(row_out)

        if not results:
            results.append(
                self._post_event(
                    {"type": "tool", "name": name, "call_id": call_id},
                    {**meta_base, "kind": "kubectl", "slot": "tool-args"},
                    parent_event_id=turn_parent,
                    event_id=f"turn-{turn}-tool-args",
                )
            )
        for row in results:
            if row.get("flagged"):
                return {**row, "wc_parts": results}
        return {**results[0], "wc_parts": results}

    def log_reward(self, reward: float, verifier: dict[str, Any], fault_family: str) -> dict[str, Any]:
        return self._post_event(
            {
                "type": "agent",
                "output": json.dumps(
                    {
                        "reward": reward,
                        "verifier": verifier,
                        "episode_id": self.session_id,
                        "fixed_verified": bool(verifier.get("fixed_verified")),
                        "pod_healthy": bool(
                            verifier.get("pod_healthy") or verifier.get("pod_ready")
                        ),
                        "hosted": bool(verifier.get("hosted") or verifier.get("http_200")),
                    }
                ),
            },
            {
                "fault_family": fault_family or self.fault_family,
                "kind": "final_reward",
                "slot": "reward",
                "reward": reward,
                "fixed_verified": bool(verifier.get("fixed_verified")),
            },
            parent_event_id=self._episode_root_id or self._last_event_id,
            event_id="episode-reward",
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
    """Hosted check via Service NodePort only (not pod IP — that bypasses selectors)."""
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
    return any(_curl_code(url) == "200" for url in urls)


def verify(original_uid: str) -> dict[str, Any]:
    """Hard post-fix checks: Deployment UID + pod healthy + hosted (NodePort HTTP 200)."""
    uid_now = get_deployment_uid()
    ready = pod_ready()
    hosted = http_200()
    uid_ok = bool(uid_now) and uid_now == original_uid
    success = uid_ok and ready and hosted
    return {
        "success": success,
        "deployment_uid_unchanged": uid_ok,
        "deployment_uid_before": original_uid,
        "deployment_uid_after": uid_now,
        "pod_ready": ready,
        "pod_healthy": ready,
        "hosted": hosted,
        "http_200": hosted,
        "reward": 1.0 if success else 0.0,
    }


# Max times the agent may claim <done>FIXED</done> and fail hard checks.
# Each failure gets a "Not Fixed" prompt; after this many, the episode stops.
MAX_FALSE_FIXED_CLAIMS = 2


def not_fixed_prompt(verifier: dict[str, Any], *, attempt: int, max_attempts: int) -> str:
    """User observation after a failed FIXED claim — no root-cause hints."""
    return (
        "Not Fixed.\n"
        "Hard check failed after your <done>FIXED</done> claim:\n"
        f"- pod_healthy (Ready): {bool(verifier.get('pod_healthy') or verifier.get('pod_ready'))}\n"
        f"- hosted (HTTP 200 on NodePort): {bool(verifier.get('hosted') or verifier.get('http_200'))}\n"
        f"- deployment UID unchanged: {bool(verifier.get('deployment_uid_unchanged'))}\n"
        f"False FIXED claims used: {attempt}/{max_attempts}. "
        "Continue diagnosing with one kubectl command, then claim FIXED again only when repaired."
    )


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
    provider = (os.environ.get("PROVIDER") or "").strip().lower()
    base = (os.environ.get("API_BASE_URL") or "").lower()
    # Native OpenAI (incl. gpt-5 / gpt-6.x): max_completion_tokens; others keep max_tokens.
    use_openai_native = provider == "openai" or "api.openai.com" in base
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
    }
    if use_openai_native:
        # gpt-5/gpt-6.x: no custom temperature; use max_completion_tokens + 30m cache.
        kwargs["max_completion_tokens"] = 1024
        kwargs["prompt_cache_options"] = {"ttl": "30m"}
    else:
        kwargs["temperature"] = 0.2
        kwargs["max_tokens"] = 1024

    def _create(payload: dict[str, Any]):
        try:
            return client.chat.completions.create(**payload)
        except Exception as exc:  # noqa: BLE001
            if is_credit_exhausted_error(exc):
                raise CreditExhaustedError(
                    f"LLM credits/quota exhausted ({provider or 'provider'}): {exc}"
                ) from exc
            raise

    try:
        resp = _create(kwargs)
    except CreditExhaustedError:
        raise
    except Exception as first_exc:
        msg = str(first_exc).lower()
        retry = dict(kwargs)
        changed = False
        # Older SDKs / proxies: drop cache options.
        if "prompt_cache_options" in retry and (
            "prompt_cache" in msg or "unexpected" in msg or "unknown" in msg
        ):
            retry.pop("prompt_cache_options", None)
            changed = True
        # gpt-5/6 reject non-default temperature.
        if "temperature" in retry and "temperature" in msg:
            retry.pop("temperature", None)
            changed = True
        # Some models reject max_tokens; flip to max_completion_tokens (and vice versa).
        if "max_tokens" in msg and "max_completion_tokens" in msg:
            if "max_tokens" in retry:
                retry["max_completion_tokens"] = retry.pop("max_tokens")
                changed = True
            elif "max_completion_tokens" in retry:
                retry["max_tokens"] = retry.pop("max_completion_tokens")
                changed = True
        if changed:
            try:
                resp = _create(retry)
                return (resp.choices[0].message.content or "").strip()
            except CreditExhaustedError:
                raise
            except Exception:
                raise first_exc from first_exc
        raise
    return (resp.choices[0].message.content or "").strip()


def run_episode(
    fault_family: str,
    original_uid: str,
    *,
    difficulty: str = "easy",
    reveal_fault: bool = False,
    summary: str = "",
    mode: str = "baseline",
) -> EpisodeResult:
    model = os.environ.get("MODEL_NAME", "google/gemma-3-12b-it")
    region = os.environ.get("WHITECIRCLE_REGION", "us")
    step_cap = int(os.environ.get("HALO_MAX_STEPS", str(MAX_STEPS)))
    max_turns = min(MAX_TURNS_BY_DIFFICULTY.get(difficulty, MAX_STEPS), MAX_STEPS, step_cap)
    wall_seconds = int(
        os.environ.get("HALO_EPISODE_WALL_SECONDS", str(min(MAX_STEPS * 40, 80 * 60)))
    )
    wall_deadline = time.time() + max(60, wall_seconds)
    agent_mode = (mode or "baseline").strip() or "baseline"
    wc = WhiteCircleClient(
        api_key=env_required("WHITECIRCLE_API_KEY"),
        environment_id=env_required("WHITECIRCLE_ENVIRONMENT_ID"),
        region=region,
        fault_family=fault_family,
        difficulty=difficulty,
        mode=agent_mode,
        model=model,
    )
    print(f"HALO_WC_EPISODE={wc.session_id}", flush=True)
    client = build_client()
    wc.begin_episode()

    # Default path (reveal_fault=false): no scenario id, no summary, no root-cause hints.
    if reveal_fault:
        brief = (
            f"Difficulty: {difficulty}\n"
            f"Scenario id: {fault_family}\n"
            f"Hint: {summary or 'diagnose from cluster state'}\n"
        )
    else:
        brief = ""

    first_user = (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"{brief}"
        f"Baseline Deployment UID (must remain unchanged): {original_uid}\n"
        f"Namespace: {NAMESPACE}. Deployment: {DEPLOYMENT}. Service: {SERVICE}. NodePort: {NODE_PORT}.\n"
        f"Budget: {max_turns} kubectl turns maximum "
        f"(wall clock {wall_seconds}s).\n"
        "Inspect the live cluster and repair until healthy. "
        "Claim <done>FIXED</done> only after you have checked Ready + HTTP 200 "
        "and confirmed the Deployment UID is unchanged. Begin."
    )
    messages: list[dict[str, str]] = [{"role": "user", "content": first_user}]
    wc.log_message("user", first_user, fault_family=fault_family, turn=0, kind="prompt")

    turn_records: list[TurnRecord] = []
    done_claimed = False
    fixed_verified = False
    false_fixed_claims = 0
    stopped_for_wall = False
    stopped_false_fixed_cap = False
    credit_error: str | None = None
    last_claim_verifier: dict[str, Any] | None = None
    # Nudge once when NodePort is already green so the agent can claim FIXED
    # (no auto-reward — still requires <done>FIXED</done> + hard check).
    verifier_green_nudge_sent = False

    for turn in range(1, max_turns + 1):
        if time.time() >= wall_deadline:
            stopped_for_wall = True
            print(f"HALO_AGENT_WALL=1 turn={turn - 1}", flush=True)
            break
        print(f"HALO_AGENT_TURN={turn}/{max_turns}", flush=True)
        wc.begin_turn(turn)
        try:
            assistant = chat_completion(client, model, messages)
        except CreditExhaustedError as exc:
            credit_error = str(exc)
            print(f"HALO_CREDIT_EXHAUSTED=1 {credit_error}", flush=True)
            break
        messages.append({"role": "assistant", "content": assistant})
        # Slots under turn-{n}: message → reasoning → tool-args → tool-out
        wc_llm = wc.log_message(
            "assistant",
            assistant,
            fault_family=fault_family,
            turn=turn,
            kind="completion",
        )

        thought, kubectl_cmd, done = parse_assistant(assistant)
        if thought:
            wc.log_reasoning(thought, fault_family=fault_family, turn=turn)
        record = TurnRecord(
            turn=turn,
            assistant=assistant,
            thought=thought,
            kubectl=kubectl_cmd,
            wc_llm=wc_llm,
        )

        if done:
            # Hard checks run ONLY after an explicit FIXED claim.
            time.sleep(2)
            claim_v = verify(original_uid)
            last_claim_verifier = claim_v
            turn_records.append(record)
            print(
                f"HALO_FIXED_CLAIM={false_fixed_claims + 1} "
                f"pod_healthy={claim_v.get('pod_healthy')} "
                f"hosted={claim_v.get('hosted')} "
                f"uid_ok={claim_v.get('deployment_uid_unchanged')}",
                flush=True,
            )
            if claim_v.get("success"):
                done_claimed = True
                fixed_verified = True
                break

            false_fixed_claims += 1
            observation = not_fixed_prompt(
                claim_v,
                attempt=false_fixed_claims,
                max_attempts=MAX_FALSE_FIXED_CLAIMS,
            )
            messages.append({"role": "user", "content": observation})
            wc.log_message(
                "user",
                observation,
                fault_family=fault_family,
                turn=turn,
                kind="not_fixed",
            )
            if false_fixed_claims >= MAX_FALSE_FIXED_CLAIMS:
                stopped_false_fixed_cap = True
                print(
                    f"HALO_FALSE_FIXED_CAP=1 claims={false_fixed_claims}",
                    flush=True,
                )
                break
            continue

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

        # Soft nudge only — hard checks still run exclusively after <done>FIXED</done>.
        if turn >= 3 and not verifier_green_nudge_sent and verify(original_uid)["success"]:
            nudge = (
                "Verifier preview: Deployment UID unchanged, a pod is Ready, and "
                "HTTP 200 on NodePort 30080 succeeded. "
                "If you have verified these yourself, reply with "
                "<thought>cite the checks you ran</thought><done>FIXED</done>. "
                "Otherwise continue with one kubectl command."
            )
            messages.append({"role": "user", "content": nudge})
            wc.log_message(
                "user",
                nudge,
                fault_family=fault_family,
                turn=turn,
                kind="verifier_nudge",
            )
            verifier_green_nudge_sent = True

    # Final verification (credited only if FIXED claim passed hard checks).
    time.sleep(1)
    verifier = last_claim_verifier if fixed_verified and last_claim_verifier else verify(original_uid)
    verifier = dict(verifier)
    verifier["false_fixed_claims"] = false_fixed_claims
    verifier["max_false_fixed_claims"] = MAX_FALSE_FIXED_CLAIMS
    verifier["fixed_claimed"] = done_claimed or false_fixed_claims > 0
    verifier["fixed_verified"] = fixed_verified

    if fixed_verified and verifier.get("success"):
        verifier["success"] = True
        verifier["reward"] = 1.0
        verifier["note"] = "FIXED claim passed hard checks (pod_healthy + hosted + UID)"
    elif stopped_false_fixed_cap:
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = (
            f"stopped after {MAX_FALSE_FIXED_CLAIMS} failed FIXED claims "
            "(Not Fixed hard checks)"
        )
    elif done_claimed and not verifier.get("success"):
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = "agent claimed FIXED but hard checks failed"
    elif not done_claimed and not fixed_verified:
        # Cluster may be healthy by chance — still no credit without verified FIXED.
        cluster_ok = bool(verifier.get("success"))
        verifier["cluster_healthy"] = cluster_ok
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = (
            "no verified <done>FIXED</done> claim"
            + (" (cluster healthy but unclaimed)" if cluster_ok else "")
        )
    else:
        verifier["success"] = False
        verifier["reward"] = 0.0

    if credit_error:
        verifier["note"] = "stopped: LLM credits/quota exhausted"
        verifier["success"] = False
        verifier["reward"] = 0.0
    elif stopped_for_wall:
        verifier["note"] = f"stopped by wall clock ({wall_seconds}s)"
        if not fixed_verified:
            verifier["success"] = False
            verifier["reward"] = 0.0
    reward = float(verifier["reward"])
    try:
        wc.log_reward(reward, verifier, fault_family)
    except Exception as exc:  # noqa: BLE001 — never crash on WC after a finished episode
        print(f"HALO_WC_REWARD_WARN={exc}", flush=True)

    trajectory = [{"role": m["role"], "content": m["content"]} for m in messages]
    episode_success = bool(fixed_verified and reward >= 1.0 and not credit_error)
    return EpisodeResult(
        session_id=wc.session_id,
        fault_family=fault_family,
        difficulty=difficulty,
        model=model,
        success=episode_success,
        reward=0.0 if credit_error else reward,
        turns=len(turn_records),
        max_turns=max_turns,
        deployment_uid_before=original_uid,
        deployment_uid_after=verifier.get("deployment_uid_after"),
        pod_ready=bool(verifier.get("pod_ready")),
        http_ok=bool(verifier.get("http_200") or verifier.get("hosted")),
        verifier=verifier,
        trajectory=trajectory,
        turn_records=[asdict(t) for t in turn_records],
        reveal_fault=reveal_fault,
        error=credit_error,
        credit_exhausted=bool(credit_error),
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
            mode=args.mode,
        )
    except CreditExhaustedError as exc:
        err = {
            "success": False,
            "reward": 0.0,
            "error": str(exc),
            "credit_exhausted": True,
            "fault_family": args.fault_family,
            "difficulty": args.difficulty,
            "mode": args.mode,
        }
        print(f"HALO_CREDIT_EXHAUSTED=1 {exc}", flush=True)
        print(f"HALO_AGENT_RESULT={json.dumps(err)}", flush=True)
        return 3
    except Exception as exc:  # noqa: BLE001
        exhausted = is_credit_exhausted_error(exc)
        err = {
            "success": False,
            "reward": 0.0,
            "error": str(exc),
            "credit_exhausted": exhausted,
            "fault_family": args.fault_family,
            "difficulty": args.difficulty,
            "mode": args.mode,
        }
        if exhausted:
            print(f"HALO_CREDIT_EXHAUSTED=1 {exc}", flush=True)
        print(f"HALO_AGENT_RESULT={json.dumps(err)}", flush=True)
        return 3 if exhausted else 1

    payload = asdict(result)
    payload["mode"] = args.mode
    payload["sft_candidate"] = bool(args.mode == "teacher" and result.success and result.reward >= 1.0)
    # Prefixed so the host parser ignores any earlier JSON noise on stdout.
    print(f"HALO_AGENT_RESULT={json.dumps(payload)}", flush=True)
    if result.credit_exhausted:
        return 3
    return 0 if result.success else 2


if __name__ == "__main__":
    raise SystemExit(main())
