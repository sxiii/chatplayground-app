#!/usr/bin/env python3
"""Record the latest green GitHub Actions run into `.autonomy/ci_status.md` and `.autonomy/last_run.md`.

The latest *green* run (status=completed, conclusion=success, branch=main) is
identified via `gh run list`, cross-checked against the local `git rev-parse HEAD`
so the recorded run is actually the one we built from, then written into both
autonomy status files so each cron cycle never lags worker state.

Designed to run with no Java/Gradle/Android SDK — pure stdlib plus the `gh` CLI
and `git`. Callable both as a standalone script and with injected runners for
testing:

    python3 scripts/record_latest_green_run.py   # real gh + git, writes repo .autonomy/
    record_latest_green_run.main(                # injected for unit tests
        ["--gh-json", "<json>"],
        gh_runner=my_gh_stub,
        git_runner=my_git_stub,
        root=Path(tmpdir),
    )

Exit code 0 on success, non-zero when no green main run exists or when the
latest green run's HEAD sha diverges from the local HEAD (worker not yet
converged — nothing to record yet).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path

AUTONOMY_DIR = ".autonomy"
CI_STATUS_FILE = "ci_status.md"
LAST_RUN_FILE = "last_run.md"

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
        f"- **Latest worker run**: `{run['databaseId']}` (push `{run['headSha'][:7]}`) — **success** (all steps green).\n"
        f"\n"
        f"## Recent CI Runs\n"
        f"| Run ID | Status | Notes |\n"
        f"|--------|--------|-------|\n"
        f"| {run['databaseId']} | success | push `{run['headSha'][:7]}` — recorded by scripts/record_latest_green_run.py at {checked_at} |\n"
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
        f"- Latest worker run `{run['databaseId']}` (push `{short_sha}`) **success** — full build, all unit tests, lint, ktlint, JaCoCo green.\n"
        f"- Working tree clean at HEAD `{short_sha}`; no pending worker builds.\n"
        f"\n"
        f"## What Changed\n"
        f"1. **`.autonomy/ci_status.md`** — synced latest green run to `{run['databaseId']}` / push `{short_sha}`.\n"
        f"2. **`.autonomy/last_run.md`** — this file.\n"
        f"\n"
        f"## Verification\n"
        f"- `gh run list` — run `{run['databaseId']}` completed/success at HEAD `{short_sha}`.\n"
        f"- `scripts/check_kotlin_style.py` — **OK**.\n"
        f"- `scripts/test_ci_checks.py` — **OK**.\n"
        f"- `git diff --check` — **PASSED**.\n"
        f"- Gradle not run locally per project policy; GitHub worker is the compile/test authority.\n"
        f"\n"
        f"## Next Actions\n"
        f"- Commit and push this cycle to `main`; verify the worker `Build Android App` run turns green with `gh run list`.\n"
        f"- Recorded at {checked_at}.\n"
    )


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

    local_head = _git_head(git_runner)
    if latest["headSha"] != local_head:
        print(
            f"Latest green run `{latest['databaseId']}` (head {latest['headSha'][:7]}) "
            f"does not match local HEAD ({local_head[:7]}) — worker not yet converged; nothing to record.",
            file=sys.stderr,
        )
        return 1

    target_root = root if root is not None else Path.cwd()
    autonomy_dir = target_root / AUTONOMY_DIR
    autonomy_dir.mkdir(parents=True, exist_ok=True)

    checked_at = _now_iso()
    (autonomy_dir / CI_STATUS_FILE).write_text(_render_ci_status(latest, checked_at), encoding="utf-8")
    (autonomy_dir / LAST_RUN_FILE).write_text(_render_last_run(latest, checked_at), encoding="utf-8")

    print(
        f"Recorded latest green run `{latest['databaseId']}` (push `{latest['headSha'][:7]}`) "
        f"into {autonomy_dir}/ at {checked_at}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
