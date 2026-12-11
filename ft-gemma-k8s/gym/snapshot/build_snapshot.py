#!/usr/bin/env python3
"""Build the Daytona snapshot `k8s-halo-base` from this directory's Dockerfile.

Uses Daytona SDK 2.x v0 namespace (container snapshots + Dockerfile builds):
  from daytona import Daytona, DaytonaConfig
  from daytona.v0 import CreateSnapshotParams, Image, Resources
  daytona.v0.snapshot.create(...)
SDK 2.x talks to Daytona Cloud (default https://app.daytona.io/api); do not pass api_url.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

SNAPSHOT_NAME = "k8s-halo-base"
HERE = Path(__file__).resolve().parent  # .../gym/snapshot
GYM_ROOT = HERE.parent  # .../gym — Docker build context (faults/ + snapshot/)


def main() -> int:
    # Host .env lives in gym/; optional Halo root .env further up.
    load_dotenv(GYM_ROOT / ".env")
    load_dotenv(GYM_ROOT.parent.parent / ".env", override=False)

    api_key = (os.environ.get("DAYTONA_API_KEY") or "").strip()
    if not api_key:
        print("DAYTONA_API_KEY is missing. Run setup_and_run.py first.", file=sys.stderr)
        return 1

    try:
        from daytona import Daytona, DaytonaConfig
        from daytona.v0 import CreateSnapshotParams, Image, Resources
    except ImportError as exc:
        raise SystemExit(
            'daytona v0 SDK missing. From halo-private run:\n'
            '  .\\.venv\\Scripts\\pip install -r ft-gemma-k8s\\gym\\requirements.txt\n'
            'Required extra: daytona[v0-sdk]>=2,<3'
        ) from exc

    dockerfile = GYM_ROOT / "Dockerfile"
    if not dockerfile.is_file():
        print(f"Dockerfile not found: {dockerfile}", file=sys.stderr)
        return 1

    # Context must be gym/ so COPY faults/ and COPY snapshot/... both work.
    image = Image.from_dockerfile(str(dockerfile))
    resources = Resources(cpu=2, memory=4, disk=10)

    print(f"Building snapshot {SNAPSHOT_NAME!r} from {dockerfile} ...", flush=True)
    print("Daytona API: Daytona Cloud (SDK 2.x default)", flush=True)
    daytona = Daytona(DaytonaConfig(api_key=api_key))
    try:
        daytona.v0.snapshot.create(
            CreateSnapshotParams(
                name=SNAPSHOT_NAME,
                image=image,
                resources=resources,
            ),
            on_logs=lambda chunk: print(chunk, end="" if str(chunk).endswith("\n") else "\n", flush=True),
        )
    finally:
        close = getattr(daytona, "close", None)
        if callable(close):
            close()

    print(f"\nSnapshot {SNAPSHOT_NAME!r} is ready.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
