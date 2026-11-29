#!/usr/bin/env python3
"""Guard: verify each Kotlin production file has a matching test file or is explicitly allowlisted.

A production file under `app/src/main/java/**/*.kt` requires a matching test file whose name starts
with the same prefix and ends with `Test.kt` in `app/src/test/java/` or `app/src/androidTest/java/`,
or it must be listed in `ci_coverage_allowlist.txt`.
"""

import pathlib
import sys

ALLOWLIST_FILE = pathlib.Path("ci_coverage_allowlist.txt")


def load_allowlist() -> set[str]:
    if not ALLOWLIST_FILE.is_file():
        return set()
    return {
        line.strip()
        for line in ALLOWLIST_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def find_kotlin_files(dir_path: pathlib.Path) -> list[pathlib.Path]:
    if not dir_path.is_dir():
        return []
    return sorted(dir_path.rglob("*.kt"))


def main() -> int:
    # Resolve roots relative to the script location / working directory
    proj_root = pathlib.Path(".")
    main_dir = proj_root / "app" / "src" / "main" / "java"
    test_dir = proj_root / "app" / "src" / "test" / "java"
    androidTest_dir = proj_root / "app" / "src" / "androidTest" / "java"

    prod_files = find_kotlin_files(main_dir)
    test_files = find_kotlin_files(test_dir) + find_kotlin_files(androidTest_dir)

    test_names = {tf.name for tf in test_files}
    allowlist = load_allowlist()

    uncovered: list[str] = []

    for pf in prod_files:
        p_name = pf.name
        if p_name in allowlist:
            continue

        p_stem = pf.stem
        # Check if a test file with matching prefix exists, e.g., XTest.kt or XInstrumentedTest.kt
        # or any test file that starts with X and ends with Test.kt or contains Test.
        has_test = False
        for tn in test_names:
            if tn.startswith(p_stem) and "Test" in tn:
                has_test = True
                break

        if not has_test:
            uncovered.append(f"{pf.relative_to(proj_root)} (missing test)")

    if uncovered:
        print("Missing tests for the following production Kotlin files:")
        for item in uncovered:
            print(f"  - {item}")
        print("\nFix: Write a test file, or add the file to `ci_coverage_allowlist.txt`.")
        return 1

    print("OK: All Kotlin production files have matching test coverage or are allowlisted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
