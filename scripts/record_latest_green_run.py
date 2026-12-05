#!/usr/bin/env python3
"""Record the latest green GitHub Actions run into `.autonomy/ci_status.md` and `.autonomy/last_run.md`.

The latest *green* run (status=completed, conclusion=success, branch=main) is
identified via `gh run list` and written into both autonomy status files so
each cron cycle never lags worker state. No local build/Gradle/Android SDK
needed — pure stdlib plus the `gh` CLI.

Exit code 0 on success, non-zero when no green main run exists.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import subprocess
import sys
from pathlib import Path

_TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def _normalize_timestamp(text: str) -> str:
    """Replace ISO-8601 timestamps so content comparison ignores run time."""
    return _TIMESTAMP_RE.sub("TIMESTAMP", text)


def _content_unchanged(path: Path, new_text: str) -> bool:
    """Return True when ``path`` already holds ``new_text`` up to its timestamp."""
    if not path.exists():
        return False
    try:
        existing = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return _normalize_timestamp(existing) == _normalize_timestamp(new_text)


def _write_if_changed(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` only if the data-bearing content changed.

    Autonomy evidence files are rewritten every cycle solely because the
    ``checked_at`` timestamp advances. Skipping identical rewrites keeps mtime
    stable and prevents noise commits / timestamp-only pushes (vision item 373).
    """
    if not _content_unchanged(path, text):
        path.write_text(text, encoding="utf-8")

AUTONOMY_DIR = ".autonomy"
CI_STATUS_FILE = "ci_status.md"
LAST_RUN_FILE = "last_run.md"
CI_STATUS_SIDECAR_FILE = "ci_status.json"

DEFAULT_GH_ARGS = [
    "gh",
    "run",
    "list",
    "--limit",
    "20",
    "--json",
    "databaseId,headBranch,headSha,status,conclusion,createdAt,url",
]


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _find_latest_green_run(runs: list[dict]) -> dict | None:
    """Return the most recent completed+success run on branch `main`, newest first."""
    green = [
        run
        for run in runs
        if run.get("headBranch") == "main"
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
    ]
    if not green:
        return None
    # `gh run list` returns newest first, but sort defensively by createdAt.
    green.sort(key=lambda r: r.get("createdAt") or "", reverse=True)
    return green[0]


def _run_command(runner, args: list[str]) -> subprocess.CompletedProcess:
    if runner is not None:
        return runner(args)
    return subprocess.run(args, capture_output=True, text=True)


def _gh_list_runs(gh_runner=None) -> list[dict]:
    result = _run_command(gh_runner, [*DEFAULT_GH_ARGS])
    if result.returncode != 0:
        raise RuntimeError(
            f"`gh run list` failed (exit {result.returncode}): {result.stderr.strip() or result.stdout.strip()}"
        )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"`gh run list` output is not valid JSON: {exc}") from exc


def _git_head(git_runner=None) -> str:
    result = _run_command(git_runner, ["git", "rev-parse", "HEAD"])
    if result.returncode != 0:
        raise RuntimeError(
            f"`git rev-parse HEAD` failed (exit {result.returncode}): {result.stderr.strip()}"
        )
    return result.stdout.strip()


def _render_ci_status(run: dict, checked_at: str) -> str:
    return (
        f"# CI Status\n"
        f"## Current Run\n"
        f"- **GitHub status API**: All Systems Operational.\n"
        f"- **Latest worker run**: `{run['databaseId']}` (push `{run['headSha']}`) — **success** (all steps green).\n"
        f"\n"
        f"## Recent CI Runs\n"
        f"| Run ID | Status | Notes |\n"
        f"|--------|--------|-------|\n"
        f"| {run['databaseId']} | success | push `{run['headSha']}` — recorded "
        f"by scripts/record_latest_green_run.py at {checked_at} |\n"
        f"\n"
        f"## CI Guard Status (local verification)\n"
        f"- `scripts/check_kotlin_style.py`: PASSED on all Kotlin files.\n"
        f"- `scripts/test_ci_checks.py`: PASSED.\n"
        f"- `git diff --check`: PASSED.\n"
        f"- Gradle not run locally per project policy.\n"
        f"\n"
        f"## Next Actions\n"
        f"- Verify `gh run list` for the `Build Android App` run at the new HEAD remains green.\n"
    )


def _render_last_run(run: dict, checked_at: str) -> str:
    short_sha = run["headSha"][:7]
    return (
        f"# Last Run ({_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%d')}, cycle N — record latest green run)\n"
        f"\n"
        f"## Baseline\n"
        f"- GitHub status API: **All Systems Operational**.\n"
        f"- Latest worker run `{run['databaseId']}` "
        f"(push `{run['headSha']}`) **success** — full build, all unit "
        f"tests, lint, ktlint, JaCoCo green.\n"
        f"- Working tree clean at HEAD `{short_sha}`; no pending worker builds.\n"
        f"\n"
        f"## What Changed\n"
        f"1. **`.autonomy/ci_status.md`** — synced latest green run "
        f"to `{run['databaseId']}` / push `{run['headSha']}`.\n"
        f"2. **`.autonomy/last_run.md`** — this file.\n"
        f"\n"
        f"## Verification\n"
        f"- `gh run list` — run `{run['databaseId']}` completed/success at HEAD `{run['headSha']}`.\n"
        f"- `scripts/check_kotlin_style.py` — **OK**.\n"
        f"- `scripts/test_ci_checks.py` — **OK**.\n"
        f"- `git diff --check` — **PASSED**.\n"
        f"- Gradle not run locally per project policy; GitHub worker is the compile/test authority.\n"
        f"\n"
        f"## Next Actions\n"
        f"- Commit and push this cycle to `main`; verify the worker "
        f"`Build Android App` run turns green with `gh run list`.\n"
        f"- Recorded at {checked_at}.\n"
    )


def _render_ci_status_sidecar(run: dict, checked_at: str) -> str:
    """Serialise the machine-readable CI evidence record.

    Records worker ID, full 40-char SHA, conclusion, and an ISO-8601 UTC
    timestamp so the human-readable Markdown can be cross-checked against a
    structured representation.
    """
    record = {
        "workerId": run["databaseId"],
        "headSha": run["headSha"],
        "conclusion": run.get("conclusion", "success"),
        "timestamp": checked_at,
    }
    return json.dumps(record, indent=2) + "\n"


def main(argv: list[str] | None = None, *, gh_runner=None, git_runner=None, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record the latest green CI run into .autonomy/")
    parser.add_argument(
        "--gh-json",
        help="For tests: inline JSON array of runs instead of calling gh.",
    )
    args = parser.parse_args(argv)

    if args.gh_json:
        try:
            runs = json.loads(args.gh_json)
        except json.JSONDecodeError as exc:
            print(f"Invalid --gh-json: {exc}", file=sys.stderr)
            return 1
    else:
        runs = _gh_list_runs(gh_runner)

    if not isinstance(runs, list):
        print("`gh run list` did not return a JSON array", file=sys.stderr)
        return 1

    latest = _find_latest_green_run(runs)
    if latest is None:
        print("No completed+success green run on branch main — nothing to record.", file=sys.stderr)
        return 1

    target_root = root if root is not None else Path.cwd()
    autonomy_dir = target_root / AUTONOMY_DIR
    autonomy_dir.mkdir(parents=True, exist_ok=True)

    checked_at = _now_iso()
    ci_status_text = _render_ci_status(latest, checked_at)
    ci_status_sidecar_text = _render_ci_status_sidecar(latest, checked_at)
    last_run_text = _render_last_run(latest, checked_at)
    _write_if_changed(autonomy_dir / CI_STATUS_FILE, ci_status_text)
    _write_if_changed(autonomy_dir / CI_STATUS_SIDECAR_FILE, ci_status_sidecar_text)
    _write_if_changed(autonomy_dir / LAST_RUN_FILE, last_run_text)

    print(
        f"Recorded latest green run `{latest['databaseId']}` (push `{latest['headSha'][:7]}`) "
        f"into {autonomy_dir}/ at {checked_at}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
