#!/usr/bin/env python3
"""Fast local pre-push check for Python style in scripts/.

Checks syntax, trailing whitespace, line length, and final newline.
Stdlib only; no Gradle, network, or Android SDK, so it runs before every push:

    python3 scripts/check_python_style.py          # check scripts/*.py
    python3 scripts/check_python_style.py FILE...   # check given files/dirs

Exit code 1 when a violation is found, 0 when clean.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GLOBS = ("scripts/*.py",)

MAX_LINE_LENGTH = 120


def collect_files(argv: list[str]) -> list[Path]:
    """Return .py files from argv (dirs are expanded recursively) or defaults."""
    files: list[Path] = []
    for a in argv:
        p = Path(a)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
        else:
            files.append(p)
    if not files:
        for pattern in DEFAULT_GLOBS:
            files.extend(sorted(Path.cwd().glob(pattern)))
    return files


def check(path: Path) -> list[str]:
    problems: list[str] = []
    try:
        raw = path.read_bytes()
    except OSError as exc:  # unreadable file is a real problem, report it
        return [f"{path}: cannot read ({exc})"]

    if not raw:
        return [f"{path}: file is empty"]

    if not raw.endswith(b"\n"):
        problems.append("standard:final-newline — file must end with a newline")

    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    seen_imports: set[str] = set()
    for lineno, line in enumerate(lines, start=1):
        if line and line[0] in " \t":
            continue
        stripped = line.strip()
        if stripped.startswith("import ") or stripped.startswith("from "):
            if stripped in seen_imports:
                problems.append(
                    f"standard:duplicate-import — line {lineno} is duplicate import: {stripped}"
                )
            else:
                seen_imports.add(stripped)
        if line != line.rstrip():
            problems.append(
                f"standard:no-trailing-spaces — line {lineno} has trailing whitespace"
            )
        if len(line) > MAX_LINE_LENGTH:
            problems.append(
                f"standard:line-too-long — line {lineno} is line too long: "
                f"{len(line)} chars (max {MAX_LINE_LENGTH})"
            )

    try:
        compile(text, str(path), "exec")
    except SyntaxError as exc:
        problems.append(
            f"standard:syntax-error — SyntaxError: {exc.msg} (line {exc.lineno})"
        )

    return [f"{path}: {p}" for p in problems]


def main(argv: list[str]) -> int:
    files = collect_files(argv)
    if not files:
        print("check_python_style: no .py files found — nothing to check")
        return 0

    failures: list[str] = []
    for path in files:
        failures.extend(check(path))

    if failures:
        print(f"check_python_style: {len(failures)} violation(s) in {len(files)} file(s)")
        for failure in failures:
            print(f"  {failure}")
        return 1

    print(f"check_python_style: OK ({len(files)} file(s) checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
