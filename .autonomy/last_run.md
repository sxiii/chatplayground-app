# Last Run (2026-11-29, cycle 32 — CI coverage guard)

## Baseline
- GitHub status API: **Partially Degraded Service** (minor, platform-wide indicator at www.githubstatus.com; not project-specific).
- Latest worker run `46218849098` (push `161ab4f`) **success** — full build, all unit tests, lint, ktlint, JaCoCo green.
- Working tree clean at HEAD `161ab4f`; no pending worker builds.

## Task Chosen
- Vision item 233 [LOW] CI coverage guard — Add a Python guard for new Kotlin production files without applicable tests, with explicit Android-only allowlisting. Chosen because it directly raises the bar on test coverage catching regressions early (uncovered production files = silent breakage risk), is self-contained, and passes locally before any worker round-trip.

## What Changed
1. **`ci_check_coverage.py`** — new guard that walks `app/src/main/java/**/*.kt`, asserts each production file has a matching test file whose name starts with the production stem and contains `Test` under `app/src/test/java/` or `app/src/androidTest/java/`, unless the file is listed in `ci_coverage_allowlist.txt`. Exits 1 with file list on violation, 0 otherwise.
2. **`ci_coverage_allowlist.txt`** — explicit allowlist for production files tested indirectly or by composite suites: `EncryptedSharedPreferencesStore.kt`, `EncryptedStore.kt`, `DataClearer.kt`, `GestureNavigationTarget.kt`, `ShortcutHelper.kt`.
3. **`scripts/test_ci_checks.py`** — added `CoverageGuardTest` with three cases (fails on uncovered file, passes when test file exists, passes when allowlisted); `CI_CHECK_COVERAGE` guard constant wired in.
4. **`.github/workflows/build.yml`** — added "Check Test Coverage" step after "Check Autonomy Directories", before the Kotlin style check.
5. **`.autonomy/vision.md`** — item 233 marked DONE with evidence.
6. **`.autonomy/ci_status.md`** — synced to latest green run `46218849098` / push `161ab4f`.
7. **`.autonomy/last_run.md`** — this file.

## Verification
- `python3 scripts/test_ci_checks.py` — **OK (29 tests)**, including 3 new coverage-guard self-tests.
- `python3 ci_check_coverage.py` — **OK**: all production files covered or allowlisted.
- `python3 scripts/check_kotlin_style.py` — **OK** (83 .kt files clean).
- `git diff --check` — **PASSED**.
- Worker run `46222113320` (push `a905198`) **success** — full build, all unit tests, lint, ktlint, JaCoCo and the new "Check Test Coverage" step green on GitHub workers.
- Gradle not run locally per project policy; GitHub worker is the compile/test authority.

## Next Actions
- Cycle closed; worker green at HEAD `a905198`, working tree clean.
- Open suggestions remaining: item 271 (re-entrant dialog guard), item 231 (immersive mode seam), item 90 (KMP port for DesktopModeHandler), item 55 (CI dependency caching/retry), item 261 (auto-record latest green run into autonomy files), item 263 (pre-push hook).
