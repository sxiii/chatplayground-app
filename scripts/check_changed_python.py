#!/usr/bin/env python3
"""``check_changed_python.py`` — check only the Python files changed against
HEAD (or origin/main), exiting non-zero on any Python style violation.

Usage::

    python3 scripts/check_changed_python.py        # changed vs HEAD
    python3 scripts/check_changed_python.py origin/main  # changed vs a base ref

The git binary used to enumerate changes defaults to ``git``; override via the
``CHANGED_KOTLIN_GIT`` environment variable (reused by the test guard in
``scripts/test_ci_checks.py``).

Depends only on the stdlib and on ``scripts/check_python_style.py``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CHECK_PYTHON_STYLE = Path(__file__).resolve().parent / "check_python_style.py"
PY = sys.executable


def changed_python_files(git: str, base_ref: str | None, root: Path) -> list[Path]:
    """Return the unique, on-disk .py files changed relative to *base_ref*.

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
            if line.endswith(".py"):
                candidates.add(line)

    if base_ref:
        collect(base_ref + "..HEAD")
    else:
        # Unstaged + staged modifications.
        collect()
        collect("--cached")
        # Untracked .py files (a new file is part of the next push).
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
                if line.endswith(".py"):
                    candidates.add(line)

    return sorted(root / c for c in candidates if (root / c).is_file())


def main(argv: list[str]) -> int:
    git = os.environ.get("CHANGED_KOTLIN_GIT", "git")
    base_ref = argv[0] if argv else None
    root = Path(os.getcwd())
    files = changed_python_files(git, base_ref, root)

    if not files:
        print("check_changed_python: no changed .py files — nothing to check")
        return 0

    result = subprocess.run(
        [sys.executable, str(CHECK_PYTHON_STYLE), *[str(f) for f in files]],
        cwd=str(root),
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
