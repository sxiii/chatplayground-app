#!/usr/bin/env python3

"""Guard: public Kotlin functions must be documented (KDoc) or marked non-public.

Scans public functions in app/src/main/java/**/*.kt and fails when any public
function lacks a preceding KDoc comment (/** ... */).

Scope:
- declarations under app/src/main/java/**/*.kt
- functions that are not explicitly private / internal / protected / override
- test-only seams (*ForTesting) are exempt

Usage:
    python3 ci_check_public_api_docs.py [--main app/src/main/java] [--allowlist path]

Exit codes: 0 = canonical, 1 = violation, 2 = usage error.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_MAIN = Path("app/src/main/java")
DEFAULT_ALLOWLIST = Path("ci_public_api_docs_allowlist.txt")
EXEMPT_SUFFIXES = ("ForTesting",)
NON_PUBLIC_MODIFIERS = {"private", "internal", "protected", "override"}

# A KDoc block: /** ... */ — can span multiple lines.
KDOC_OPEN_RE = re.compile(r"/\*\*")
KDOC_CLOSE_RE = re.compile(r"\*/")

# Any declaration keyword resets the KDoc association so a KDoc above a
# class header does not document every function inside that class.
DECL_RE = re.compile(
    r"^\s*(?:(?:public|private|internal|protected|override|suspend|inline|operator|"
    r"infix|tailrec|external|expect|actual|open|abstract|final|sealed|data|"
    r"class|object|interface|enum|annotation|companion|val|var|typealias|fun)\s+)"
)

# Matches a `fun` declaration (optionally with modifiers and generics).
# \b ensures we don't match `fun` inside identifiers like `function`.
FUN_RE = re.compile(
    r"\b(?P<mods>(?:public\s+|private\s+|internal\s+|protected\s+|override\s+"
    r"|suspend\s+|inline\s+|operator\s+|infix\s+|tailrec\s+|external\s+"
    r"|expect\s+|actual\s+|open\s+|abstract\s+)*)fun\s+"
    r"(?:<[^>]*>\s*)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\("
)


def load_allowlist(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def scan_file(
    path: Path, main_dir: Path, allowlist: set[str]
) -> list[tuple[str, int, str]]:
    """Return [(relative_path, line_no)] for public functions lacking KDoc."""
    findings: list[tuple[str, int, str]] = []
    kdoc_open = False  # True when a multi-line KDoc block started and hasn't closed
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return findings

    for line_no, line in enumerate(lines, 1):
        match = FUN_RE.search(line)

        if match:
            mods = set((match.group("mods") or "").split())
            name = match.group("name")

            if not (mods & NON_PUBLIC_MODIFIERS) and not name.endswith(EXEMPT_SUFFIXES):
                # A KDoc on the same line (before the fun keyword) counts.
                has_same_line_kdoc = KDOC_OPEN_RE.search(line[: match.start()]) is not None
                if (
                    not kdoc_open
                    and not has_same_line_kdoc
                    and name not in allowlist
                ):
                    findings.append(
                        (path.relative_to(main_dir).as_posix(), line_no, name)
                    )

            # Update kdoc state: does this line start or end a KDoc block?
            if KDOC_OPEN_RE.search(line):
                kdoc_open = True
            if KDOC_CLOSE_RE.search(line):
                kdoc_open = False
            continue

        # No fun match — update KDoc open/close state for this line
        if KDOC_OPEN_RE.search(line):
            kdoc_open = True
        if KDOC_CLOSE_RE.search(line):
            kdoc_open = False
        if DECL_RE.match(line):
            kdoc_open = False

    return findings


def public_function_names(main_dir: Path) -> set[str]:
    """Return every public (non-exempt) function name declared under main_dir.

    Used for orphan enforcement: an allowlist entry that matches no declared
    public function is drift — the allowlist must only hold names that exist.
    """
    names: set[str] = set()
    for path in sorted(main_dir.rglob("*.kt")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            match = FUN_RE.search(line)
            if not match:
                continue
            mods = set((match.group("mods") or "").split())
            name = match.group("name")
            if not (mods & NON_PUBLIC_MODIFIERS) and not name.endswith(EXEMPT_SUFFIXES):
                names.add(name)
    return names


def main() -> int:
    args = sys.argv[1:]
    main_dir = DEFAULT_MAIN
    allowlist_path = DEFAULT_ALLOWLIST
    i = 0
    while i < len(args):
        if args[i] == "--main" and i + 1 < len(args):
            main_dir = Path(args[i + 1])
            i += 2
        elif args[i] == "--allowlist" and i + 1 < len(args):
            allowlist_path = Path(args[i + 1])
            i += 2
        else:
            print(
                "Usage: python3 ci_check_public_api_docs.py "
                "[--main app/src/main/java] [--allowlist path]"
            )
            return 2

    if not main_dir.is_dir():
        print(f"Error: Main source directory missing: {main_dir}")
        return 1

    allowlist = load_allowlist(allowlist_path)

    # Orphan enforcement: every allowlisted name must match at least one
    # public function actually declared under main_dir.
    declared = public_function_names(main_dir)
    orphaned = sorted(entry for entry in allowlist if entry not in declared)
    if orphaned:
        print("Orphan entries in ci_public_api_docs_allowlist.txt:")
        for entry in orphaned:
            print(f"  - {entry}")
        print("Fix: remove orphan entries — they match no public function in app/src/main/java.")
        return 1

    undocumented: list[tuple[str, int, str]] = []
    for path in sorted(main_dir.rglob("*.kt")):
        undocumented.extend(scan_file(path, main_dir, allowlist))

    if undocumented:
        print("Public Kotlin functions found without KDoc or non-public modifiers:")
        for rel, line, name in undocumented:
            print(f"  - {rel}:{line} — function `{name}`")
        print(
            "\nFix: Add a KDoc comment (/** ... */) before the function declaration, "
            "or make the function `internal` / `private`.\n"
            "Pre-existing gaps only: add the name to `ci_public_api_docs_allowlist.txt` "
            "and the allowlist must shrink over time (no new entries)."
        )
        return 1

    print("OK: All public Kotlin functions have KDoc or are explicitly non-public.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
