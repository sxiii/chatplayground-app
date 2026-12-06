#!/usr/bin/env python3
"""Self-tests for the repository's CI guard scripts.

Every guard in this repo is exit-code-only:
``ci_check_tests.py``, ``ci_check_robolectric_sdk.py``,
``ci_check_autonomy_dirs.py`` and ``scripts/check_kotlin_style.py``.

That makes a silent regression indistinguishable from a clean repo: a guard
that always returns 0 looks exactly like a guard that finds nothing wrong.
These self-tests close that gap. For each guard they build a throwaway
directory, plant a *known-bad* fixture, run the guard, and assert it exits
non-zero. A matching *known-good* fixture is asserted to exit 0 so the guard is
proven to discriminate - not merely to always fail (which a
``sys.exit(1)``-on-any-input stub would also satisfy).

Stdlib only; no Java, Gradle, network, or Android SDK, so it runs in the same
second as the other checks and can be run locally before a push:

    python3 scripts/test_ci_checks.py

Exit code 0 when every guard behaves, 1 when a guard stopped detecting its
defect (or started rejecting valid input).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

PRE_PUSH_HOOK = REPO_ROOT / ".githooks" / "pre-push"
PRE_COMMIT_HOOK = REPO_ROOT / ".githooks" / "pre-commit"
POST_PUSH_HOOK = REPO_ROOT / ".githooks" / "post-push"

CI_CHECK_TESTS = REPO_ROOT / "ci_check_tests.py"
CI_CHECK_ROBOLECTRIC = REPO_ROOT / "ci_check_robolectric_sdk.py"
CI_CHECK_AUTONOMY = REPO_ROOT / "ci_check_autonomy_dirs.py"
CI_CHECK_COVERAGE = REPO_ROOT / "ci_check_coverage.py"
CI_CHECK_FUNCTION_INDEX_COVERAGE = REPO_ROOT / "ci_check_function_index_coverage.py"
CHECK_KOTLIN_STYLE = REPO_ROOT / "scripts" / "check_kotlin_style.py"
CHECK_CHANGED_KOTLIN = REPO_ROOT / "scripts" / "check_changed_kotlin.py"
CHECK_CHANGED_PYTHON = REPO_ROOT / "scripts" / "check_changed_python.py"
CHECK_PYTHON_STYLE = REPO_ROOT / "scripts" / "check_python_style.py"
RECORD_LATEST_GREEN_RUN = REPO_ROOT / "scripts" / "record_latest_green_run.py"
CI_CHECK_STATUS_FRESHNESS = REPO_ROOT / "scripts" / "check_ci_status_freshness.py"
CI_CHECK_EVIDENCE = REPO_ROOT / "scripts" / "ci_check_evidence.py"
CI_CHECK_PUBLIC_API_DOCS = REPO_ROOT / "ci_check_public_api_docs.py"
CI_CHECK_FUNCTION_INDEX_TEST_COVERAGE = REPO_ROOT / "ci_check_function_index_test_coverage.py"
CI_CHECK_DANGLING_LINKS = REPO_ROOT / "scripts" / "ci_check_dangling_links.py"
BUILD_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "build.yml"



class PublicApiDocsGuardTest(unittest.TestCase):
    def test_fails_when_public_function_lacks_kdoc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/Foo.kt", "class Foo { fun bar() {} }")
            result = run_guard(CI_CHECK_PUBLIC_API_DOCS, tmp_path)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("bar", result.stdout)

    def test_passes_when_public_function_has_kdoc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/Foo.kt", "class Foo { /** KDoc */ fun bar() {} }")
            result = run_guard(CI_CHECK_PUBLIC_API_DOCS, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_function_is_internal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/Foo.kt", "class Foo { internal fun bar() {} }")
            result = run_guard(CI_CHECK_PUBLIC_API_DOCS, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_public_function_is_allowlisted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/Foo.kt", "class Foo { fun bar() {} }")
            write_file(tmp_path, "ci_public_api_docs_allowlist.txt", "bar\n")
            result = run_guard(CI_CHECK_PUBLIC_API_DOCS, tmp_path, "--allowlist", "ci_public_api_docs_allowlist.txt")
        self.assertEqual(result.returncode, 0, result.stdout)



def run_guard(script: Path, cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Run *script* with *cwd* as the working directory (guards read CWD).

    When *env* is given it is passed to the child process; otherwise the
    caller's environment is inherited unchanged (existing behaviour).
    """
    return subprocess.run(
        [PY, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
    )


def write_file(root: Path, relpath: str, content: str) -> Path:
    path = root / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


class CiCheckTestsGuardTest(unittest.TestCase):
    """``ci_check_tests.py`` must fail when no results or failures exist."""

    def test_fails_when_junit_results_directory_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_guard(CI_CHECK_TESTS, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("No JUnit XML", result.stdout)

    def test_fails_when_junit_results_directory_is_empty(self) -> None:
        """The guard should fail when junit-results/ exists but contains no XML files."""
        with tempfile.TemporaryDirectory() as tmp:
            write_file(Path(tmp), "junit-results/.gitkeep", "")
            result = run_guard(CI_CHECK_TESTS, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("No JUnit XML", result.stdout)

    def test_fails_when_a_suite_reports_a_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                Path(tmp),
                "junit-results/TEST-Foo.xml",
                '<testsuite name="Foo" tests="1" failures="1" errors="0"></testsuite>',
            )
            result = run_guard(CI_CHECK_TESTS, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Foo", result.stdout)

    def test_fails_when_a_suite_reports_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                Path(tmp),
                "junit-results/TEST-Foo.xml",
                '<testsuite name="Foo" tests="1" failures="0" errors="1"></testsuite>',
            )
            result = run_guard(CI_CHECK_TESTS, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_passes_with_a_clean_passing_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                Path(tmp),
                "junit-results/TEST-Foo.xml",
                '<testsuite name="Foo" tests="1" failures="0" errors="0"><testcase name="works"/></testsuite>',
            )
            result = run_guard(CI_CHECK_TESTS, Path(tmp))
        self.assertEqual(result.returncode, 0, result.stdout)


class RobolectricSdkGuardTest(unittest.TestCase):
    """``ci_check_robolectric_sdk.py`` must reject un-centralised SDK setup."""

    def _properties(self, root: Path, sdk: str) -> None:
        write_file(
            root, "app/src/test/resources/robolectric.properties", f"sdk={sdk}\n"
        )

    def test_fails_when_properties_file_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_file(Path(tmp), "app/src/main/java/Foo.kt", "class Foo\n")
            result = run_guard(CI_CHECK_ROBOLECTRIC, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("missing", result.stdout)

    def test_fails_when_properties_sdk_is_not_the_expected_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._properties(Path(tmp), "30")
            write_file(Path(tmp), "app/src/main/java/Foo.kt", "class Foo\n")
            result = run_guard(CI_CHECK_ROBOLECTRIC, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("expected exactly", result.stdout)

    def test_fails_when_a_test_class_pins_an_sdk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._properties(Path(tmp), "26")
            write_file(
                Path(tmp),
                "app/src/test/java/FooTest.kt",
                "@Config(sdk = [34])\nclass FooTest\n",
            )
            result = run_guard(CI_CHECK_ROBOLECTRIC, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("FooTest.kt", result.stdout)

    def test_passes_when_centralised(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._properties(Path(tmp), "26")
            write_file(Path(tmp), "app/src/test/java/FooTest.kt", "class FooTest\n")
            result = run_guard(CI_CHECK_ROBOLECTRIC, Path(tmp))
        self.assertEqual(result.returncode, 0, result.stdout)


class AutonomyDirsGuardTest(unittest.TestCase):
    """``ci_check_autonomy_dirs.py`` must reject stray ``autonomy/`` dirs."""

    def test_fails_when_canonical_directory_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_guard(CI_CHECK_AUTONOMY, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(".autonomy", result.stdout)

    def test_fails_when_a_stray_autonomy_directory_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".autonomy").mkdir()
            (Path(tmp) / "autonomy").mkdir()
            result = run_guard(CI_CHECK_AUTONOMY, Path(tmp))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("stray", result.stdout)

    def test_passes_when_only_canonical_directory_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".autonomy").mkdir()
            result = run_guard(CI_CHECK_AUTONOMY, Path(tmp))
        self.assertEqual(result.returncode, 0, result.stdout)


class KotlinStyleGuardTest(unittest.TestCase):
    """``scripts/check_kotlin_style.py`` must reject the ktlint traps."""

    def _check(self, tmp: str, content: str) -> subprocess.CompletedProcess:
        bad = write_file(Path(tmp), "Bad.kt", content)
        return run_guard(CHECK_KOTLIN_STYLE, Path(tmp), str(bad))

    def test_fails_when_file_has_no_final_newline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, "class Foo")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("final-newline", result.stdout)

    def test_fails_when_line_has_trailing_whitespace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, "class Foo   \n")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("trailing", result.stdout.lower())

    def test_fails_when_line_is_tab_indented(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, "class Foo {\n\tval x = 1\n}\n")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("indent", result.stdout.lower())

    def test_fails_when_multiline_expression_starts_on_same_line(self) -> None:
        """A multiline expression must start on a new line (ktlint standard:multiline-expression-wrapping)."""
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, (
                "val urls = listOf(\n"
                '    "https://example.com/a",\n'
                '    "https://example.com/b",\n'
                ")\n"
            ))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("multiline-expression", result.stdout.lower())

    def test_passes_when_multiline_expression_starts_on_new_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, "val urls =\n    listOf(\n        \"a\",\n        \"b\",\n    )\n")
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_file_is_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(tmp, "class Foo {\n    val x = 1\n}\n")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_fails_when_file_has_unused_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content = "import org.junit.Assert.assertTrue\n\nclass Foo {\n    val x = 1\n}\n"
            result = self._check(tmp, content)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("unused-import", result.stdout.lower())

    def test_fix_removes_unused_import_line(self) -> None:
        """--fix must delete an unused-import line so the file is left clean."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = write_file(
                Path(tmp),
                "Bad.kt",
                "import org.junit.Assert.assertTrue\n\nclass Foo {\n    val x = 1\n}\n",
            )
            result = run_guard(CHECK_KOTLIN_STYLE, Path(tmp), "--fix", str(bad))
            self.assertEqual(result.returncode, 0, result.stdout)
            content = bad.read_text(encoding="utf-8")
            self.assertNotIn("assertTrue", content)
            self.assertIn("class Foo", content)
            self.assertTrue(content.endswith("\n"))

    def test_fix_reports_one_rewritten_file_for_a_single_file(self) -> None:
        """The rewritten-file count must not double-count an unused-import fix."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = write_file(
                Path(tmp),
                "Bad.kt",
                "import org.junit.Assert.assertTrue\n\nclass Foo {\n    val x = 1\n}\n",
            )
            result = run_guard(CHECK_KOTLIN_STYLE, Path(tmp), "--fix", str(bad))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("1 file(s) rewritten", result.stdout)
            self.assertNotIn("2 file(s) rewritten", result.stdout)

    def test_fix_removes_trailing_whitespace(self) -> None:
        """--fix must remove trailing whitespace on lines."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = write_file(
                Path(tmp),
                "Bad.kt",
                "class Foo {   \n    val x = 1 \n}\n",
            )
            result = run_guard(CHECK_KOTLIN_STYLE, Path(tmp), "--fix", str(bad))
            self.assertEqual(result.returncode, 0, result.stdout)
            content = bad.read_text(encoding="utf-8")
            for line in content.splitlines():
                self.assertEqual(line, line.rstrip(), f"Line has trailing whitespace: {repr(line)}")

    def test_passes_when_delegate_getvalue_import_is_present(self) -> None:
        """`by` delegates use getValue without naming it; retain the import."""
        with tempfile.TemporaryDirectory() as tmp:
            content = (
                "import androidx.compose.runtime.getValue\n"
                "import androidx.compose.runtime.mutableStateOf\n"
                "\nclass Foo {\n    val theme by mutableStateOf(0)\n}\n"
            )
            result = self._check(tmp, content)
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_operator_plus_import_is_present(self) -> None:
        """Operator extensions are used through syntax, not identifiers."""
        with tempfile.TemporaryDirectory() as tmp:
            content = (
                "import com.example.money.plus\n"
                "import com.example.money.Money\n"
                "\nfun total(a: Money, b: Money): Money = a + b\n"
            )
            result = self._check(tmp, content)
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_fails_when_unused_regular_import_coexists_with_synthetic_import(self) -> None:
        """Allowing syntactic imports must still catch ordinary unused imports."""
        with tempfile.TemporaryDirectory() as tmp:
            content = (
                "import androidx.compose.runtime.getValue\n"
                "import androidx.compose.runtime.mutableStateOf\n"
                "import org.junit.Assert.assertTrue\n"
                "\nclass Foo {\n    val theme by mutableStateOf(0)\n}\n"
            )
            result = self._check(tmp, content)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("assertTrue", result.stdout)

    def test_fix_does_not_leave_leading_blank_line(self) -> None:
        """--fix must drop a leading blank line left after removing the first import line.

        Removing `import ...\n` at the top of the file leaves `\nclass Foo...`,
        which ktlint's standard:no-empty-first-line-in-file rejects.
        """
        with tempfile.TemporaryDirectory() as tmp:
            bad = write_file(
                Path(tmp),
                "Bad.kt",
                "import org.junit.Assert.assertTrue\n\nclass Foo {\n    val x = 1\n}\n",
            )
            result = run_guard(CHECK_KOTLIN_STYLE, Path(tmp), "--fix", str(bad))
            self.assertEqual(result.returncode, 0, result.stdout)
            content = bad.read_text(encoding="utf-8")
            self.assertFalse(content.startswith("\n"), repr(content[:60]))
            self.assertTrue(content.startswith("class Foo"), repr(content[:60]))

    def test_fix_preserves_imports_used_by_kotlin_syntax(self) -> None:
        """`--fix` must not remove imports used implicitly by language syntax."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = write_file(
                Path(tmp),
                "Bad.kt",
                "import androidx.compose.runtime.getValue\n"
                "import androidx.compose.runtime.mutableStateOf\n"
                "\nclass Foo {\n    val theme by mutableStateOf(0)\n}\n",
            )
            result = run_guard(CHECK_KOTLIN_STYLE, Path(tmp), "--fix", str(bad))
            content = bad.read_text(encoding="utf-8")
            self.assertIn("import androidx.compose.runtime.getValue", content)
            self.assertIn("import androidx.compose.runtime.mutableStateOf", content)
            self.assertIn("class Foo", content)

    def test_keeps_import_when_name_appears_only_in_string_literal(self) -> None:
        """A name referenced only inside a string is not real usage — keep the import."""
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(
                tmp,
                'import com.example.Foo\n'
                '\n'
                'class Bar {\n'
                '  val clazz = "com.example.Foo" // reflection target\n'
                '}\n',
            )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("unused-import", result.stdout.lower())

    def test_keeps_import_when_name_appears_only_in_comment(self) -> None:
        """A name referenced only inside a comment is not real usage — keep the import."""
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(
                tmp,
                'import com.example.Foo\n'
                '\n'
                'class Bar {\n'
                '  // TODO: use com.example.Foo later\n'
                '}\n',
            )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("unused-import", result.stdout.lower())

    def test_flags_import_when_name_only_in_string_and_not_elsewhere_is_still_unused(self) -> None:
        """Sanity: an import whose name appears nowhere real is still flagged."""
        with tempfile.TemporaryDirectory() as tmp:
            result = self._check(
                tmp,
                'import com.example.Unused\n'
                '\n'
                'class Bar {\n'
                '  // some comment\n'
                '}\n',
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("unused-import", result.stdout.lower())


class InstrumentationWorkflowGuardTest(unittest.TestCase):
    """The instrumentation APK compile step must fail closed."""

    def test_android_test_assembly_is_not_masked(self) -> None:
        workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
        step_start = workflow.index("name: Assemble Android Test APK")
        step_end = workflow.index("name: Run Unit Tests", step_start)
        step = workflow[step_start:step_end]
        self.assertIn("./gradlew :app:assembleAndroidTest", step)
        self.assertNotIn("|| true", step)


class CiStatusFreshnessWorkflowTest(unittest.TestCase):
    """The ``check_ci_status_freshness.py`` guard must run on the worker so
    stale autonomy CI evidence fails the build instead of persisting across
    green builds (vision #315).
    """

    def test_build_yml_runs_freshness_guard(self) -> None:
        workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
        # Find the step that runs the freshness guard.
        start = workflow.index("name: Verify CI Status Freshness")
        end = workflow.index("\n      - name:", start + 1)
        step = workflow[start:end]
        self.assertIn("python3 scripts/check_ci_status_freshness.py", step)
        self.assertIn("GH_TOKEN: ${{ github.token }}", step)

    def test_freshness_guard_runs_after_evidence_record(self) -> None:
        """The freshness check must run after the status files are recorded
        for the current run, so a just-recorded green run is not flagged stale.
        """
        workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
        record_idx = workflow.index("name: Record Latest Green Run into Autonomy Status Files")
        fresh_idx = workflow.index("name: Verify CI Status Freshness")
        self.assertLess(record_idx, fresh_idx)


class CoverageGuardTest(unittest.TestCase):
    """``ci_check_coverage.py`` must ensure production files have tests."""

    def test_fails_when_production_file_is_uncovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/com/example/Uncovered.kt", "class Uncovered")
            result = run_guard(CI_CHECK_COVERAGE, tmp_path)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Uncovered.kt", result.stdout)

    def test_passes_when_test_file_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/com/example/Covered.kt", "class Covered")
            write_file(tmp_path, "app/src/test/java/com/example/CoveredTest.kt", "class CoveredTest")
            result = run_guard(CI_CHECK_COVERAGE, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_allowlisted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "app/src/main/java/com/example/AndroidOnly.kt", "class AndroidOnly")
            write_file(tmp_path, "ci_coverage_allowlist.txt", "AndroidOnly.kt\n")
            result = run_guard(CI_CHECK_COVERAGE, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout)


class PythonStyleGuardTest(unittest.TestCase):
    def test_fails_on_syntax_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "scripts/bad.py", "if True\n    pass")
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SyntaxError", result.stdout + result.stderr)

    def test_fails_on_trailing_whitespace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "scripts/bad.py", "x = 1 \n")
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("trailing whitespace", result.stdout + result.stderr)

    def test_fails_on_line_too_long(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            long_line = "x = " + "1" * 120 + "\n"
            write_file(tmp_path, "scripts/bad.py", long_line)
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("line too long", result.stdout + result.stderr)

    def test_fails_on_duplicate_imports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "scripts/bad.py", "import os\nimport os\n")
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate-import", result.stdout + result.stderr)

    def test_allows_lazy_import_inside_function_when_also_at_top_level(self) -> None:
        """Column-zero scope allows intentional lazy imports inside functions."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(
                tmp_path,
                "scripts/good.py",
                "import os\n\n\ndef f() -> str:\n    import os\n    return os.getcwd()\n",
            )
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_passes_on_clean_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            write_file(tmp_path, "scripts/good.py", '"""Doc."""\nx = 1\n')
            result = run_guard(CHECK_PYTHON_STYLE, tmp_path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class PythonStyleWorkflowGuardTest(unittest.TestCase):
    def test_build_yml_runs_python_style_guard(self) -> None:
        workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("scripts/check_changed_python.py origin/main", workflow)

    def test_pre_push_runs_python_style_guard(self) -> None:
        hook = PRE_PUSH_HOOK.read_text(encoding="utf-8")
        self.assertIn("scripts/check_python_style.py", hook)


class PrePushWorkflowGuardTest(unittest.TestCase):
    """The ``.githooks/pre-push`` guard must also run on the worker so its
    rules (changed-file style checks, autonomy status files committed
    together, git diff --check) are enforced even when ``core.hooksPath`` is
    not installed on the worker (vision #317 / #321 / #331).
    """

    def test_build_yml_runs_pre_push_guard(self) -> None:
        workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
        start = workflow.index("name: Run Pre-Push Guard on Changed Files")
        end = workflow.index("\n      - name:", start + 1)
        step = workflow[start:end]
        self.assertIn("python3 .githooks/pre-push --", step)
        self.assertIn("git diff --name-only", step)


class PythonStyleChangedFilesGuardTest(unittest.TestCase):
    def test_fails_on_changed_bad_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad = tmp_path / "scripts" / "bad.py"
            bad.parent.mkdir()
            bad.write_text("x = 1 \n", encoding="utf-8")
            fake_git = tmp_path / "git"
            fake_git.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "if 'diff' in sys.argv or 'ls-files' in sys.argv:\n"
                "    print('scripts/bad.py')\n"
                "exit(0)\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
            env["CHANGED_KOTLIN_GIT"] = str(fake_git)
            result = run_guard(CHECK_CHANGED_PYTHON, tmp_path, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("trailing whitespace", result.stdout + result.stderr)

    def test_passes_on_clean_changed_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good = tmp_path / "scripts" / "good.py"
            good.parent.mkdir()
            good.write_text('"""Doc."""\nx = 1\n', encoding="utf-8")
            fake_git = tmp_path / "git"
            fake_git.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "if 'diff' in sys.argv or 'ls-files' in sys.argv:\n"
                "    print('scripts/good.py')\n"
                "exit(0)\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
            env["CHANGED_KOTLIN_GIT"] = str(fake_git)
            result = run_guard(CHECK_CHANGED_PYTHON, tmp_path, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

PRE_PUSH_HOOK = REPO_ROOT / ".githooks" / "pre-push"
PRE_COMMIT_HOOK = REPO_ROOT / ".githooks" / "pre-commit"

PRE_PUSH_HOOK_ACTIVE = os.environ.get("PRE_PUSH_HOOK_ACTIVE") == "1"


@unittest.skipIf(
    PRE_PUSH_HOOK_ACTIVE,
    "skip when invoked by the pre-push hook itself (mutual exclusion to avoid recursion/fork bomb)",
)
class PrePushHookTest(unittest.TestCase):
    """The ``.githooks/pre-push`` hook must block pushes that violate Kotlin style."""

    def test_hook_exists_and_is_executable(self) -> None:
        self.assertTrue(PRE_PUSH_HOOK.exists(), f"missing {PRE_PUSH_HOOK}")
        self.assertTrue(os.access(str(PRE_PUSH_HOOK), os.X_OK), f"{PRE_PUSH_HOOK} not executable")

    def test_hook_blocks_push_with_style_violation(self) -> None:
        """A pushed .kt file missing a final newline must cause exit non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "Bad.kt"
            bad.write_text("class Bad\nclass Worse", encoding="utf-8")  # no final newline
            result = run_guard(PRE_PUSH_HOOK, REPO_ROOT, str(bad))
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("final-newline", result.stdout.lower())

    def test_hook_allows_clean_files(self) -> None:
        """A committed .kt file with valid style must cause exit zero."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good = tmp_path / "Good.kt"
            good.write_text("class Good {\n    val x = 1}\n", encoding="utf-8")
            passing_script = tmp_path / "passing_checks.py"
            passing_script.write_text(
                "import sys\nprint('CI checks passed')\nsys.exit(0)\n",
                encoding="utf-8",
            )
            fake_git = tmp_path / "git"
            fake_git.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_git.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
            env["PRE_PUSH_CI_CHECKS_SCRIPT"] = str(passing_script)
            result = subprocess.run(
                [str(PRE_PUSH_HOOK), str(good)],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_scopes_diff_check_to_changed_files(self) -> None:
        """The diff guard must inspect the same files as the Kotlin style guard."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good = tmp_path / "Good.kt"
            good.write_text("class Good {\n    val x = 1}\n", encoding="utf-8")
            log = tmp_path / "git-args.txt"
            fake_git = tmp_path / "git"
            fake_git.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys\n"
                f"pathlib.Path({str(log)!r}).write_text(' '.join(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            passing_script = tmp_path / "passing_checks.py"
            passing_script.write_text(
                "import sys\nprint('CI checks passed')\nsys.exit(0)\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
            env["PRE_PUSH_CI_CHECKS_SCRIPT"] = str(passing_script)
            result = subprocess.run(
                [str(PRE_PUSH_HOOK), str(good)],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(log.read_text(encoding="utf-8"), f"diff --check -- {good}")

    def test_hook_blocks_push_when_only_one_autonomy_file_staged(self) -> None:
        """A push touching ci_status.md without ci_status.json and last_run.md must be blocked."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("ci_status.md", "ci_status.json", "last_run.md"):
                (root / name).write_text("# status\n", encoding="utf-8")
            result = run_guard(PRE_PUSH_HOOK, root, str(root / "ci_status.md"))
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("autonomy", (result.stdout + result.stderr).lower())

    def test_hook_blocks_push_when_two_autonomy_files_staged(self) -> None:
        """A push touching two of the three autonomy files must be blocked."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("ci_status.md", "ci_status.json"):
                (root / name).write_text("# status\n", encoding="utf-8")
            result = run_guard(PRE_PUSH_HOOK, root, str(root / "ci_status.md"), str(root / "ci_status.json"))
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_allows_push_when_all_three_autonomy_files_staged(self) -> None:
        """A push touching all three autonomy files must be allowed."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("ci_status.md", "ci_status.json", "last_run.md"):
                (root / name).write_text("# status\n", encoding="utf-8")
            result = run_guard(PRE_PUSH_HOOK, root,
                str(root / "ci_status.md"),
                str(root / "ci_status.json"),
                str(root / "last_run.md"))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_allows_push_when_no_autonomy_files_staged(self) -> None:
        """A push touching no autonomy files must be allowed."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Readme\n", encoding="utf-8")
            result = run_guard(PRE_PUSH_HOOK, root, str(root / "README.md"))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_blocks_push_with_stale_autonomy_evidence(self) -> None:
        """A push touching autonomy files whose recorded worker SHA lags the
        latest green run must be blocked locally (vision item 318).

        The freshness guard is enforced locally before the push; on CI
        workers (``GITHUB_ACTIONS=true``) it is skipped because CI records
        the green run afterwards via ``record_latest_green_run.py``. This
        test therefore clears ``GITHUB_ACTIONS`` to exercise the local path.
        """
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            root = Path(tmp)
            (root / ".autonomy").mkdir()
            (root / ".autonomy" / "ci_status.md").write_text(
                "# CI Status\n## Current Run\n- **Latest worker run**: "
                "`47513971371` (push `8433ae8b8e7ad9d4244b760381e6938a78e3899c`) "
                "— **success**\n",
                encoding="utf-8",
            )
            (root / ".autonomy" / "ci_status.json").write_text(
                json.dumps({
                    "workerId": "github-actions",
                    "headSha": "8433ae8b8e7ad9d4244b760381e6938a78e3899c",
                    "conclusion": "success",
                    "timestamp": "2026-12-05T13:17:19Z",
                }),
                encoding="utf-8",
            )
            (root / ".autonomy" / "last_run.md").write_text(
                "# last run\n", encoding="utf-8"
            )
            fake_gh = tmp / "gh"
            fake_gh.write_text(
                "#!/usr/bin/env python3\n"
                "import json\\n"
                "print(json.dumps([{\\\"databaseId\\\": 99999999999, "
                "\\\"headBranch\\\": \\\"main\\\", "
                "\\\"headSha\\\": \\\"aabbccddeeff0011223344556677889900aabbcc\\\", "
                "\\\"status\\\": \\\"completed\\\", \\\"conclusion\\\": \\\"success\\\", "
                "\\\"createdAt\\\": \\\"2026-12-05T14:00:00Z\\\"}]))\\n",
                encoding="utf-8",
            )
            fake_gh.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{tmp}{os.pathsep}{env['PATH']}"
            # Clear GITHUB_ACTIONS so the local (pre-push) freshness guard
            # runs instead of being bypassed as on CI workers.
            env.pop("GITHUB_ACTIONS", None)
            result = subprocess.run(
                [str(PRE_PUSH_HOOK),
                 str(root / ".autonomy" / "ci_status.md"),
                 str(root / ".autonomy" / "ci_status.json"),
                 str(root / ".autonomy" / "last_run.md")],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("stale", (result.stdout + result.stderr).lower())

    def test_hook_allows_push_with_fresh_autonomy_evidence(self) -> None:
        """A push touching autonomy files whose recorded worker SHA matches the
        latest green run must be allowed."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            root = Path(tmp)
            (root / ".autonomy").mkdir()
            green_sha = "aabbccddeeff0011223344556677889900aabbcc"
            (root / ".autonomy" / "ci_status.md").write_text(
                "# CI Status\n## Current Run\n- **Latest worker run**: "
                "`99999999999` (push `" + green_sha + "`) — **success**\n",
                encoding="utf-8",
            )
            (root / ".autonomy" / "ci_status.json").write_text(
                json.dumps({
                    "workerId": "github-actions",
                    "headSha": green_sha,
                    "conclusion": "success",
                    "timestamp": "2026-12-05T14:00:00Z",
                }),
                encoding="utf-8",
            )
            (root / ".autonomy" / "last_run.md").write_text("# last run\n", encoding="utf-8")
            fake_gh = tmp / "gh"
            fake_gh.write_text(
                "#!/usr/bin/env python3\n"
                "import json\n"
                "print(json.dumps([{\"databaseId\": 99999999999, "
                "\"headBranch\": \"main\", "
                "\"headSha\": \"" + green_sha + "\", "
                "\"status\": \"completed\", \"conclusion\": \"success\", "
                "\"createdAt\": \"2026-12-05T14:00:00Z\"}]))\n",
                encoding="utf-8",
            )
            fake_gh.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{tmp}{os.pathsep}{env['PATH']}"
            result = subprocess.run(
                [str(PRE_PUSH_HOOK),
                 str(root / ".autonomy" / "ci_status.md"),
                 str(root / ".autonomy" / "ci_status.json"),
                 str(root / ".autonomy" / "last_run.md")],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_blocks_push_when_ci_checks_fail(self) -> None:
        # RED for vision item 392: pre-push must block when
        # scripts/test_ci_checks.py exits non-zero.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            failing_script = tmp_path / "failing_checks.py"
            failing_script.write_text(
                "import sys\nprint('CI checks failed')\nsys.exit(1)\n",
                encoding="utf-8",
            )
            # .kt file must live inside the repo so `git diff --check` (run by
            # pre-push after CI checks) accepts it — see pre-push main().
            good_kt = REPO_ROOT / "Good.kt"
            good_kt.write_text("class Good {\n    val x = 1\n}\n", encoding="utf-8")
            env = os.environ.copy()
            env["PRE_PUSH_CI_CHECKS_SCRIPT"] = str(failing_script)
            try:
                result = subprocess.run(
                    [str(PRE_PUSH_HOOK), str(good_kt)],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("ci checks", (result.stdout + result.stderr).lower())
            finally:
                good_kt.unlink(missing_ok=True)

    def test_hook_allows_push_when_ci_checks_pass(self) -> None:
        # GREEN target for vision item 392: pre-push allows push when tests pass.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            passing_script = tmp_path / "passing_checks.py"
            passing_script.write_text(
                "import sys\nprint('CI checks passed')\nsys.exit(0)\n",
                encoding="utf-8",
            )
            good_kt = REPO_ROOT / "Good.kt"
            good_kt.write_text("class Good {\n    val x = 1\n}\n", encoding="utf-8")
            env = os.environ.copy()
            env["PRE_PUSH_CI_CHECKS_SCRIPT"] = str(passing_script)
            try:
                result = subprocess.run(
                    [str(PRE_PUSH_HOOK), str(good_kt)],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                good_kt.unlink(missing_ok=True)

    def test_hook_runs_real_ci_checks_by_default(self) -> None:
        # Default behavior invokes scripts/test_ci_checks.py at repo root.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good_kt = REPO_ROOT / "Good.kt"
            good_kt.write_text("class Good {\n    val x = 1\n}\n", encoding="utf-8")
            env = os.environ.copy()
            env.pop("PRE_PUSH_CI_CHECKS_SCRIPT", None)
            try:
                result = subprocess.run(
                    [str(PRE_PUSH_HOOK), str(good_kt)],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                good_kt.unlink(missing_ok=True)

    def test_pre_push_hook_active_skips_self_tests(self) -> None:
        """When PRE_PUSH_HOOK_ACTIVE=1, test_ci_checks.py must skip
        PrePushHookTest tests to avoid recursion with the pre-push hook."""
        env = os.environ.copy()
        env["PRE_PUSH_HOOK_ACTIVE"] = "1"
        result = subprocess.run(
            [PY, str(REPO_ROOT / "scripts" / "test_ci_checks.py"), "-v"],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(REPO_ROOT),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        combined = (result.stdout + result.stderr).lower()
        self.assertIn("skip", combined)


class PreCommitHookTest(unittest.TestCase):
    """The ``.githooks/pre-commit`` hook must block commits that violate Kotlin style."""

    def test_hook_exists_and_is_executable(self) -> None:
        self.assertTrue(PRE_COMMIT_HOOK.exists(), f"missing {PRE_COMMIT_HOOK}")
        self.assertTrue(os.access(str(PRE_COMMIT_HOOK), os.X_OK), f"{PRE_COMMIT_HOOK} not executable")

    def test_hook_blocks_commit_with_style_violation(self) -> None:
        """A committed .kt file missing a final newline must cause exit non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "Bad.kt"
            bad.write_text("class Bad\nclass Worse", encoding="utf-8")  # no final newline
            result = run_guard(PRE_COMMIT_HOOK, REPO_ROOT, str(bad))
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("final-newline", result.stdout.lower())

    def test_hook_allows_clean_files(self) -> None:
        """A committed .kt file with valid style must cause exit zero."""
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "Good.kt"
            good.write_text("class Good {\n    val x = 1\n}\n", encoding="utf-8")
            result = run_guard(PRE_COMMIT_HOOK, REPO_ROOT, str(good))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_blocks_commit_with_bad_python_style(self) -> None:
        """A committed .py file missing a final newline must cause exit non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "Bad.py"
            bad.write_text("class Bad:\n    pass", encoding="utf-8")  # no final newline
            result = run_guard(PRE_COMMIT_HOOK, REPO_ROOT, str(bad))
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("final-newline", result.stdout.lower())

    def test_hook_allows_clean_python_file(self) -> None:
        """A committed .py file with valid style must cause exit zero."""
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "Good.py"
            good.write_text("class Good:\n    pass\n", encoding="utf-8")
            result = run_guard(PRE_COMMIT_HOOK, REPO_ROOT, str(good))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class PostPushHookTest(unittest.TestCase):
    """``.githooks/post-push`` must record the latest green CI run so a direct
    ``git push`` never leaves ``.autonomy/`` evidence lagging worker state
    (vision item 351 / #324 / #332).
    """

    def test_hook_exists_and_is_executable(self) -> None:
        self.assertTrue(POST_PUSH_HOOK.exists(), f"missing {POST_PUSH_HOOK}")
        self.assertTrue(os.access(str(POST_PUSH_HOOK), os.X_OK), f"{POST_PUSH_HOOK} not executable")

    def test_hook_runs_record_latest_green_run(self) -> None:
        """The post-push hook must invoke record_latest_green_run.py to sync
        .autonomy/ evidence after every push."""
        hook = POST_PUSH_HOOK.read_text(encoding="utf-8")
        self.assertIn("record_latest_green_run", hook)

    def test_hook_records_latest_green_run_into_autonomy_dir(self) -> None:
        """A successful hook run must leave ci_status.md, ci_status.json and
        last_run.md in .autonomy/ (non-empty). Heremtic: a fake ``gh`` on PATH
        returns a green main run so the worker (no GH_TOKEN) can run it too.
        """
        root = Path(tempfile.mkdtemp())
        for name in ("ci_status.md", "ci_status.json", "last_run.md"):
            (root / name).write_text("# placeholder\n", encoding="utf-8")

        gh_dir = root / "bin"
        gh_dir.mkdir()
        fake_gh = gh_dir / "gh"
        fake_gh.write_text(
            '#!/usr/bin/env python3\n'
            'import json\n'
            'runs = [{"databaseId": 47513971371, "headBranch": "main", '
            '"headSha": "8433ae8b8e7ad9d4244b760381e6938a78e3899c", '
            '"status": "completed", "conclusion": "success", '
            '"createdAt": "2026-12-05T11:20:34Z"}]\n'
            'print(json.dumps(runs))\n',
            encoding="utf-8",
        )
        fake_gh.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = str(gh_dir) + os.pathsep + env["PATH"]

        result = run_guard(POST_PUSH_HOOK, REPO_ROOT, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hook_runs_ci_status_freshness_after_recording(self) -> None:
        """The post-push hook must assert freshness via check_ci_status_freshness.py
        after recording, so a direct push never leaves unverified CI evidence
        in .autonomy/ (vision item 365)."""
        hook = POST_PUSH_HOOK.read_text(encoding="utf-8")
        self.assertIn("record_latest_green_run", hook)
        self.assertIn("check_ci_status_freshness", hook)


def run_pre_commit_check(root: Path, kt_files: list[str]) -> bool:
    """Run check_kotlin_style.py on the given Kotlin files."""
    if not kt_files:
        print("pre-commit hook: no Kotlin files to check — allowing commit")
        return True
    result = subprocess.run(
        [sys.executable, str(CHECK_KOTLIN_STYLE), *kt_files],
        capture_output=True,
        text=True,
        cwd=str(root),
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode == 0


class CiStatusFreshnessTest(unittest.TestCase):
    """The CI status note must match the latest green worker at repository HEAD."""

    def _run(self, root: Path, runs: list[dict], head: str) -> int:
        import json

        mod = _load_status_freshness_module()

        def runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        return mod.main(root=root, runner=runner)

    def _files(self, root: Path, sha: str) -> None:
        import json

        autonomy = root / ".autonomy"
        autonomy.mkdir()
        (autonomy / "ci_status.md").write_text(
            f"- **Latest worker run**: `123` (push `{sha}`) — **success**\n",
            encoding="utf-8",
        )
        (autonomy / "ci_status.json").write_text(
            json.dumps({
                "workerId": 123,
                "headSha": sha,
                "conclusion": "success",
                "timestamp": "2026-12-01T00:00:00Z",
            }),
            encoding="utf-8",
        )

    def test_passes_when_recorded_sha_matches_latest_green_head(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sha = "a" * 40
            self._files(root, sha)
            runs = [{"databaseId": 123, "headBranch": "main", "headSha": sha,
                     "status": "completed", "conclusion": "success"}]
            self.assertEqual(
                self._run(root, runs, sha),
                0,
            )

    def test_fails_when_recorded_sha_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            head = "b" * 40
            self._files(root, "a" * 40)
            self.assertNotEqual(
                self._run(root,
                          [{"databaseId": 123, "headBranch": "main",
                            "headSha": head, "status": "completed",
                            "conclusion": "success"}], head),
                0,
            )

    def test_fails_when_recorded_sha_is_truncated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            head = "b" * 40
            self._files(root, head[:7])
            self.assertNotEqual(
                self._run(root,
                          [{"databaseId": 123, "headBranch": "main",
                            "headSha": head, "status": "completed",
                            "conclusion": "success"}], head),
                0,
            )

    def test_fails_when_recorded_sha_contains_non_hex_character(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            head = "e" * 40
            self._files(root, "e" * 39 + "g")
            self.assertNotEqual(
                self._run(
                    root,
                    [
                        {
                            "databaseId": 123,
                            "headBranch": "main",
                            "headSha": head,
                            "status": "completed",
                            "conclusion": "success",
                        }
                    ],
                    head,
                ),
                0,
            )

    def test_fails_when_no_green_run_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            head = "c" * 40
            self._files(root, head)
            self.assertNotEqual(
                self._run(root,
                      [{"databaseId": 123, "headBranch": "main",
                        "headSha": head, "status": "completed",
                        "conclusion": "failure"}], head),
                0,
            )

    def test_fails_with_distinct_message_when_recorded_sha_is_malformed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            head = "d" * 40
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                "- **Latest worker run**: `123` (push `not-a-sha`) — **success**\n",
                encoding="utf-8",
            )
            mod = _load_status_freshness_module()
            runs = [{"databaseId": 123, "headBranch": "main", "headSha": head,
                     "status": "completed", "conclusion": "success"}]

            def runner(args: list[str]) -> subprocess.CompletedProcess:
                if args[:2] == ["git", "rev-parse"]:
                    return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
                return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

            import contextlib
            import io
            import json

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                result = mod.main(root=root, runner=runner)
            self.assertNotEqual(result, 0)
            self.assertIn("missing or malformed", stderr.getvalue())

    def test_fails_when_sidecar_is_missing_or_mismatched(self) -> None:
        """The freshness guard must fail when the JSON sidecar is absent, malformed, or disagrees with the Markdown."""
        import json

        head = "a" * 40
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": head,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args):
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{head}`) — **success**\n",
                encoding="utf-8",
            )
            # Missing sidecar -> fail
            self.assertNotEqual(mod.main(root=root, runner=runner), 0)

            # Malformed JSON -> fail
            (autonomy / "ci_status.json").write_text("{not json", encoding="utf-8")
            self.assertNotEqual(mod.main(root=root, runner=runner), 0)

            # SHA mismatch vs Markdown -> fail
            (autonomy / "ci_status.json").write_text(
                json.dumps({
                    "workerId": 123,
                    "headSha": "b" * 40,
                    "conclusion": "success",
                    "timestamp": "2026-12-01T00:00:00Z",
                }),
                encoding="utf-8",
            )
            self.assertNotEqual(mod.main(root=root, runner=runner), 0)

            # Missing timestamp -> fail
            (autonomy / "ci_status.json").write_text(
                json.dumps({"workerId": 123, "headSha": head, "conclusion": "success"}),
                encoding="utf-8",
            )
            self.assertNotEqual(mod.main(root=root, runner=runner), 0)

    def test_passes_when_head_not_yet_green_but_evidence_matches_latest_green(self) -> None:
        """A fresh push has not turned green yet, so HEAD != latest green.

        The committed evidence records the latest *green* run (written by the
        record step earlier in the same job). This must pass — requiring the
        latest green run to equal HEAD would fail every new commit (vision #315).
        """
        import json

        head = "c" * 40          # current commit, not green yet
        green_sha = "a" * 40
        # latest completed+success run (previous commit)
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": green_sha,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args):
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{green_sha}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": green_sha,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(root=root, runner=runner), 0)

    def test_passes_when_sidecar_matches_markdown(self) -> None:
        """The guard passes when the sidecar matches the Markdown and the worker is green at HEAD."""
        import json

        head = "a" * 40
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": head,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args):
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{head}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": head,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(root=root, runner=runner), 0)

    def test_passes_when_strict_head_and_head_is_latest_green(self) -> None:
        """With --strict-head, HEAD == latest green SHA == recorded SHA passes."""
        import json

        head = "a" * 40
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": head,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{head}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": head,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                mod.main(["--strict-head"], root=root, runner=runner), 0
            )

    def test_fails_when_strict_head_and_head_is_not_yet_green(self) -> None:
        """With --strict-head, HEAD != latest green SHA fails (closes the
        stale-evidence window between a push and its worker build turning green).
        """
        import json

        head = "c" * 40          # current commit, not green yet
        green_sha = "a" * 40     # latest completed+success run (previous commit)
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": green_sha,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{green_sha}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": green_sha,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            self.assertNotEqual(
                mod.main(["--strict-head"], root=root, runner=runner),
                0,
            )

    def test_strict_head_failure_message_names_both_shas(self) -> None:
        """The --strict-head failure message must state HEAD vs green SHA."""
        import contextlib
        import io
        import json

        head = "c" * 40
        green_sha = "a" * 40
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": green_sha,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{green_sha}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": green_sha,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = mod.main(["--strict-head"], root=root, runner=runner)
            err_text = err_buf.getvalue()
            self.assertNotEqual(rc, 0)
            self.assertIn("Strict head violation", err_text)
            self.assertIn(head[:7], err_text)
            self.assertIn(green_sha[:7], err_text)

    def test_without_strict_head_head_may_differ_from_latest_green(self) -> None:
        """Without --strict-head, HEAD != latest green still passes: a fresh
        push that hasn't turned green yet must not fail the guard
        (vision #315)."""
        import json

        head = "c" * 40          # current commit, not green yet
        green_sha = "a" * 40     # latest completed+success run (previous commit)
        runs = [
            {
                "databaseId": 123,
                "headBranch": "main",
                "headSha": green_sha,
                "status": "completed",
                "conclusion": "success",
            }
        ]

        def runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(args, 0, f"{head}\n", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(runs), "")

        mod = _load_status_freshness_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            autonomy = root / ".autonomy"
            autonomy.mkdir()
            (autonomy / "ci_status.md").write_text(
                f"- **Latest worker run**: `123` (push `{green_sha}`) — **success**\n",
                encoding="utf-8",
            )
            (autonomy / "ci_status.json").write_text(
                json.dumps(
                    {
                        "workerId": 123,
                        "headSha": green_sha,
                        "conclusion": "success",
                        "timestamp": "2026-12-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(root=root, runner=runner), 0)


class RecordLatestGreenRunTest(unittest.TestCase):
    """``scripts/record_latest_green_run.py`` must record the latest green main run.

    The evidence writer must preserve the full commit SHA because the freshness
    guard rejects abbreviated evidence.

    The latest green run (completed + success on branch main) is identified via
    `gh run list`, cross-checked against the local `git rev-parse HEAD`, then
    written into `.autonomy/ci_status.md` and `.autonomy/last_run.md` so each
    cron cycle never lags worker state.
    """

    def _make_gh_json(self, runs: list[dict]) -> str:
        import json

        return json.dumps(runs)

    def _make_head(self, sha: str) -> str:
        return f"{sha}\n"

    def test_records_latest_green_run(self) -> None:
        latest = {
            "databaseId": 46256167622,
            "headBranch": "main",
            "headSha": "2572effaca0df8e7fb0dc1a9b97d720606a3e413",
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-11-29T11:13:23Z",
            "url": "https://github.com/sxiii/chatplayground-app/actions/runs/46256167622",
        }
        older = dict(latest)
        older.update(databaseId=46236975573, headSha="6bc871c", createdAt="2026-11-29T08:47:00Z")

        def fake_gh(args: list[str]) -> subprocess.CompletedProcess:
            self.assertIn("run list", args)
            return subprocess.CompletedProcess(
                args=args,
                returncode=0,
                stdout=self._make_gh_json([older, latest]),
                stderr="",
            )

        def fake_git(args: list[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(
                args=args,
                returncode=0,
                stdout=self._make_head(latest["headSha"]),
                stderr="",
            )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / ".autonomy").mkdir()
            mod = _load_record_module()
            rc = mod.main(
                ["--gh-json", self._make_gh_json([older, latest])],
                gh_runner=fake_gh,
                git_runner=fake_git,
                root=tmp_path,
            )
            self.assertEqual(rc, 0)
            status = (tmp_path / ".autonomy" / "ci_status.md").read_text(encoding="utf-8")
            last_run = (tmp_path / ".autonomy" / "last_run.md").read_text(encoding="utf-8")
            self.assertIn("46256167622", status)
            self.assertIn("2572eff", status)
            self.assertIn("success", status)
            self.assertIn("46256167622", last_run)
            self.assertIn("2572eff", last_run)
            self.assertNotIn("46236975573", status)

    def test_records_full_worker_sha_for_freshness_validation(self) -> None:
        sha = "f" * 40
        run = {
            "databaseId": 99,
            "headBranch": "main",
            "headSha": sha,
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-01T03:00:00Z",
            "url": "https://example.com/runs/99",
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod = _load_record_module()
            rc = mod.main(["--gh-json", self._make_gh_json([run])], root=root)
            self.assertEqual(rc, 0)
            status = (root / ".autonomy" / "ci_status.md").read_text(encoding="utf-8")
            self.assertIn(f"push `{sha}`", status)

    def test_fails_when_no_green_run_exists(self) -> None:
        all_failures = [
            {
                "databaseId": 1,
                "headBranch": "main",
                "headSha": "aaaa",
                "status": "completed",
                "conclusion": "failure",
                "createdAt": "2026-11-29T11:13:23Z",
                "url": "https://example.com/runs/1",
            }
        ]

        def fake_gh(args: list[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(
                args=args, returncode=0, stdout=self._make_gh_json(all_failures), stderr=""
            )

        def fake_git(args: list[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(args=args, returncode=0, stdout="aaaa\n", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / ".autonomy").mkdir()
            mod = _load_record_module()
            rc = mod.main(
                ["--gh-json", self._make_gh_json(all_failures)],
                gh_runner=fake_gh,
                git_runner=fake_git,
                root=tmp_path,
            )
        self.assertNotEqual(rc, 0)

    def test_writes_machine_readable_sidecar(self) -> None:
        """The writer must emit `.autonomy/ci_status.json` alongside the Markdown.

        The sidecar records worker ID, full SHA, conclusion, and an ISO-8601 UTC
        timestamp so the human-readable status can be cross-checked against a
        structured representation.
        """
        import datetime as _dt
        import json

        sha = "a" * 40
        run = {
            "databaseId": 777,
            "headBranch": "main",
            "headSha": sha,
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-01T03:00:00Z",
            "url": "https://example.com/runs/777",
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod = _load_record_module()
            rc = mod.main(["--gh-json", self._make_gh_json([run])], root=root)
            self.assertEqual(rc, 0)
            sidecar = root / ".autonomy" / "ci_status.json"
            self.assertTrue(sidecar.exists(), "ci_status.json sidecar was not written")
            record = json.loads(sidecar.read_text(encoding="utf-8"))
            self.assertEqual(record["workerId"], 777)
            self.assertEqual(record["headSha"], sha)
            self.assertEqual(record["conclusion"], "success")
            # Timestamp must be parseable UTC ISO-8601.
            parsed = _dt.datetime.strptime(record["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
            self.assertEqual(parsed.tzinfo, None)


class RecordLatestGreenRunNoChurnTest(unittest.TestCase):
    """A re-record with identical data must not rewrite autonomy files.

    The evidence writer is invoked after every push; without a content guard it
    rewrites ``.autonomy/`` files solely because the timestamp advances, which
    produces timestamp-only pushes and noise commits (vision item 373).
    """

    def test_avoids_unnecessary_rewrites(self) -> None:
        run = {
            "databaseId": 1,
            "headBranch": "main",
            "headSha": "abc1234",
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-05T12:00:00Z",
            "url": "https://example.com/1",
        }
        mod = _load_record_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rc1 = mod.main(["--gh-json", self._json([run])], root=root)
            self.assertEqual(rc1, 0)
            status_file = root / ".autonomy" / "ci_status.md"
            mtime1 = status_file.stat().st_mtime
            content1 = status_file.read_text(encoding="utf-8")

            import time

            time.sleep(0.1)
            rc2 = mod.main(["--gh-json", self._json([run])], root=root)
            self.assertEqual(rc2, 0)
            mtime2 = status_file.stat().st_mtime
            content2 = status_file.read_text(encoding="utf-8")

            self.assertEqual(mtime1, mtime2, "File was rewritten despite identical content")
            self.assertEqual(content1, content2)

    def test_rewrites_when_worker_sha_changes(self) -> None:
        """A genuinely different green run must still update the evidence."""
        base = {
            "databaseId": 1,
            "headBranch": "main",
            "headSha": "a" * 40,
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-05T12:00:00Z",
            "url": "https://example.com/1",
        }
        newer = dict(base)
        newer.update(databaseId=2, headSha="b" * 40, createdAt="2026-12-05T13:00:00Z")
        mod = _load_record_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(mod.main(["--gh-json", self._json([base])], root=root), 0)
            status = (root / ".autonomy" / "ci_status.md").read_text(encoding="utf-8")
            self.assertIn("a" * 40, status)
            self.assertEqual(mod.main(["--gh-json", self._json([newer])], root=root), 0)
            status = (root / ".autonomy" / "ci_status.md").read_text(encoding="utf-8")
            self.assertIn("b" * 40, status)
            self.assertNotIn("a" * 40, status)

    @staticmethod
    def _json(runs: list[dict]) -> str:
        import json

        return json.dumps(runs)


class RecordFreshnessAlignmentTest(unittest.TestCase):
    """``record_latest_green_run.py`` and ``check_ci_status_freshness.py`` must stay aligned.

    Evidence written by the record script into a temp directory must be accepted
    by the freshness guard against the same temp root — proving writer and guard
    cannot drift apart unnoticed (vision #320).
    """

    @staticmethod
    def _make_gh_json(runs: list[dict]) -> str:
        import json

        return json.dumps(runs)

    def test_written_evidence_passes_freshness_guard(self) -> None:
        latest = {
            "databaseId": 47314937492,
            "headBranch": "main",
            "headSha": "b0a514a0bf716dc315ab5b0c781a295d7867c2a9",
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-04T10:20:12Z",
            "url": "https://github.com/sxiii/chatplayground-app/actions/runs/47314937492",
        }
        older = dict(latest)
        older.update(
            databaseId=47304620466,
            headSha="0000000000000000000000000000000000000000",
            createdAt="2026-12-04T09:14:10Z",
        )

        def combined_runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(
                    args=args, returncode=0, stdout=f"{latest['headSha']}\n", stderr=""
                )
            return subprocess.CompletedProcess(
                args=args,
                returncode=0,
                stdout=self._make_gh_json([older, latest]),
                stderr="",
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record_mod = _load_record_module()
            rc = record_mod.main(
                ["--gh-json", self._make_gh_json([older, latest])],
                gh_runner=combined_runner,
                git_runner=combined_runner,
                root=root,
            )
            self.assertEqual(rc, 0, "record_latest_green_run.py must write evidence")
            self.assertTrue((root / ".autonomy" / "ci_status.md").exists())
            self.assertTrue((root / ".autonomy" / "ci_status.json").exists())
            self.assertTrue((root / ".autonomy" / "last_run.md").exists())

            fresh_mod = _load_status_freshness_module()
            fresh_rc = fresh_mod.main(root=root, runner=combined_runner)
            self.assertEqual(fresh_rc, 0, "freshness guard must accept writer's evidence")

    def test_freshness_guard_rejects_writer_evidence_after_worker_rolls_forward(self) -> None:
        """When a newer green run exists, evidence from an older run fails closed."""
        older_green = {
            "databaseId": 47304434161,
            "headBranch": "main",
            "headSha": "c6efcd22632d7985488630b41e59f56cbefa6268",
            "status": "completed",
            "conclusion": "success",
            "createdAt": "2026-12-04T09:12:57Z",
            "url": "https://github.com/sxiii/chatplayground-app/actions/runs/47304434161",
        }
        newer_green = dict(older_green)
        newer_green.update(
            databaseId=47314937492,
            headSha="b0a514a0bf716dc315ab5b0c781a295d7867c2a9",
            createdAt="2026-12-04T10:20:12Z",
        )

        def combined_runner(args: list[str]) -> subprocess.CompletedProcess:
            if args[:2] == ["git", "rev-parse"]:
                return subprocess.CompletedProcess(
                    args=args,
                    returncode=0,
                    stdout=f"{older_green['headSha']}\n",
                    stderr="",
                )
            return subprocess.CompletedProcess(
                args=args,
                returncode=0,
                stdout=self._make_gh_json([older_green, newer_green]),
                stderr="",
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record_mod = _load_record_module()
            # Record evidence for the *older* run only.
            rc = record_mod.main(
                ["--gh-json", self._make_gh_json([older_green])],
                gh_runner=combined_runner,
                git_runner=combined_runner,
                root=root,
            )
            self.assertEqual(rc, 0)

            fresh_mod = _load_status_freshness_module()
            fresh_rc = fresh_mod.main(root=root, runner=combined_runner)
            self.assertNotEqual(
                fresh_rc, 0, "guard must fail when evidence records an older green run"
            )


def _load_status_freshness_module():
    """Load the CI status freshness guard by path for isolated self-tests."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_ci_status_freshness", CI_CHECK_STATUS_FRESHNESS
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_record_module():
    """Load ``scripts/record_latest_green_run.py`` by path (it isn't importable as a package
    when the test file is executed directly as ``python3 scripts/test_ci_checks.py``)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "record_latest_green_run", RECORD_LATEST_GREEN_RUN
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CheckChangedKotlinTest(unittest.TestCase):
    """`scripts/check_changed_kotlin.py` is the documented single-command entry
    point agents run before every push: it checks only uncommitted .kt files
    changed against HEAD and fails on any Kotlin style violation, so no worker
    round-trip is needed to catch formatting regressions."""

    def _make_fake_git(self, tmp_path: Path, changed_files: str) -> Path:
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        fake_git = bin_dir / "git"
        script = (
            "#!/usr/bin/env python3\n"
            "import sys\n"
            "if len(sys.argv) > 1 and sys.argv[1] == 'diff':\n"
            f"    sys.stdout.write({changed_files!r})\n"
            "    sys.exit(0)\n"
            "sys.exit(0)\n"
        )
        fake_git.write_text(script, encoding="utf-8")
        os.chmod(str(fake_git), 0o755)
        return fake_git

    def _seed_repo(self, root: Path) -> None:
        """Create a HEAD commit so ``git diff`` has something to compare against."""
        subprocess.run(
            ["git", "-C", str(root), "init", "-q"], capture_output=True, check=True
        )
        subprocess.run(
            ["git", "-C", str(root), "config", "user.email", "t@t"],
            capture_output=True, check=True,
        )
        subprocess.run(
            ["git", "-C", str(root), "config", "user.name", "t"],
            capture_output=True, check=True,
        )
        (root / "README.md").write_text("# repo\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(root), "add", "README.md"],
            capture_output=True, check=True,
        )
        subprocess.run(
            ["git", "-C", str(root), "commit", "-q", "-m", "seed"],
            capture_output=True, check=True,
        )

    def test_reports_changes_only(self) -> None:
        """Only files listed as changed are checked; untouched violations are ignored."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_repo(root)
            changed = root / "app/src/main/java/com/chatplayground/app/Foo.kt"
            changed.parent.mkdir(parents=True, exist_ok=True)
            changed.write_text("class Foo\nclass Bar", encoding="utf-8")  # no final newline
            untouched = root / "app/src/main/java/com/chatplayground/app/Unchanged.kt"
            untouched.parent.mkdir(parents=True, exist_ok=True)
            untouched.write_text("class Untouched\nclass NoNewline", encoding="utf-8")
            (root / "app/src/main/java/com/chatplayground/app/Clean.kt").write_text(
                "class Clean {\n    val x = 1\n}\n", encoding="utf-8",
            )
            fake_git = self._make_fake_git(
                root,
                "app/src/main/java/com/chatplayground/app/Foo.kt\n"
                "app/src/main/java/com/chatplayground/app/Unchanged.kt\n",
            )
            env = dict(os.environ)
            env["CHANGED_KOTLIN_GIT"] = str(fake_git)
            result = subprocess.run(
                [sys.executable, str(CHECK_CHANGED_KOTLIN)],
                cwd=str(root), capture_output=True, text=True, env=env,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("Foo.kt", result.stdout)
            self.assertIn("Unchanged.kt", result.stdout)
            self.assertNotIn("Clean.kt", result.stdout)

    def test_allows_clean_changed_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_repo(root)
            good = root / "Good.kt"
            good.write_text("class Good {\n    val x = 1\n}\n", encoding="utf-8")
            fake_git = self._make_fake_git(root, "Good.kt\n")
            env = dict(os.environ)
            env["CHANGED_KOTLIN_GIT"] = str(fake_git)
            result = subprocess.run(
                [sys.executable, str(CHECK_CHANGED_KOTLIN)],
                cwd=str(root), capture_output=True, text=True, env=env,
            )
            self.assertEqual(result.returncode, 0, result.stdout)


class CheckChangedPythonTrackedTest(unittest.TestCase):
    """`scripts/check_changed_python.py` must be tracked in git so the worker
    checkout never lacks it (vision #344). Worker run 47430038270 failed
    because this file was untracked and therefore absent from the checkout
    while `Verify Python Style` invoked it."""

    def test_check_changed_python_is_tracked_in_git(self) -> None:
        result = subprocess.run(
            ["git", "ls-files", "scripts/check_changed_python.py"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "scripts/check_changed_python.py", result.stdout,
            "scripts/check_changed_python.py is not tracked in git; the "
            "worker checkout will lack it and the Python style gate will fail.",
        )


class CheckChangedKotlinTrackedTest(unittest.TestCase):
    """`scripts/check_changed_kotlin.py` must be tracked in git so the worker
    checkout never lacks it (vision #371 / #376). Worker run 47430038270
    failed because a needed guard script was untracked and absent from the
    checkout; the same class of failure could hit `check_changed_kotlin.py`.
    """

    def test_check_changed_kotlin_is_tracked_in_git(self) -> None:
        result = subprocess.run(
            ["git", "ls-files", "scripts/check_changed_kotlin.py"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "scripts/check_changed_kotlin.py", result.stdout,
            "scripts/check_changed_kotlin.py is not tracked in git; the "
            "worker checkout will lack it and the changed-Kotlin gate will fail.",
        )


class FunctionIndexExportGuardTest(unittest.TestCase):
    """`scripts/export_function_index.py` must parse FUNCTIONS.md and produce YAML."""

    def test_exports_function_index(self) -> None:
        script = REPO_ROOT / "scripts" / "export_function_index.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs_dir = tmp_path / "docs"
            docs_dir.mkdir()
            (docs_dir / "FUNCTIONS.md").write_text(
                "# Functions\n\n## 3. Application Runtime Functions\n- **`foo()`**: Does something.\n",
                encoding="utf-8",
            )
            result = run_guard(script, tmp_path)
            self.assertEqual(result.returncode, 0, result.stdout)
            yaml_out = docs_dir / "function_index.yaml"
            self.assertTrue(yaml_out.exists())
            content = yaml_out.read_text(encoding="utf-8")
            self.assertIn("name: foo", content)
            self.assertIn("count: 1", content)

    def test_captures_heading_with_trailing_text(self) -> None:
        script = REPO_ROOT / "scripts" / "export_function_index.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs_dir = tmp_path / "docs"
            docs_dir.mkdir()
            (docs_dir / "FUNCTIONS.md").write_text(
                "# Functions\n## 3. Application Runtime Functions\n### `foo.py` (coverage guard)\n",
                encoding="utf-8",
            )
            result = run_guard(script, tmp_path)
            self.assertEqual(result.returncode, 0, result.stdout)
            yaml_out = docs_dir / "function_index.yaml"
            self.assertTrue(yaml_out.exists())
            content = yaml_out.read_text(encoding="utf-8")
            self.assertIn("name: foo.py", content)
            self.assertIn("count: 1", content)

    def test_captures_markdown_linked_section_heading(self) -> None:
        script = REPO_ROOT / "scripts" / "export_function_index.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs_dir = tmp_path / "docs"
            docs_dir.mkdir()
            (docs_dir / "FUNCTIONS.md").write_text(
                "# Functions\n## [Runtime Functions](#runtime-functions)\n- **`foo()`**: Does something.\n",
                encoding="utf-8",
            )
            result = run_guard(script, tmp_path)
            self.assertEqual(result.returncode, 0, result.stdout)
            content = (docs_dir / "function_index.yaml").read_text(encoding="utf-8")
            self.assertIn('section_title: "Runtime Functions"', content)
            self.assertNotIn("#runtime-functions", content)

    def test_captures_markdown_linked_function_heading(self) -> None:
        script = REPO_ROOT / "scripts" / "export_function_index.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs_dir = tmp_path / "docs"
            docs_dir.mkdir()
            (docs_dir / "FUNCTIONS.md").write_text(
                "# Functions\n## 3. Application Runtime Functions\n### [`foo()`](#foo-func)\n",
                encoding="utf-8",
            )
            result = run_guard(script, tmp_path)
            self.assertEqual(result.returncode, 0, result.stdout)
            content = (docs_dir / "function_index.yaml").read_text(encoding="utf-8")
            self.assertIn("name: foo", content)
            self.assertNotIn("#foo-func", content)


class FunctionIndexCoverageGuardTest(unittest.TestCase):
    """`ci_check_function_index_coverage.py` must fail when code has public
    functions missing from `docs/function_index.yaml` (unless allowlisted)."""

    SCRIPT = REPO_ROOT / "ci_check_function_index_coverage.py"

    def _write_index(self, root: Path, content: str) -> Path:
        idx = root / "docs" / "function_index.yaml"
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(content, encoding="utf-8")
        return idx

    def _write_allowlist(self, root: Path, content: str) -> Path:
        al = root / "ci_function_index_coverage_allowlist.txt"
        al.write_text(content, encoding="utf-8")
        return al

    def _write_kotlin(self, root: Path, relpath: str, content: str) -> Path:
        p = root / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def test_fails_when_public_function_missing_from_index(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun documented() = 1\n\n"
            "  fun undocumented() = 2\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("undocumented", result.stdout)

    def test_passes_when_missing_function_is_allowlisted(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun documented() = 1\n\n"
            "  fun undocumented() = 2\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_allowlist(tmp, "# allowlist function names\nundocumented\n")
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_all_public_functions_are_in_index(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 2\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: undocumented\n"
            "    signature: \"undocumented()\"\n"
            "    description: \"u\"\n"
            "    source: list\n"
            "    line: 2\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun documented() = 1\n\n"
            "  fun undocumented() = 2\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)


    def test_fails_when_allowlist_entry_no_longer_needed(self) -> None:
        """Allowlist entries that document an already-covered function must fail CI.

        If a name appears in the allowlist but its function IS present in the
        index (so it's no longer an uncovered gap), the allowlist entry is
        stale and must be removed — the ratchet must shrink, never rot.
        """
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 2\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: undocumented\n"
            "    signature: \"undocumented()\"\n"
            "    description: \"u\"\n"
            "    source: list\n"
            "    line: 2\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun documented() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            self._write_allowlist(tmp, "undocumented\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("stale", result.stdout.lower())

    def test_does_not_cover_function_from_plain_english_words_in_entry_name(self) -> None:
        """Plain-English words in an index entry `name` must not cover a function.

        An entry named \"Loading Indicator\" is a human-readable label, not a
        function reference, so a function `Loading()` must still be reported as
        undocumented. Only exact simple-identifier names and backticked code
        spans (`putString`) within entry names count as coverage.
        """
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: \"Loading Indicator\"\n"
            "    signature: \"\"\n"
            "    description: \"A progress bar overlay.\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun Loading() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Loading", result.stdout)

    def test_covers_function_by_backticked_name_in_entry(self) -> None:
        """Backticked code spans in an index entry `name` count as coverage.

        An entry named \"`putString` / `getString`\" documents the `putString`
        and `getString` functions, so a `fun putString()` is covered.
        """
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: \"`putString` / `getString`\"\n"
            "    signature: \"\"\n"
            "    description: \"Encrypted persistence.\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun putString() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_fails_when_open_and_abstract_functions_are_undocumented(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "abstract class Base {\n"
            "  abstract fun inheritedOpen()\n\n"
            "  open fun openHook() = 1\n\n"
            "  fun documented() = 2\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Base.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("inheritedOpen", result.stdout)
        self.assertIn("openHook", result.stdout)


class FunctionIndexGuardTest(unittest.TestCase):
    """`ci_check_function_index.py` must reject malformed/incomplete/stale
    function indices and accept a freshly generated one."""

    SCRIPT = REPO_ROOT / "ci_check_function_index.py"

    def _write_index(self, root: Path, content: str) -> Path:
        index = root / "docs" / "function_index.yaml"
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(content, encoding="utf-8")
        return index

    def _write_source(self, root: Path, content: str) -> Path:
        src = root / "docs" / "FUNCTIONS.md"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(content, encoding="utf-8")
        return src

    def test_fails_when_index_file_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n")
            result = run_guard(
                self.SCRIPT,
                Path(tmp),
                "--index",
                str(Path(tmp) / "docs" / "function_index.yaml"),
                "--source",
                str(Path(tmp) / "docs" / "FUNCTIONS.md"),
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("function_index.yaml", result.stdout)

    def test_fails_when_index_misses_a_required_key(self) -> None:
        bad = "source: docs/FUNCTIONS.md\ncount: 1\nfunctions: []\n"
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n")
            self._write_index(Path(tmp), bad)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_count_mismatches_entries(self) -> None:
        bad = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 2\n"
            "functions:\n"
            "  - name: foo\n"
            "    signature: foo()\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n")
            self._write_index(Path(tmp), bad)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("count", result.stdout.lower())

    def test_fails_when_entry_misses_a_schema_key(self) -> None:
        bad = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - name: foo\n"
            "    signature: foo()\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n")
            self._write_index(Path(tmp), bad)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_entry_has_empty_name(self) -> None:
        bad = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - name: \"\"\n"
            "    section: 1\n"
            "    section_title: \"Section\"\n"
            "    signature: foo()\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n")
            self._write_index(Path(tmp), bad)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_line_number_is_invalid(self) -> None:
        bad = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - name: foo\n"
            "    section: 1\n"
            "    section_title: \"Section\"\n"
            "    signature: foo()\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n# f\n")
            self._write_index(Path(tmp), bad)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_index_is_stale_vs_source(self) -> None:
        fresh = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - name: stale\n"
            "    section: 1\n"
            "    section_title: \"Section\"\n"
            "    signature: stale()\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n## 1. Section\n- **`fresh()`**: fresh desc.\n")
            self._write_index(Path(tmp), fresh)
            result = run_guard(self.SCRIPT, Path(tmp), "--source", str(Path(tmp) / "docs" / "FUNCTIONS.md"))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("stale", result.stdout.lower())
        self.assertIn("export_function_index.py", result.stdout)

    def test_passes_with_freshly_generated_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._write_source(Path(tmp), "# Functions\n## 1. Section\n- **`fresh()`**: fresh desc.\n")
            index = self._write_index(Path(tmp), "")
            # A freshly generated committed index must pass the freshness check:
            # generate it with the exporter exactly as the repo commits it, then
            # the guard compares committed vs fresh export and finds them equal.
            export = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "export_function_index.py"),
                 str(Path(tmp) / "docs" / "FUNCTIONS.md"), str(index)],
                capture_output=True, text=True,
            )
            self.assertEqual(export.returncode, 0, export.stdout)
            result = run_guard(
                self.SCRIPT,
                Path(tmp),
                "--source",
                str(Path(tmp) / "docs" / "FUNCTIONS.md"),
                "--index",
                str(index),
            )
        self.assertEqual(result.returncode, 0, result.stdout)


class KDocLinksGuardTest(unittest.TestCase):
    """Tests for scripts/ci_check_kdoc_links.py — KDoc link resolution guard."""

    SCRIPT = str(REPO_ROOT / "scripts" / "ci_check_kdoc_links.py")

    def _write_source(self, base: Path, content: str) -> None:
        base.mkdir(parents=True, exist_ok=True)
        (base / "Foo.kt").write_text(content, encoding="utf-8")

    def _run_guard(self, base: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(REPO_ROOT / self.SCRIPT), "--main", str(base)],
            capture_output=True,
            text=True,
        )

    def _tmp_kotlin(self, content: str) -> tuple[str, int]:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self._write_source(base, content)
            result = self._run_guard(base)
        return result.stdout + result.stderr, result.returncode

    def test_all_kdoc_links_resolve(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    /** Links to [Bar]. */
    fun bar() {}
    /** Links to [Bar.baz()] on [Bar]. */
    fun useBar(b: Bar) {}
    /** Links to standard [String]. */
    fun s() {}
}
class Bar {
    /** Docs. */
    fun baz() {}
}
"""
        )
        self.assertEqual(returncode, 0, stdout)

    def test_dangling_kdoc_link_fails(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    /** References [NonexistentSymbol] which does not exist. */
    fun bar() {}
}
"""
        )
        self.assertEqual(returncode, 1)
        self.assertIn("NonexistentSymbol", stdout)

    def test_function_parameter_reference_resolves(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    /** Removes the item at [key]. */
    fun remove(key: String) {}
}
"""
        )
        self.assertEqual(returncode, 0, stdout)

    def test_lambda_parameter_reference_resolves(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    fun click(listener: (item: Int) -> Unit) {
        listener(1)
        /** The [item] clicked. */
    }
    /** Sets [which] to the clicked position. */
    fun set(which: Int) {}
}
"""
        )
        self.assertEqual(returncode, 0, stdout)

    def test_stdlib_reference_passes_without_definition(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    /** Converts to [String]. */
    fun toText() -> String = ""
}
"""
        )
        self.assertEqual(returncode, 0, stdout)

    def test_member_reference_on_whitelisted_type_passes(self):
        stdout, returncode = self._tmp_kotlin(
            """class Foo {
    /** Loads via [loadUrl] on a [WebView]. */
    fun load(webView: android.webkit.WebView) {}
}
"""
        )
        self.assertEqual(returncode, 0, stdout)


class DanglingLinksGuardTest(unittest.TestCase):
    """Dangling relative markdown links must not exist in the repo."""

    def _setup_files(self, tmp: Path, files: dict[str, str]) -> Path:
        root = Path(tmp)
        for rel, content in files.items():
            write_file(root, rel, content)
        return root

    def test_fails_when_markdown_links_to_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_files(root, {
                "guide.md": "See [Configuration](docs/config.md) for details.\n",
            })
            result = subprocess.run(
                ["python3", str(CI_CHECK_DANGLING_LINKS)],
                cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("config.md", result.stdout)

    def test_passes_when_links_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_files(root, {
                "guide.md": "See [Configuration](docs/config.md) for details.\n",
                "docs/config.md": "# Config\n",
            })
            result = subprocess.run(
                ["python3", str(CI_CHECK_DANGLING_LINKS)],
                cwd=root, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_ignores_external_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_files(root, {
                "guide.md": (
                    "See [GitHub]"
                    "(https://github.com/sxiii/chatplayground-app) and "
                    "[API](https://api.example.com).\n"
                ),
            })
            result = subprocess.run(
                ["python3", str(CI_CHECK_DANGLING_LINKS)],
                cwd=root, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_ignores_links_inside_inline_code_spans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_files(root, {
                "guide.md": "Write `[text](target)` as an example; the real link is [Configuration](docs/config.md).\n",
                "docs/config.md": "# Config\n",
            })
            result = subprocess.run(
                ["python3", str(CI_CHECK_DANGLING_LINKS)],
                cwd=root, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_ignores_links_inside_fenced_code_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_files(root, {
                "guide.md": (
                    "```\nSee [Configuration](docs/missing.md) here — inside a fenced block.\n```\n"
                    "But [Configuration](docs/config.md) must resolve.\n"
                ),
                "docs/config.md": "# Config\n",
            })
            result = subprocess.run(
                ["python3", str(CI_CHECK_DANGLING_LINKS)],
                cwd=root, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stdout)

class CiCheckEvidenceTest(unittest.TestCase):
    """``ci_check_evidence.py`` must validate required fields and timestamp format."""

    def _write(self, root: Path, rel: str, content: str) -> Path:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_fails_when_ci_status_json_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("ci_status.json", result.stdout)

    def test_fails_when_ci_status_json_is_malformed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(root, ".autonomy/ci_status.json", "{not valid json")
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("JSON", result.stdout)

    def test_fails_when_required_field_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(root, ".autonomy/ci_status.json", '{"workerId": 1, "headSha": "%s"}' % ("a" * 40))
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_worker_id_is_not_int(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(
                root,
                ".autonomy/ci_status.json",
                (
                    '{"workerId": "not-an-int", "headSha": "%s", '
                    '"conclusion": "success", '
                    '"timestamp": "2026-12-03T02:11:41Z"}'
                    % ("a" * 40)
                ),
            )
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_head_sha_is_not_full_hex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(
                root,
                ".autonomy/ci_status.json",
                (
                    '{"workerId": 1, "headSha": "short", "conclusion": "success", '
                    '"timestamp": "2026-12-03T02:11:41Z"}'
                ),
            )
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_conclusion_is_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(
                root,
                ".autonomy/ci_status.json",
                (
                    '{"workerId": 1, "headSha": "%s", "conclusion": "passing", '
                    '"timestamp": "2026-12-03T02:11:41Z"}' % ("a" * 40)
                ),
            )
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_fails_when_timestamp_is_malformed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(
                root,
                ".autonomy/ci_status.json",
                (
                    '{"workerId": 1, "headSha": "%s", "conclusion": "success", '
                    '"timestamp": "not-a-timestamp"}'
                    % ("a" * 40)
                ),
            )
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_passes_when_evidence_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, ".autonomy/ci_status.md", "# CI Status\n")
            self._write(
                root,
                ".autonomy/ci_status.json",
                (
                    '{"workerId": 1, "headSha": "%s", "conclusion": "success", '
                    '"timestamp": "2026-12-03T02:11:41Z"}' % ("a" * 40)
                ),
            )
            result = subprocess.run(
                ["python3", str(CI_CHECK_EVIDENCE)], cwd=root, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("OK", result.stdout)


class AllowlistNoDuplicatesTest(unittest.TestCase):
    """Shrink-only allowlists must not carry duplicate entries."""

    ALLOWLISTS = [
        REPO_ROOT / "ci_public_api_docs_allowlist.txt",
        REPO_ROOT / "ci_function_index_coverage_allowlist.txt",
        REPO_ROOT / "ci_coverage_allowlist.txt",
    ]

    def _entries(self, path: Path) -> list[str]:
        return [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    def test_allowlists_have_no_duplicate_entries(self) -> None:
        for path in self.ALLOWLISTS:
            entries = self._entries(path)
            with self.subTest(path=path.name):
                self.assertEqual(
                    len(entries),
                    len(set(entries)),
                    f"duplicate entries in {path.name}",
                )


class FunctionIndexTestCoverageAllowlistTest(unittest.TestCase):
    """`ci_function_index_test_coverage_allowlist.txt` is shrink-only:

    - no duplicate entries;
    - every entry names a documented function in docs/function_index.yaml
      (no orphan entries that cover nothing).
    """

    SCRIPT = CI_CHECK_FUNCTION_INDEX_TEST_COVERAGE

    def _write_index(self, root: Path, content: str) -> Path:
        idx = root / "docs" / "function_index.yaml"
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(content, encoding="utf-8")
        return idx

    def _write_allowlist(self, root: Path, content: str) -> Path:
        al = root / "ci_function_index_test_coverage_allowlist.txt"
        al.write_text(content, encoding="utf-8")
        return al

    def _index_with(self, *names: str) -> str:
        lines = [
            "format: function_index_v1",
            "source: docs/FUNCTIONS.md",
            f"count: {len(names)}",
            "functions:",
        ]
        for i, n in enumerate(names, 1):
            lines.extend(
                [
                    "  - section: 1",
                    '    section_title: "S"',
                    f"    name: {n}",
                    f"    signature: \"{n}()\"",
                    "    description: \"d\"",
                    "    source: list",
                    f"    line: {i}",
                ]
            )
        return "\n".join(lines) + "\n"

    def _run_with_fixtures(self, root: Path, index_names: tuple[str, ...], allowlist: str):
        self._write_index(root, self._index_with(*index_names))
        self._write_allowlist(root, allowlist)
        (root / "app/src/test/java").mkdir(parents=True)
        return run_guard(self.SCRIPT, root)

    def test_fails_on_duplicate_allowlist_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._run_with_fixtures(root, ("foo", "bar"), "foo\nbar\nfoo\n")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("duplicate", result.stdout.lower())

    def test_fails_on_orphan_allowlist_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._run_with_fixtures(root, ("foo",), "foo\nnotAFunction\n")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("notAFunction", result.stdout)

    def test_passes_on_clean_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._run_with_fixtures(root, ("foo", "bar"), "foo\nbar\n")
        self.assertEqual(result.returncode, 0, result.stdout)


class FunctionIndexTestCoverageGuardTest(unittest.TestCase):
    """`ci_check_function_index_test_coverage.py` must fail when a documented
    function has no unit test referencing it, and accept one that does."""

    SCRIPT = CI_CHECK_FUNCTION_INDEX_TEST_COVERAGE

    def _write_index(self, root: Path, content: str) -> Path:
        idx = root / "docs" / "function_index.yaml"
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(content, encoding="utf-8")
        return idx

    def _write_allowlist(self, root: Path, content: str) -> Path:
        al = root / "ci_function_index_test_coverage_allowlist.txt"
        al.write_text(content, encoding="utf-8")
        return al

    def _write_test(self, root: Path, relpath: str, content: str) -> Path:
        p = root / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def test_fails_when_documented_function_has_no_test_reference(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            (tmp / "app/src/test/java").mkdir(parents=True)
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("documented", result.stdout)

    def test_passes_when_documented_function_is_referenced_in_test(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: documented\n"
            "    signature: \"documented()\"\n"
            "    description: \"d\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        kotlin = (
            "package example\n\n"
            "class FooTest {\n"
            "  fun testDocumented() { documented() }\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_test(tmp, "app/src/test/java/example/FooTest.kt", kotlin)
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_function_is_allowlisted(self) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 1\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: undocumented\n"
            "    signature: \"undocumented()\"\n"
            "    description: \"u\"\n"
            "    source: list\n"
            "    line: 1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            (tmp / "app/src/test/java").mkdir(parents=True)
            self._write_allowlist(tmp, "undocumented\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_multi_word_title_does_not_create_obligation_but_single_word_function_does(
        self,
    ) -> None:
        index = (
            "format: function_index_v1\n"
            "source: docs/FUNCTIONS.md\n"
            "count: 2\n"
            "functions:\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: \"Loading Indicator\"\n"
            "    signature: \"\"\n"
            "    description: \"A progress bar overlay.\"\n"
            "    source: list\n"
            "    line: 1\n"
            "  - section: 1\n"
            "    section_title: \"S\"\n"
            "    name: Loading\n"
            "    signature: \"Loading()\"\n"
            "    description: \"l\"\n"
            "    source: list\n"
            "    line: 2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            (tmp / "app/src/test/java").mkdir(parents=True)
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Loading", result.stdout)
        self.assertNotIn("Indicator", result.stdout)


class PublicApiDocsAllowlistOrphanTest(unittest.TestCase):
    """`ci_public_api_docs_allowlist.txt` must reject orphan entries — names
    that do not correspond to any public function in app/src/main/java."""

    SCRIPT = CI_CHECK_PUBLIC_API_DOCS

    def _write_kotlin(self, root: Path, relpath: str, content: str) -> Path:
        p = root / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def _write_allowlist(self, root: Path, content: str) -> Path:
        al = root / "ci_public_api_docs_allowlist.txt"
        al.write_text(content, encoding="utf-8")
        return al

    def test_fails_on_orphan_allowlist_entry(self) -> None:
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun realFunction() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            self._write_allowlist(tmp, "realFunction\nnonexistentFunction\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("nonexistentFunction", result.stdout)

    def test_passes_on_clean_allowlist(self) -> None:
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun realFunction() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            self._write_allowlist(tmp, "realFunction\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)


class FunctionIndexCoverageAllowlistOrphanTest(unittest.TestCase):
    """`ci_function_index_coverage_allowlist.txt` must reject orphan entries —
    names that correspond to no public function in app/src/main/java."""

    SCRIPT = REPO_ROOT / "ci_check_function_index_coverage.py"

    def _write_index(self, root: Path, content: str) -> Path:
        idx = root / "docs" / "function_index.yaml"
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(content, encoding="utf-8")
        return idx

    def _write_allowlist(self, root: Path, content: str) -> Path:
        al = root / "ci_function_index_coverage_allowlist.txt"
        al.write_text(content, encoding="utf-8")
        return al

    def _write_kotlin(self, root: Path, relpath: str, content: str) -> Path:
        p = root / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def _index_with(self, *names: str) -> str:
        lines = [
            "format: function_index_v1",
            "source: docs/FUNCTIONS.md",
            f"count: {len(names)}",
            "functions:",
        ]
        for i, n in enumerate(names, 1):
            lines.extend(
                [
                    "  - section: 1",
                    '    section_title: "S"',
                    f"    name: {n}",
                    f"    signature: \"{n}()\"",
                    "    description: \"d\"",
                    "    source: list",
                    f"    line: {i}",
                ]
            )
        return "\n".join(lines) + "\n"

    def test_fails_on_orphan_allowlist_entry(self) -> None:
        index = self._index_with("otherFunction")
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun realFunction() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            self._write_allowlist(tmp, "realFunction\nnonexistentFunction\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("nonexistentFunction", result.stdout)

    def test_passes_on_clean_allowlist(self) -> None:
        index = self._index_with("otherFunction")
        kotlin = (
            "package example\n\n"
            "class Core {\n"
            "  fun realFunction() = 1\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_index(tmp, index)
            self._write_kotlin(tmp, "app/src/main/java/example/Core.kt", kotlin)
            self._write_allowlist(tmp, "realFunction\n")
            result = run_guard(self.SCRIPT, tmp)
        self.assertEqual(result.returncode, 0, result.stdout)


class FastModeTest(unittest.TestCase):
    """``--fast`` must run a lightweight subset of guards and exit 0 on a
    clean tree, so interactive development doesn't wait on the full suite."""

    def test_fast_flag_is_accepted_and_exits_zero_on_clean_tree(self) -> None:
        result = subprocess.run(
            [PY, str(REPO_ROOT / "scripts" / "test_ci_checks.py"), "--fast"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fast_mode_exits_nonzero_when_a_fast_guard_fails(self) -> None:
        """A fast guard that finds a real violation must still fail fast."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "bad.py").write_text("import os\nimport os\nx = 1\n", encoding="utf-8")
            result = subprocess.run(
                [PY, str(REPO_ROOT / "scripts" / "test_ci_checks.py"), "--fast", str(tmp / "bad.py")],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)


FAST_GUARDS = ("scripts/check_python_style.py",)


def run_fast_guard(script: Path, files: list[str]) -> int:
    """Run one fast guard over the given files; return its exit code."""
    result = subprocess.run(
        [PY, str(script), *files] if files else [PY, str(script)],
        capture_output=True,
        text=True,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def run_fast_mode(argv: list[str]) -> int:
    """Run the lightweight subset of guards (syntax + Python style) only.

    Used during interactive development so a fast failure surfaces in seconds
    instead of minutes. Returns the combined exit code (0 = all fast guards
    clean, non-zero = any fast guard found a violation).
    """
    # Strip any file args that look like test names for the fast path; the
    # fast mode checks real files, not unittest selectors.
    files = [a for a in argv if a not in ("--fast",) and not a.startswith("-")]
    code = 0
    for guard in FAST_GUARDS:
        guard_path = REPO_ROOT / guard
        if not guard_path.exists():
            print(f"fast mode: guard not found: {guard}", file=sys.stderr)
            code = 1
            continue
        if run_fast_guard(guard_path, files) != 0:
            code = 1
    return code


if __name__ == "__main__":
    if "--fast" in sys.argv:
        sys.exit(run_fast_mode(sys.argv[1:]))
    unittest.main(verbosity=2)
