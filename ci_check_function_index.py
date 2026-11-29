#!/usr/bin/env python3
"""Guard: verify docs/function_index.yaml is well-formed, complete, and fresh.

Structure checks:
- the index must declare `format`, `source`, `count` and `functions`;
- `count` must equal the number of entries;
- every entry must contain all seven schema keys (section, section_title,
  name, signature, description, source, line);
- `name` must be non-empty;
- `line` must be a positive integer within the source document.

Freshness check:
- the committed index must byte-for-byte equal a fresh export of
  docs/FUNCTIONS.md via scripts/export_function_index.py; otherwise the guard
  fails and prints the command needed to regenerate it.

Usage:
    python3 ci_check_function_index.py [--index docs/function_index.yaml] [--source docs/FUNCTIONS.md]

Stdlib only; runs in a second locally, no Java/Gradle/Android SDK.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent

DEFAULT_INDEX = Path("docs/function_index.yaml")
DEFAULT_SOURCE = Path("docs/FUNCTIONS.md")
EXPORTER = REPO_ROOT / "scripts" / "export_function_index.py"

REQUIRED_TOP_KEYS = ("format", "source", "count", "functions")
REQUIRED_ENTRY_KEYS = ("section", "section_title", "name", "signature", "description", "source", "line")


def fail(message: str) -> int:
    print(f"::error::ci_check_function_index: {message}")
    return 1


def load_yaml(path: Path) -> dict | None:
    """Minimal parser for the committed function_index.yaml subset.

    Supports: top-level scalar keys, a `functions:` list of two-space-indented
    mappings with scalar string/int values (JSON-double-quoted or bare). This is
    exactly the shape emitted by scripts/export_function_index.py, so no
    third-party YAML library is required (stdlib only).
    """
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    def scalar(raw: str) -> object:
        raw = raw.strip()
        if raw == '""':
            return ""
        if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
            return json.loads(raw)
        try:
            return int(raw)
        except ValueError:
            return raw

    root: dict = {}
    functions: list[dict] = []
    current: dict | None = None
    in_functions = False

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))

        if indent == 0:
            in_functions = stripped == "functions:"
            if in_functions:
                root["functions"] = functions
                continue
            if ":" in stripped:
                key, _, val = stripped.partition(":")
                root[key.strip()] = scalar(val.strip())
            continue

        if indent == 2 and stripped.startswith("- "):
            current = {}
            functions.append(current)
            rest = stripped[2:].strip()
            if ":" in rest:
                key, _, val = rest.partition(":")
                current[key.strip()] = scalar(val.strip())
            continue

        if indent == 4 and current is not None and ":" in stripped:
            key, _, val = stripped.partition(":")
            current[key.strip()] = scalar(val.strip())
            continue

    return root if root else None


def main() -> int:
    args = sys.argv[1:]
    index_path = DEFAULT_INDEX
    source_path = DEFAULT_SOURCE
    i = 0
    while i < len(args):
        if args[i] == "--index" and i + 1 < len(args):
            index_path = Path(args[i + 1])
            i += 2
        elif args[i] == "--source" and i + 1 < len(args):
            source_path = Path(args[i + 1])
            i += 2
        else:
            print(f"::error::ci_check_function_index: unknown argument: {args[i]}")
            return 2

    if not index_path.is_file():
        return fail(f"index file missing: {index_path} — regenerate with `python3 {EXPORTER} {source_path} {index_path}`")

    if not source_path.is_file():
        return fail(f"source file missing: {source_path}")

    data = load_yaml(index_path)
    if not isinstance(data, dict):
        return fail(f"index {index_path} is not a mapping")

    for key in REQUIRED_TOP_KEYS:
        if key not in data:
            return fail(f"index {index_path} missing top-level key '{key}'")

    functions = data.get("functions")
    if not isinstance(functions, list):
        return fail(f"index {index_path}: 'functions' must be a list")

    count = data.get("count")
    if not isinstance(count, int) or count != len(functions):
        return fail(
            f"index {index_path}: count={count!r} does not match number of entries ({len(functions)}) — "
            f"regenerate with `python3 {EXPORTER} {source_path} {index_path}`"
        )

    source_lines = source_path.read_text(encoding="utf-8").splitlines()
    for idx, entry in enumerate(functions):
        if not isinstance(entry, dict):
            return fail(f"index {index_path}: entry #{idx} is not a mapping")
        for key in REQUIRED_ENTRY_KEYS:
            if key not in entry:
                return fail(
                    f"index {index_path}: entry #{idx} missing schema key '{key}' — "
                    f"regenerate with `python3 {EXPORTER} {source_path} {index_path}`"
                )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            return fail(f"index {index_path}: entry #{idx} has an empty 'name'")
        line = entry.get("line")
        if not isinstance(line, int) or isinstance(line, bool) or line < 1 or line > len(source_lines):
            return fail(
                f"index {index_path}: entry #{idx} ('{name}') has invalid line={line!r} "
                f"(must be 1..{len(source_lines)})"
            )

    # Freshness: committed index must byte-for-byte equal a fresh export.
    # Export to a temp file first so the committed content is preserved for
    # comparison — we never overwrite the index during the check.
    committed = Path(index_path).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        fresh_path = Path(tmp) / "function_index.yaml"
        export = subprocess.run(
            [sys.executable, str(EXPORTER), str(source_path), str(fresh_path)],
            capture_output=True,
            text=True,
        )
        if export.returncode != 0:
            return fail(
                f"index freshness export failed: {export.stderr.strip()} — "
                f"run `python3 {EXPORTER} {source_path} {index_path}`"
            )
        fresh = fresh_path.read_text(encoding="utf-8")
    if fresh != committed:
        return fail(
            f"index {index_path} is stale vs {source_path} — "
            f"regenerate with `python3 {EXPORTER} {source_path} {index_path}` and re-commit"
        )

    print(f"OK: {index_path} is well-formed ({count} functions) and fresh vs {source_path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
