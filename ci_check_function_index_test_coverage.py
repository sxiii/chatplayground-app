#!/usr/bin/env python3
"""Guard: every documented function must be covered by at least one unit test.

The function index (docs/function_index.yaml) is generated from docs/FUNCTIONS.md
and validated structurally by ci_check_function_index.py. This guard closes the
other half of the coverage loop: it proves that every documented function is
exercised by at least one unit test, so documentation cannot describe behavior
that no test actually covers.

Scope of the check:
- function names taken from every index entry `name` (backticked code spans
  like `` `putString` / `getString` `` count; structured references like
  `ImmersiveModeState.load/toggle` contribute each identifier token; plain
  single-word names count; plain multi-word titles like `` Loading Indicator ``
  contribute nothing);
- test symbols are scanned from `app/src/test/java/**/*.kt` and
  `app/src/androidTest/java/**/*.kt` — a function counts as tested when its name
  appears as a Kotlin identifier token anywhere in the test tree;
- anything else must be listed in `ci_function_index_test_coverage_allowlist.txt`.

Usage:
    python3 ci_check_function_index_test_coverage.py \
        [--index docs/function_index.yaml] \
        [--test-tree app/src] \
        [--allowlist ci_function_index_test_coverage_allowlist.txt]

Stdlib only; no Java, Gradle, network, or Android SDK.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DEFAULT_INDEX = Path("docs/function_index.yaml")
DEFAULT_TEST_TREES = (Path("app/src/test/java"), Path("app/src/androidTest/java"))
DEFAULT_ALLOWLIST = Path("ci_function_index_test_coverage_allowlist.txt")

IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def fail(message: str) -> int:
    print(f"::error::ci_check_function_index_test_coverage: {message}")
    return 1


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


def index_names(path: Path) -> list[str]:
    """Return every entry `name` from the committed function index.

    Re-uses the same minimal subset parser as ci_check_function_index.py so the
    guard stays stdlib-only.
    """
    names: list[str] = []
    in_functions = False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            in_functions = stripped == "functions:"
            continue
        if not in_functions:
            continue
        if indent == 2 and stripped.startswith("- "):
            rest = stripped[2:].strip()
            if rest.startswith("name:"):
                names.append(str(scalar(rest[len("name:") :])))
            continue
        if indent == 4 and stripped.startswith("name:"):
            names.append(str(scalar(stripped[len("name:") :])))
    return names


def documented_tokens(index_path: Path) -> set[str]:
    """Return the set of documented function names from the index.

    Rule per item 282: match against entry names in the structured `functions:`
    list instead of treating free-text as a token soup.

    - Backtick-enclosed code spans are documented function identifiers
      (e.g. `` `putString` / `getString` `` → `putString`, `getString`).
    - Structured references containing `.` or `/`
      (e.g. `ImmersiveModeState.load/toggle`) contribute every identifier
      token — `load` and `toggle` are real documented functions.
    - A plain single-word name (e.g. `configure`) is treated as a documented
      function name.
    - Plain multi-word titles (`` Loading Indicator ``) are human-readable
      labels and contribute nothing — their words never retire a function's
      test-coverage obligation.
    """
    tokens: set[str] = set()
    for name in index_names(index_path):
        if "`" in name:
            tokens.update(re.findall(r"`([^`]+)`", name))
        elif "." in name or "/" in name:
            tokens.update(IDENTIFIER_RE.findall(name))
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            tokens.add(name)
        # Multi-word titles ("Loading Indicator", "Offline Fallback", ...)
        # contribute no covered functions.
    return tokens


def test_symbols(test_trees) -> set[str]:
    """Return every Kotlin identifier token found anywhere in the test trees."""
    tokens: set[str] = set()
    for test_tree in test_trees:
        if not test_tree.is_dir():
            continue
        for path in sorted(test_tree.rglob("*.kt")):
            tokens.update(IDENTIFIER_RE.findall(path.read_text(encoding="utf-8")))
    return tokens


def load_allowlist(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def allowlist_raw_entries(path: Path) -> list[str]:
    """Return non-comment allowlist lines preserving duplicates (for dup detection)."""
    if not path.is_file():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def main() -> int:
    args = sys.argv[1:]
    index_path = DEFAULT_INDEX
    test_trees = list(DEFAULT_TEST_TREES)
    allowlist_path = DEFAULT_ALLOWLIST
    i = 0
    while i < len(args):
        if args[i] == "--index" and i + 1 < len(args):
            index_path = Path(args[i + 1])
            i += 2
        elif args[i] == "--test-tree" and i + 1 < len(args):
            test_trees.append(Path(args[i + 1]))
            i += 2
        elif args[i] == "--allowlist" and i + 1 < len(args):
            allowlist_path = Path(args[i + 1])
            i += 2
        else:
            print(f"::error::ci_check_function_index_test_coverage: unknown argument: {args[i]}")
            return 2

    if not index_path.is_file():
        return fail(f"index missing: {index_path} — regenerate with `python3 scripts/export_function_index.py`")
    if not any(tree.is_dir() for tree in test_trees):
        return fail(f"test tree missing: {', '.join(str(t) for t in test_trees)}")

    tokens = documented_tokens(index_path)
    covered = test_symbols(test_trees)
    allowlist = load_allowlist(allowlist_path)

    # Check for stale allowlist entries (names now covered by tests).
    stale_allowlist = sorted(entry for entry in allowlist if entry in covered)
    if stale_allowlist:
        print("Stale allowlist entries in ci_function_index_test_coverage_allowlist.txt (now covered by tests):")
        for entry in stale_allowlist:
            print(f"  - {entry}")
        print("Fix: remove stale entries so the allowlist ratchet stays shrink-only.")
        return 1

    untested = [name for name in sorted(tokens) if name not in covered and name not in allowlist]
    if untested:
        print("Documented functions with no unit test referencing them:")
        for name in untested:
            print(f"  - {name}")
        print(
            "\nFix: add a unit test that references the function (e.g. call it or\n"
            "  mention it in a KDoc `[FunctionName]` reference), or add the name to\n"
            "  `ci_function_index_test_coverage_allowlist.txt` when it is a\n"
            "  documented concept that does not need direct test coverage.\n"
        )
        return 1

    # Shrink-only enforcement: duplicates bypass the ratchet (a name twice is
    # still just one exemption), and orphan entries exempt functions that do
    # not exist — both silently weaken the guard. `load_allowlist` dedupes by
    # definition, so duplicate detection uses raw preserved lines.
    raw_entries = allowlist_raw_entries(allowlist_path)
    duplicates = sorted({e for e in raw_entries if raw_entries.count(e) > 1})
    if duplicates:
        print("Duplicate entries in ci_function_index_test_coverage_allowlist.txt:")
        for entry in duplicates:
            print(f"  - {entry}")
        print("Fix: remove duplicate lines so each exemption appears once.")
        return 1

    orphans = sorted(entry for entry in allowlist if entry not in tokens)
    if orphans:
        print("Orphan entries in ci_function_index_test_coverage_allowlist.txt (name no documented function):")
        for entry in orphans:
            print(f"  - {entry}")
        print("Fix: remove entries that do not name a documented function; add real coverage instead.")
        return 1

    print("OK: every documented function is covered by at least one unit test or allowlisted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
