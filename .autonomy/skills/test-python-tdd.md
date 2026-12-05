---
name: test-python-tdd
description: "Run the test_ci_checks.py suite with TDD verification"
version: "1.0.0"
author: "Hermes Agent"
---

When TDD debugging reveals a failing test harness (not production logic), the approach is:

1. **Verify the guard is correct** — build a standalone probe that runs the guard in isolation with controlled environment variables.
2. **Diagnose the harness** — if the guard passes in isolation, the test harness is missing critical setup (e.g., env vars, PATH manipulation).
3. **Add the minimal fix** — extend the test harness to inject the missing pieces.
4. **Verify GREEN** — all targeted tests pass, then full suite passes.

This pattern was used to fix `PythonStyleChangedFilesGuardTest` where the test harness didn't pass `env` to `subprocess.run`, causing `CHANGED_KOTLIN_GIT` to never reach `check_changed_python.py`.