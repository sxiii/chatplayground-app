#!/usr/bin/env python3
"""Guard: every public Kotlin function must be covered by docs/function_index.yaml.

The function index (docs/function_index.yaml) is generated from docs/FUNCTIONS.md
and validated structurally by ci_check_function_index.py. This guard closes the
other half: it proves that public API added to `app/src/main/java` actually has a
documented entry, so documentation cannot silently drift behind the code.

Scope of the check:
- declarations under `app/src/main/java/**/*.kt` whose `fun` line carries none
  of the `private`, `internal`, `protected` or `override` modifiers;
- test-only seams (`*ForTesting`) are always exempt — they exist purely so unit
  tests can reset singletons and are not part of the published surface;
- anything else must appear as an identifier in some index entry `name`, or be
  listed in `ci_function_index_coverage_allowlist.txt`.

Index entry names are written for humans ("Loading Indicator",
"`putString` / `getString`"), so matching splits each name into identifier
tokens: a function counts as documented when its own name is one of those
tokens.

Usage:
    python3 ci_check_function_index_coverage.py [--main app/src/main/java]
                                                [--index docs/function_index.yaml]
                                                [--allowlist ci_function_index_coverage_allowlist.txt]

Stdlib only; runs in a second locally, no Java/Gradle/Android SDK.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DEFAULT_MAIN = Path("app/src/main/java")
DEFAULT_INDEX = Path("docs/function_index.yaml")
DEFAULT_ALLOWLIST = Path("ci_function_index_coverage_allowlist.txt")

# `fun` declarations with any run of modifiers in front (public/internal/...).
FUN_RE = re.compile(
    r"^\s*(?P<mods>(?:(?:public|private|internal|protected|override|suspend|inline|"
    r"operator|infix|tailrec|external|expect|actual|open|abstract)\s+)*)fun\s+"
    r"(?:<[^>]*>\s*)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\("
)

NON_PUBLIC_MODIFIERS = {"private", "internal", "protected", "override"}

# Test seams are reset hooks, never part of the published surface.
EXEMPT_SUFFIXES = ("ForTesting",)

IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def fail(message: str) -> int:
    print(f"::error::ci_check_function_index_coverage: {message}")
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

    Deliberately re-uses the same minimal subset parser as
    ci_check_function_index.py so the guard stays stdlib-only.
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
                names.append(str(scalar(rest[len("name:"):])))
            continue
        if indent == 4 and stripped.startswith("name:"):
            names.append(str(scalar(stripped[len("name:"):])))
    return names


def documented_tokens(index_path: Path) -> set[str]:
    """Return the set of documented function names from the index.

    Rule per item 282: match against entry names in the structured
    `functions:` list instead of treating free-text as a token soup.

    - Backtick-enclosed code spans are documented function identifiers
      (e.g. `` `putString` / `getString` `` → `putString`, `getString`).
    - Structured references containing `.` or `/`
      (e.g. `ImmersiveModeState.load/toggle`) contribute every identifier
      token — `load` and `toggle` are real documented functions.
    - A plain single-word name (e.g. `configure`) is treated as a documented
      function name.
    - Plain multi-word titles without backticks or structure
      (e.g. `Loading Indicator`) are human-readable labels and contribute
      nothing — their words never retire a function's documentation
      obligation.
    """
    tokens: set[str] = set()
    for name in index_names(index_path):
        # Backtick-enclosed code spans are documented function identifiers.
        if "`" in name:
            tokens.update(re.findall(r"`([^`]+)`", name))
        # Structured references like "ImmersiveModeState.load/toggle" name
        # real Kotlin functions after a class/object qualifier.
        elif "." in name or "/" in name:
            tokens.update(IDENTIFIER_RE.findall(name))
        # Plain single-word name — treat the whole name as documented.
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            tokens.add(name)
        # Multi-word titles ("Loading Indicator", "Offline Fallback", ...)
        # contribute no covered functions.
    return tokens


def public_functions(main_dir: Path) -> list[tuple[str, str, int]]:
    found: list[tuple[str, str, int]] = []
    for path in sorted(main_dir.rglob("*.kt")):
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = FUN_RE.match(line)
            if not match:
                continue
            modifiers = set(match.group("mods").split())
            if modifiers & NON_PUBLIC_MODIFIERS:
                continue
            name = match.group("name")
            if name.endswith(EXEMPT_SUFFIXES):
                continue
            found.append((path.relative_to(main_dir).as_posix(), name, line_no))
    return found


def load_allowlist(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def main() -> int:
    args = sys.argv[1:]
    main_dir = DEFAULT_MAIN
    index_path = DEFAULT_INDEX
    allowlist_path = DEFAULT_ALLOWLIST
    i = 0
    while i < len(args):
        if args[i] == "--main" and i + 1 < len(args):
            main_dir = Path(args[i + 1])
            i += 2
        elif args[i] == "--index" and i + 1 < len(args):
            index_path = Path(args[i + 1])
            i += 2
        elif args[i] == "--allowlist" and i + 1 < len(args):
            allowlist_path = Path(args[i + 1])
            i += 2
        else:
            print(f"::error::ci_check_function_index_coverage: unknown argument: {args[i]}")
            return 2

    if not index_path.is_file():
        return fail(f"index missing: {index_path} — regenerate with `python3 scripts/export_function_index.py`")
    if not main_dir.is_dir():
        return fail(f"main source directory missing: {main_dir}")

    tokens = documented_tokens(index_path)
    allowlist = load_allowlist(allowlist_path)

    # Check for stale allowlist entries (entries that are now covered)
    indexed_names = index_names(index_path)
    stale_allowlist = sorted(entry for entry in allowlist if entry in indexed_names or entry in tokens)
    if stale_allowlist:
        print("Stale allowlist entries in ci_function_index_coverage_allowlist.txt:")
        for entry in stale_allowlist:
            print(f"  - {entry}")
        print(
            "Fix: remove stale entries from "
            "ci_function_index_coverage_allowlist.txt as they are now covered "
            "by the function index."
        )
        return 1

    # Orphan enforcement: every allowlisted name must match at least one
    # public function declared under main_dir.
    declared = {name for _, name, _ in public_functions(main_dir)}
    orphaned = sorted(entry for entry in allowlist if entry not in declared)
    if orphaned:
        print("Orphan entries in ci_function_index_coverage_allowlist.txt:")
        for entry in orphaned:
            print(f"  - {entry}")
        print(
            "Fix: remove orphan entries — they match no public function in "
            "app/src/main/java."
        )
        return 1

    undocumented = [
        (rel, name, line)
        for rel, name, line in public_functions(main_dir)
        if name not in tokens and name not in allowlist
    ]

    if undocumented:
        print("Public Kotlin functions with no entry in the function index:")
        for rel, name, line in undocumented:
            print(f"  - {rel}:{line}  fun {name}()")
        print(
            "\nFix: document the function in docs/FUNCTIONS.md and regenerate the index with\n"
            "  python3 scripts/export_function_index.py\n"
            "or add the name to `ci_function_index_coverage_allowlist.txt` when it is a\n"
            "test seam or adapter glue that does not belong in the published reference."
        )
        return 1

    print("OK: every public Kotlin function is covered by the function index or allowlisted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
