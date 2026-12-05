#!/usr/bin/env python3
"""Validate the machine-readable CI evidence sidecar (.autonomy/ci_status.json).

Reads .autonomy/ci_status.json and requires:

  workerId : int          - numeric worker/run id
  headSha  : str (40 hex) - full 40-character hexadecimal commit SHA
  conclusion: str         - one of 'success', 'failure', 'neutral', 'cancelled',
                            'skipped', 'timed_out', 'action_required'
  timestamp: str          - parseable ISO-8601 UTC timestamp (ends with 'Z')

Exits 0 on valid evidence, non-zero with a diagnostic on any invalid input.
Stdlib only; runs in well under a second so it can be wired into CI or a
pre-push diagnostic without a Gradle round-trip.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SIDECAR_PATH = Path(".autonomy/ci_status.json")

_REQUIRED_FIELDS = ("workerId", "headSha", "conclusion", "timestamp")

_VALID_CONCLUSIONS = {
    "success",
    "failure",
    "neutral",
    "cancelled",
    "skipped",
    "timed_out",
    "action_required",
}

_HEX40_RE = re.compile(r"^[0-9a-fA-F]{40}$")

# An ISO-8601 timestamp ending in UTC designator Z (e.g. 2026-12-03T02:11:41Z).
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _fail(message: str) -> int:
    print(f"CI evidence invalid: {message}")
    return 1


def validate(data: object) -> str | None:
    """Return an error message when *data* is invalid evidence, else None."""
    if not isinstance(data, dict):
        return "expected a JSON object"
    for field in _REQUIRED_FIELDS:
        if field not in data:
            return f"missing required field '{field}'"
    worker_id = data["workerId"]
    if not isinstance(worker_id, int) or isinstance(worker_id, bool):
        return "workerId must be an integer"
    head_sha = data["headSha"]
    if not isinstance(head_sha, str) or not _HEX40_RE.match(head_sha):
        return "headSha must be a full 40-character hexadecimal SHA"
    conclusion = data["conclusion"]
    if not isinstance(conclusion, str) or conclusion not in _VALID_CONCLUSIONS:
        return f"conclusion must be one of {sorted(_VALID_CONCLUSIONS)}"
    timestamp = data["timestamp"]
    if not isinstance(timestamp, str) or not _TIMESTAMP_RE.match(timestamp):
        return "timestamp must be ISO-8601 UTC ending with 'Z' (e.g. 2026-12-03T02:11:41Z)"
    try:
        parsed = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return "timestamp is not a valid UTC datetime"
    now = datetime.now(timezone.utc)
    if parsed > now:
        return "timestamp is in the future"
    return None


def main(root: Path | None = None) -> int:
    root = root or Path.cwd()
    sidecar = root / SIDECAR_PATH
    if not sidecar.exists():
        return _fail(f"{sidecar} not found")
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return _fail(f"malformed JSON in {sidecar}: {exc}")
    error = validate(data)
    if error:
        return _fail(error)
    print(
        "CI evidence OK: run "
        f"{data.get('workerId')} at {data.get('headSha')[:7]} "
        f"({data.get('conclusion')}, "
        f"{data.get('timestamp')})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
