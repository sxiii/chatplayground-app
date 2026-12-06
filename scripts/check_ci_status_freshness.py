#!/usr/bin/env python3
"""Fail when autonomy CI evidence is stale relative to the current HEAD."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

RUN_ARGS = [
    "gh", "run", "list", "--workflow", "Build Android App",
    "--branch", "main", "--limit", "20",
    "--json", "databaseId,headBranch,headSha,status,conclusion,createdAt",
]


def _run(runner, args: list[str]) -> subprocess.CompletedProcess:
    return runner(args) if runner else subprocess.run(args, capture_output=True, text=True)


def _latest_green(runs: list[dict]) -> dict | None:
    green = [
        r
        for r in runs
        if r.get("headBranch") == "main"
        and r.get("status") == "completed"
        and r.get("conclusion") == "success"
    ]
    return max(green, key=lambda r: r.get("createdAt") or "") if green else None


def main(argv: list[str] | None = None, *, root: Path | None = None, runner=None) -> int:
    """Check that the committed CI evidence records the latest green worker run.

    With ``--strict-head`` the guard additionally requires the current git HEAD
    to equal the latest green run's SHA, closing the window between a push and
    its worker build turning green.
    """
    strict_head = bool(argv) and "--strict-head" in argv
    root = root or Path.cwd()
    git = _run(runner, ["git", "rev-parse", "HEAD"])
    if git.returncode:
        print("Unable to read repository HEAD", file=sys.stderr)
        return 1
    try:
        runs_result = _run(runner, RUN_ARGS)
        runs = json.loads(runs_result.stdout)
    except (json.JSONDecodeError, OSError) as exc:
        print(f"Unable to read GitHub worker runs: {exc}", file=sys.stderr)
        return 1
    latest = _latest_green(runs) if isinstance(runs, list) else None
    if latest is None:
        print("No completed successful Build Android App run on main", file=sys.stderr)
        return 1
    head = git.stdout.strip()
    status_path = root / ".autonomy" / "ci_status.md"
    recorded = status_path.read_text(encoding="utf-8") if status_path.exists() else ""
    match = re.search(r"Latest worker run.*?push `([0-9a-fA-F]+)`", recorded)
    recorded_sha = match.group(1) if match else ""
    if not recorded_sha or not re.fullmatch(r"[0-9a-fA-F]{40}", recorded_sha):
        print(
            "CI evidence missing or malformed: recorded worker SHA must be "
            "40 hexadecimal characters",
            file=sys.stderr,
        )
        return 1

    # Validate machine-readable sidecar: must exist, be valid JSON, carry the
    # same worker SHA as the Markdown, and include an ISO-8601 timestamp.
    sidecar_path = root / ".autonomy" / "ci_status.json"
    if not sidecar_path.exists():
        print("CI sidecar missing: .autonomy/ci_status.json not found", file=sys.stderr)
        return 1
    try:
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"CI sidecar malformed JSON: {exc}", file=sys.stderr)
        return 1
    if not isinstance(sidecar, dict):
        print("CI sidecar malformed: expected a JSON object", file=sys.stderr)
        return 1
    sidecar_sha = sidecar.get("headSha", "")
    if not isinstance(sidecar_sha, str) or sidecar_sha.lower() != recorded_sha.lower():
        print("CI sidecar disagrees with Markdown: headSha mismatch", file=sys.stderr)
        return 1
    if not isinstance(sidecar.get("timestamp"), str) or not sidecar["timestamp"]:
        print("CI sidecar malformed: missing timestamp", file=sys.stderr)
        return 1

    # Committed evidence must match the latest *green* run on main (the
    # record_latest_green_run.py step just rewrote it to that run). Stale
    # evidence from an older commit fails closed here.
    if recorded_sha.lower() != latest.get("headSha", "").lower():
        print(
            f"Stale CI evidence: latest green="
            f"{latest.get('headSha', '')[:7]}, "
            f"recorded={recorded_sha or 'missing'}",
            file=sys.stderr,
        )
        return 1
    if strict_head and recorded_sha.lower() != head.lower():
        print(
            f"Strict head violation: HEAD ({head[:7]}) != latest green run SHA "
            f"({latest.get('headSha', '')[:7]}).",
            file=sys.stderr,
        )
        return 1
    print(f"CI evidence is fresh at {head[:7]} (run {latest.get('databaseId')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
