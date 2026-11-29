#!/usr/bin/env python3
"""``check_changed_kotlin.py`` — check only the Kotlin files changed against
HEAD (or origin/main), exiting non-zero on any Kotlin style violation.

Documented single-command entry point for vision item 249 / 274 (pre-push hook
wrapper): agents run this before every push so formatting regressions are
caught locally in ~1s instead of after a multi-minute GitHub worker round-trip.

Usage::

    python3 scripts/check_changed_kotlin.py        # changed vs HEAD
    python3 scripts/check_changed_kotlin.py origin/main  # changed vs a base ref

The git binary used to enumerate changes defaults to ``git``; override via the
``CHANGED_KOTLIN_GIT`` environment variable (used by the self-test in
``scripts/test_ci_checks.py``).

Depends only on the stdlib and on ``scripts/check_kotlin_style.py``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CHECK_KOTLIN_STYLE = Path(__file__).resolve().parent / "check_kotlin_style.py"
PY = sys.executable


def changed_kotlin_files(git: str, base_ref: str | None, root: Path) -> list[Path]:
    """Return the unique, on-disk .kt files changed relative to *base_ref*.

    When *base_ref* is None, compares the working tree against HEAD (staged +
    unstaged modifications plus untracked files). When given, compares
    ``base_ref..HEAD`` so an agent can review exactly what a push would bring.
    All git operations run with *root* as the working directory.
    """
    candidates: set[str] = set()

    def collect(*extra: str) -> None:
        try:
            result = subprocess.run(
                [git, "diff", "--name-only", *extra],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return
        if result.returncode != 0:
            return
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.endswith(".kt"):
                candidates.add(line)

    if base_ref:
        collect(base_ref + "..HEAD")
    else:
        # Unstaged + staged modifications.
        collect()
        collect("--cached")
        # Untracked .kt files (a new file is part of the next push).
        try:
            untracked = subprocess.run(
                [git, "ls-files", "--others", "--exclude-standard"],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            untracked = None
        if untracked and untracked.returncode == 0:
            for line in untracked.stdout.splitlines():
                line = line.strip()
                if line.endswith(".kt"):
                    candidates.add(line)

    return sorted(root / c for c in candidates if (root / c).is_file())


def main(argv: list[str]) -> int:
    git = os.environ.get("CHANGED_KOTLIN_GIT", "git")
    base_ref = argv[0] if argv else None
    root = Path(os.getcwd())
    files = changed_kotlin_files(git, base_ref, root)

    if not files:
        print("check_changed_kotlin: no changed .kt files — nothing to check")
        return 0

    result = subprocess.run(
        [sys.executable, str(CHECK_KOTLIN_STYLE), *[str(f) for f in files]],
        cwd=str(root),
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
