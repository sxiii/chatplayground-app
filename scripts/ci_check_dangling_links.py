#!/usr/bin/env python3
"""Check all Markdown files in a directory tree for dangling relative links.

Scans markdown files for inline links `[text](target)` and checks that any
relative target file exists on disk. Ignores http/https/mailto URLs and pure
fragment anchors (#heading).

Stdlib only. Scans the current working directory by default; pass `--root <dir>`
to scan a different tree. Exits 0 on success, non-zero with details when
dangling links exist.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Matches markdown inline links: [text](target)
LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')

# Matches inline code spans (`code`) and fenced code blocks (```...```) so their
# contents are not mistaken for links.
CODE_SPAN_RE = re.compile(r'`[^`]*`')
FENCED_BLOCK_RE = re.compile(r'```[\s\S]*?```')

def strip_code_segments(content: str) -> str:
    """Remove fenced code blocks and inline code spans so their contents are not scanned."""
    content = FENCED_BLOCK_RE.sub('', content)
    content = CODE_SPAN_RE.sub('', content)
    return content

def check_dangling_links(root: Path) -> list[str]:
    errors: list[str] = []
    md_files = [
        p for p in root.rglob("*.md")
        if ".git" not in p.relative_to(root).parts
        and "build" not in p.relative_to(root).parts
    ]

    for md in md_files:
        content = md.read_text(encoding="utf-8", errors="ignore")
        content = strip_code_segments(content)
        for match in LINK_RE.finditer(content):
            text, target = match.groups()
            target = target.strip()

            # Ignore external links, mailto, and pure anchor references
            if target.startswith(("http://", "https://", "mailto:", "#", "tel:")):
                continue

            # Strip anchor fragment if present (e.g., docs/FUNCTIONS.md#section)
            if "#" in target:
                target_path_part, _ = target.split("#", 1)
            else:
                target_path_part = target

            if not target_path_part:
                continue  # empty target or pure anchor like [](#foo)

            # Resolve target relative to the markdown file's directory,
            # or repo root if target is absolute-looking.
            if target_path_part.startswith("/"):
                resolved = (root / target_path_part.lstrip("/")).resolve()
            else:
                resolved = (md.parent / target_path_part).resolve()

            if not resolved.exists():
                rel_md = md.relative_to(root)
                errors.append(
                    f"{rel_md}: dangling link '[{text}]({target})' -> "
                    f"{target_path_part} not found"
                )

    return errors

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check markdown files for dangling relative links."
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Directory tree to scan (default: current working directory).",
    )
    args = parser.parse_args()
    root = Path(args.root).resolve()

    errors = check_dangling_links(root)
    if errors:
        print("Dangling markdown links found:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("Dangling links guard: OK")
    return 0

if __name__ == "__main__":
    sys.exit(main())
