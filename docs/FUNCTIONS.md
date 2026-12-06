# Functions & CI/CD Documentation: ChatPlayground Android Wrapper

This document describes the core build, CI/CD, and application runtime functions for `chatplayground-app`.

## 1. Build Functions (GitHub Actions CI/CD)

### `build-android` Workflow (`.github/workflows/build.yml`)
- **Trigger:** Triggers automatically on every `push` (and `pull_request`) to the main branch, as well as manually via `workflow_dispatch`.
- **Environment:** Runs on `ubuntu-latest`.
- **Steps:**
  1. **Checkout Repository:** Checks out the source code using `actions/checkout@v4`.
  2. **Set up JDK:** Configures JDK 17 (Temurin distribution) and enables the Gradle build-cache using `actions/setup-java@v5` (`cache: 'gradle'`).
  3. **Set up Android SDK:** Provisions the Android command-line tools, license acceptance, and `ANDROID_HOME` / `ANDROID_SDK_ROOT` / PATH via a SHA-pinned `android-actions/setup-android` action, declaring the required components through its `packages` input (`platform-tools`, `platforms;android-34`, `build-tools;34.0.0`) with `cmdline-tools-version: latest`.
  4. **Grant Gradle Wrapper Execution Permission:** Ensures `gradlew` is executable (`chmod +x gradlew`).
  5. **Build Debug APK:** Compiles and assembles the debug build via `./gradlew assembleDebug --stacktrace --console=plain`.
  6. **Assemble Android Test APK (Instrumentation Tests):** Compiles the `androidTest` source set to catch compilation errors in device-bound code without needing an emulator. This step is fail-closed: an assembly failure stops the workflow; it must not be masked with `|| true`.
  7. **Run Unit Tests:** Executes the JVM unit-test suite via `./gradlew testDebugUnitTest --no-daemon --stacktrace --console=plain`. The step no longer swallows failures — any non-zero exit blocks the pipeline.
  8. **Collect JUnit Test Results:** Copies `app/build/test-results/**/*.xml` into `junit-results/` so per-suite failures are inspectable without admin log access.
  9. **Check Unit Test Results:** Scans `junit-results/*.xml` via `ci_check_tests.py` and fails the pipeline when any `<testsuite>` reports non-zero `failures` or `errors`, or when no JUnit reports exist at all.
  10. **Verify Dependencies:** Runs `./gradlew androidDependencies` to check resolution.
  11. **Generate JaCoCo Report:** Attempts to generate code coverage via `./gradlew jacocoTestReport`.
  12. **Run Lint:** Executes `./gradlew lint` and fails if any warnings are found in `lint-results.html`.
  13. **Build Release APK:** Assembles the (unsigned) release build via `./gradlew assembleRelease --stacktrace --console=plain`.
  14. **Upload Artifacts:** Uploads the compiled APK outputs and JaCoCo execution data using `actions/upload-artifact@v4`.

### `robolectric.properties` + `ci_check_robolectric_sdk.py` (test SDK guard)
- **`app/src/test/resources/robolectric.properties`** — the single source of truth for the Android SDK that Robolectric emulates in unit tests (`sdk=26`). Robolectric 4.18 cannot instantiate `WebView` at API 34 (`NoClassDefFoundError`), and Android Keystore is unavailable under Robolectric, so 26 is the pinned, verified baseline for every suite.
- **`ci_check_robolectric_sdk.py`** — guard run in CI after `Check Unit Test Results` (and usable locally). It fails the build when the properties file is missing, when its `sdk` value is not exactly `26`, or when any test source under `app/src` still pins an SDK through `@Config(sdk = …)` / `@Config(minSdk = …)` / `@Config(maxSdk = …)`. The scan covers `app/src` in full (both `test` and `androidTest` source sets).

### `autonomy/` guard (`ci_check_autonomy_dirs.py`)
- **Purpose:** Canonical autonomy state lives only in `.autonomy/` at the repository root.
- **Behaviour:** Fails when a directory named `autonomy` exists anywhere other than `.autonomy/` at the root, or when `.autonomy/` itself is missing.

### `scripts/check_kotlin_style.py` (Final Newlines & Formatting Guard)
- **Purpose:** Fast, pure-Python guard asserting every `.kt` file ends with exactly one newline, uses no tab indentation, and carries no trailing whitespace.
- **Workflow Position:** Executed as an early-stage check alongside other Python-based style check and audit guards. In the CI pipeline, the exact checks and build steps follow the order: Style Check (`check_kotlin_style.py`, `check_python_style.py`) → Gradle Compile/Assemble → Unit Tests → Formatting/Linting (`lintKotlin` and `lint`), ensuring syntax/style errors fail the build within seconds before expensive Android compile or Gradle tasks run.
- **Self-Test:** Includes a multiline-expression-wrapping heuristic and an unused-import heuristic. The unused-import check deliberately exempts Kotlin names consumed implicitly by operator/delegate syntax (for example `getValue`, `setValue`, and `plus`); `--fix` must preserve these imports because their names do not appear at call sites.

### `scripts/check_python_style.py` (Python Style Guard)
- **Purpose:** Fast, pure-Python guard asserting every `.py` file under `scripts/` ends with a newline, uses no trailing whitespace, stays within 120-char lines, compiles cleanly, and has no duplicate top-level imports.
- **Workflow Position:** Runs alongside `check_kotlin_style.py` as an early-stage style check before Gradle tasks in CI.
- **Self-Test:** `PythonStyleGuardTest` in `scripts/test_ci_checks.py` covers syntax errors, trailing whitespace, line length, clean files, duplicate top-level imports, and that the build workflow and `.githooks/pre-push` both run the guard.

### `scripts/test_ci_checks.py` (CI Guard Self-Test Runner)

- **Purpose:** Runs the repository's Python CI guard self-tests (`scripts/*.py` guards plus Kotlin/Python style guards) to prove each guard discriminates between known-good and known-bad fixtures rather than silently always passing or always failing. Runs locally in seconds — no Gradle, Java, network, or Android SDK required — and is used by `.githooks/pre-push` and CI step "Verify CI Checks Reject Bad Input".
- **Usage:** `python3 scripts/test_ci_checks.py` runs the full suite; `python3 scripts/test_ci_checks.py --fast` runs only the lightweight fast guards (currently `scripts/check_python_style.py`) so interactive development gets a sub-second failure surface instead of waiting on the full suite. Positional test-name selectors are passed through to `unittest`.
- **Self-Test:** `FastModeTest` covers `--fast` accepting the flag and exiting 0 on a clean tree, and exiting non-zero when a fast guard finds a real violation (duplicate top-level import).

### `.githooks/pre-push` (Scoped Push Guard)
- **Purpose:** Before a push, runs the Kotlin style guard and `git diff --check` over the same changed Kotlin file list, blocking trailing whitespace or tab-indentation regressions without inspecting unrelated working-tree changes.
- **Activation:** `git config core.hooksPath .githooks`.
- **Test contract:** `PrePushHookTest` verifies the hook passes the changed file paths to both checks; the test uses a fake Git executable and does not contact a remote.

### `scripts/check_ci_status_freshness.py` (CI Status Freshness Guard)
- **Purpose:** Compares the HEAD SHA recorded in `.autonomy/ci_status.md` with the latest completed-successful `Build Android App` run on `main`, so autonomy notes cannot silently claim current worker evidence after the repository advances.
- **Usage:** `python3 scripts/check_ci_status_freshness.py`; it uses `gh run list` and `git rev-parse HEAD`, returning non-zero when no green run exists or the recorded worker SHA differs from HEAD.
- **Test contract:** `CiStatusFreshnessTest` covers matching, stale, and missing-green-run cases with injected command results; it does not contact GitHub. Missing, malformed, or truncated recorded worker SHA is rejected as invalid evidence, distinct from a valid but stale SHA. A recorded SHA must be exactly 40 hexadecimal characters, and a full-length value containing non-hex characters is rejected as malformed evidence.
- **Non-hex evidence:** A 40-character SHA-shaped value containing any non-hex character is malformed evidence and must fail closed before freshness comparison; this is covered by `CiStatusFreshnessTest`.

### `scripts/check_changed_kotlin.py` (Pre-Push Changed-Kotlin Wrapper)
- **Purpose:** Documented single-command entry point for vision item 249 / 274 (pre-push hook wrapper). Checks only the `.kt` files changed against HEAD (or a supplied base ref such as `origin/main`), failing fast on any Kotlin style violation so formatting regressions are caught locally in ~1s instead of after a multi-minute GitHub worker round-trip.
- **Usage:** `python3 scripts/check_changed_kotlin.py` (changed vs HEAD) or `python3 scripts/check_changed_kotlin.py origin/main` (changed vs a base ref).
- **Git binary override:** Set `CHANGED_KOTLIN_GIT` to a custom `git` path for testing (used by `CheckChangedKotlinTest` in `scripts/test_ci_checks.py`).
- **Relation to `.githooks/pre-push`:** `.githooks/pre-push` runs `scripts/check_kotlin_style.py` on every touched `.kt` file at push time; `scripts/check_changed_kotlin.py` is the documented CLI wrapper agents run *before* `git push` on exactly the same set of changed files.

## 2. Local Gradle Wrapper Utility
- `./gradlew`: Bootstraps Gradle using version 8.5 specified in `gradle/wrapper/gradle-wrapper.properties`.

## 3. Application Runtime Functions

### Offline Support & Caching (`OfflineCacheManager`)
- **`saveCachedResponse(url: String, data: String)`**: Caches response data for offline access in app cache storage.
- **`getCachedResponse(url: String): String?`**: Retrieves cached content when network connection is unavailable.
- **`clearCache()`**: Clears stored offline cache entries. (Now part of unified `DataClearer`).

### Push Notifications (`NotificationService`)
- **`handleTokenRefresh(token: String)`**: Registers and updates Firebase Cloud Messaging (FCM) device tokens.
- **`displayNotification(title: String, body: String)`**: Displays push notifications in the notification tray when received.

### Network Monitoring (`NetworkMonitor`)
- **`isOnline(): Boolean`**: Checks the active network capabilities for an available Internet transport (cellular, Wi-Fi, Ethernet).
- **`observeNetworkState(callback: (Boolean) -> Unit)`**: Registers a `ConnectivityManager.NetworkCallback` to stream online/offline network transitions in real-time. Overrides `onCapabilitiesChanged` to refresh validation (detecting captive portals) and `onUnavailable` to handle default-network loss.

### WebView UI & Loading (`MainActivity`)
- **Loading Indicator**: A `ProgressBar` overlay visible during page loads.
- **Offline Fallback**: Overrides `onReceivedError` to load `offline.html` when a main-frame network error occurs.
- **External Browser**: Menu option to open current URL in the system browser.
- **Safe Link Interception**: `shouldOverrideUrlLoading` intercepts non-HTTP/HTTPS schemes (`mailto:`, `tel:`) to launch system intents.
- **Custom Tabs for External Links**: User-initiated off-domain `http`/`https` links open in a secure Custom Tab with app-themed chrome.
- **Unified Data Clearing**: `action_clear_all_data` menu option delegates to `DataClearer` to wipe all caches, cookies, WebStorage (localStorage/sessionStorage), and SharedPreferences, then reset in-memory desktop mode and AppLock state. `DataClearer.webStorageDeleter` is an injectable seam (defaults to `WebStorage.getInstance().deleteAllData()`) so the clearing call can be unit-tested under Robolectric, whose `ShadowWebStorage` returns a stub with no observable state. `DataClearer.clearingStepObserver` is a test-only nullable callback seam that records the documented order without changing production behavior: offline cache, WebView cache, cookies, WebStorage, preferences, desktop mode, then AppLock.
- **Theme Selection**: Interactive dialog for Light/Dark/System themes, persisted in `theme_prefs`.
- **Back-Button History Navigation**: `OnBackPressedCallback` navigates `webView.goBack()` while history exists.
- **Lifecycle Teardown**: `onDestroy` detaches the WebView before calling `destroy()` to safely release the renderer binding.
- **Download Handling**: Sets a `DownloadListener` delegating to system `DownloadManager`.
- **Download Notifications**: `DownloadNotifier` sends system notifications on download start and completion.
- **Search/Find**: `findText` and `findNext` methods wrap `WebView.findAllAsync` and `WebView.findNext`.

### WebView Settings (`WebViewConfigurator`)
- **`configure(webView: WebView)`**: Applies app-wide policy: JavaScript enabled, DOM storage enabled, Mixed Content `NEVER_ALLOW`, local file/content access disabled, and custom User-Agent (`ChatPlayground/1.0`).

### Immersive Mode (`ImmersiveModeState`, `ImmersiveModeWindowAdapter`, `WindowApplier`)
- **`ImmersiveModeState.load/toggle`**: Pure-JVM state manager loading and persisting the user's immersive-mode choice in `immersive_mode_prefs`.
- **`ImmersiveModeWindowAdapter.apply`**: Thin Android window-insets adapter implementing `ImmersiveModeState.WindowApplier` using `WindowInsetsControllerCompat` to hide or show system bars; transient bars remain available with an edge swipe.
- **Menu integration**: `action_toggle_immersive_mode` toggles the persisted state, applies it immediately via `ImmersiveModeState.applyTo`, and updates the menu title. The adapter seam allows full testability without a real window.

### Desktop Mode (`DesktopModeHandler`)
- **`applyDesktopMode(enabled: Boolean)`**: DERIVES User-Agent and viewport settings (`useWideViewPort`, `loadWithOverviewMode`) for a desktop-like browsing experience.
- **Integration**: Toggled via menu; persisted in `desktop_mode_prefs`; applied in `onCreate` before any load.

### Content Filtering (`ContentFilterRequestHandler`)
- **`shouldIntercept(url: String): Boolean`**: Pure-JVM filter blocking known ad/tracker hosts (Google Ads, DoubleClick, Facebook Net) via `shouldInterceptRequest`. Host matching is case-insensitive and ignores ports/queries.

### WebView Remote Debugging (`WebViewDebugging`)
- **`configure(debugBuild: Boolean)`**: Enables `setWebContentsDebuggingEnabled(true)` only for debug builds.

### Link Routing (`LinkRouter`)
- **`isInAppUrl(url: String?): Boolean`**: Predicate for `chatplayground.ai` hosts.
- **`isExternalWebUrl(url: String?): Boolean`**: Predicate for other web links (destined for Custom Tabs).

### Secure Storage (`SecureStorage`)
- **`putString` / `getString`**: Encrypted persistence using `EncryptedSharedPreferences` (AES-256-GCM).
- **`authenticateWithBiometric`**: Displays system biometric prompt.
- **`getStringWithBiometric`**: Decrypts value only after successful biometric authentication.

### App Lock (`AppLock`)
- **Startup Gate**: If `enabled`, gates the initial `webView.loadUrl` behind a successful biometric `unlock()`. Unlocked state persists for the process life.

### Immersive Mode (`ImmersiveModeState`, `ImmersiveModeWindowAdapter`, `WindowApplier`)
- **`isImmersive`**: State indicating whether fullscreen immersive mode is enabled.
- **`load(prefs)` / `toggle(prefs)`**: Pure-JVM decision layer reading and persisting the `immersive_mode` preference so the choice survives activity recreation.
- **`WindowApplier`**: Nested functional interface inside `ImmersiveModeState` (`fun apply(immersive: Boolean)`). It is the seam that decouples the pure state/persistence layer from the Android window API, so the state and its application rules are unit-testable without a device or shadow plumbing.
- **`ImmersiveModeWindowAdapter.apply(window, immersive)`**: The production implementation of `WindowApplier`; uses `WindowInsetsControllerCompat` to hide/show system bars, with transient bars available through an edge swipe.
- **Integration**: `MainActivity` restores the persisted setting in `onCreate` before the first page load and applies it through the seam; the menu toggles it and updates between "Enter Immersive Mode" and "Exit Immersive Mode".
- **Instrumentation coverage**: `ImmersiveModeWindowAdapterInstrumentedTest` applies both states to a real activity window and verifies the insets controller uses transient-by-swipe behavior while hiding and restoring system bars.

### Deep Links (`DeepLinkResolver`)
- **`resolve(url: String?): String?`**: Maps incoming deep link Intents (scheme `chatplayground://` or `https://chatplayground.ai`) to canonical WebView URLs.

### Site Data Management (`WebStorageManager`)
- **`getOrigins(callback)`**: Fetches a map of origins (e.g., `https://chatplayground.ai`) that have stored data (localStorage/IndexedDB) and their usage.
- **`deleteOrigin(origin)`**: Clears all WebStorage for a specific origin.
- **`deleteAllData()`**: Clears WebStorage for all origins (delegated to by `DataClearer`).
- **`showSiteDataManagementDialog(activity)`**: Displays an interactive dialog listing origins with data, allowing per-site or global clearing. After a single-origin deletion, it re-fetches origins and refreshes the dialog so the cleared origin disappears immediately; when no origins remain, the empty-state message dialog is shown.
- **Testability**: Uses injectable seams (`originFetcher`, `originDeleter`, `allDataDeleter`) so the UI and logic can be verified under Robolectric where the real `WebStorage` is a stub.

## 4. Code Formatting Enforcement (CI)

### ktlint (`org.jmailen.kotlinter`)
- **Plugin**: `org.jmailen.kotlinter` version `4.3.0`.
- **`./gradlew :app:lintKotlin`**: Verifies Kotlin source formatting for `src/main` and `src/test`.

## 5. WebView Asset Interception (`AssetRequestHandler`)
- **`assetPathFor(url: String): String?`**: Maps `file:///android_asset/<path>` to bundled assets (`offline.html`). Intercepted in `shouldInterceptRequest` to serve bytes directly from the APK.

## 6. Navigation Retry Policy (`NavigationRetryPolicy`)
- **Retry Budget**: Exponential backoff retry (default 3 retries) for main-frame load failures. Reset on successful commit or new Intent. Sub-frame failures never retry.
- **`backoffDelayMs()`**: Returns `baseDelayMs * 2^retryCount` for the next retry, clamped at `maxDelayMs`. Defaults: `baseDelayMs = 1000`, `maxDelayMs = 60000`. (See `NavigationRetryPolicyTest` for executable fixtures and cap assertions).
- **Overflow protection**: The exponent is bounded (`MAX_SAFE_EXPONENT = 62`) so a very large retry count cannot overflow a `Long`; the delay always clamps to the positive `maxDelayMs` cap and never wraps negative.

| retryCount | baseDelayMs 1000 | Computed | Applied delay |
|------------|------------------|----------|---------------|
| 0 | 1000 | 1000 × 2⁰ = 1000 | 1000 ms |
| 1 | 1000 | 1000 × 2¹ = 2000 | 2000 ms |
| 2 | 1000 | 1000 × 2² = 4000 | 4000 ms |
| 3 | 1000 | 1000 × 2³ = 8000 | 8000 ms |
| 4 | 1000 | 1000 × 2⁴ = 16000 | 16000 ms |
| 5 | 1000 | 1000 × 2⁵ = 32000 | 32000 ms |
| 6 | 1000 | 1000 × 2⁶ = 64000 | 60000 ms (capped at maxDelayMs) |
| 7 | 1000 | 1000 × 2⁷ = 128000 | 60000 ms (capped at maxDelayMs) |

## 7. WebView Gesture Navigation (`GestureNavigationHandler`)
- **Swipe Gestures**: Detects horizontal flings for history navigation (Right = Back, Left = Forward).
- **Content Awareness**: `canContentScrollHorizontally()` keeps swipe events for code blocks and carousels inside the WebView instead of navigating history.

## 8. Preference Keys (`PreferenceKeys`)

`PreferenceKeys` is the single source of truth for the SharedPreferences file
and key names used by theme, desktop-mode, immersive-mode, and general app data
settings. Production code uses these constants instead of repeating string
literals, preventing a read/write mismatch when a setting is persisted or
cleared. This is a constants-only utility and has no runtime side effects.

## 9. Test Utility: Singleton Cleanup (`SingletonCleanupRule`)
- **TestWatcher**: Shared JUnit rule that resets `AppLock`, `DesktopModeHandler`, and `SecureStorage` seams after every test to prevent cross-test state contamination.

## 10. Robolectric 4.18.1 Dialog Shadow Quirk
- **`ShadowAlertDialog.getLatestAlertDialog()` returns null** in Robolectric 4.18.1 even when an `AlertDialog` is showing, while `ShadowAlertDialog.getLatestDialog()` correctly returns the live `androidx.appcompat.app.AlertDialog`.
- **Rule**: tests asserting a visible alert dialog must read `getLatestDialog()` and cast to `AlertDialog`, e.g. `val alert = ShadowAlertDialog.getLatestDialog() as androidx.appcompat.app.AlertDialog`. Do not assert non-null on `getLatestAlertDialog()` — it will always be null regardless of dialog state.
- **Affected tests**: `MainActivitySiteDataTest` (origin listing, delete-origin click, empty-state) already uses the `getLatestDialog()` cast pattern. Any future dialog test must follow it.

## 11. Function Index Export & Structure Guard

### `scripts/export_function_index.py` (documentation → YAML exporter)
- **Purpose:** Parses the `##`/`###`/list-item structure of this document and emits the machine-readable index `docs/function_index.yaml` so agents can verify documented functions without parsing Markdown.
- **Heading links:** Section headings in the form `## [Title](#anchor)` are accepted; the exported `section_title` retains the visible title (`Title`) without the anchor markup.
- **Entry schema:** every entry carries `section`, `section_title`, `name`, `signature`, `description`, `source` (`heading`, `list` or `heading+list`) and `line` (the 1-based line in this document where the entry was declared).
- **Quoting:** scalar values are emitted as JSON-compatible double-quoted strings (`json.dumps`), so descriptions containing `"` or `\` remain valid YAML. A bare scalar is used only when the value contains no YAML-special characters.
- **Usage:** `python3 scripts/export_function_index.py [docs/FUNCTIONS.md] [docs/function_index.yaml]` — defaults read/write the two repository paths above.

### `ci_check_function_index.py` (index structure & freshness guard)
- **Purpose:** Fails CI when the exported index is malformed, incomplete, or out of date with this document.
- **Structure checks:** the index must declare `format`, `source`, `count` and `functions`; `count` must equal the number of entries; every entry must contain all seven schema keys; `name` must be non-empty; `line` must be a positive integer within the source document.
- **Freshness check:** the committed `docs/function_index.yaml` must byte-for-byte equal a fresh export from `docs/FUNCTIONS.md`; otherwise the guard fails with the command needed to regenerate it.
- **Usage:** `python3 ci_check_function_index.py [--index docs/function_index.yaml] [--source docs/FUNCTIONS.md]`.
- **Self-test:** `scripts/test_ci_checks.py::FunctionIndexGuardTest` proves the guard rejects a missing file, a missing key, a count mismatch, an empty name, an invalid line number and a stale index, and accepts a freshly generated index.

### `ci_check_function_index_coverage.py` (code → index coverage guard)
- **Purpose:** The structure guard above proves the *index* is well-formed; this guard proves the *code* is actually represented in it. It fails CI when a public Kotlin function under `app/src/main/java` has no entry in `docs/function_index.yaml`.
- **Detection:** scans `fun` declarations, skipping `private`/`internal`/`protected`/`override` (overrides re-document the interface they implement) and `*ForTesting` seams, which exist only so unit tests can reset singletons and are not published surface.
- **Matching:** index entry names are written for humans ("Loading Indicator", "`putString` / `getString`"), so each name is split into identifier tokens and a function counts as documented when its own name is one of those tokens — no index format change required.
- **Ratchet:** `ci_function_index_coverage_allowlist.txt` holds the pre-guard backlog of undocumented functions. It is shrink-only: delete a line when the function is documented, never add one to silence new code.
- **Usage:** `python3 ci_check_function_index_coverage.py [--main app/src/main/java] [--index docs/function_index.yaml] [--allowlist ci_function_index_coverage_allowlist.txt]`.
- **Self-test:** `scripts/test_ci_checks.py::FunctionIndexCoverageGuardTest` covers the missing-function failure, the allowlist escape, the fully-documented pass, and that `open`/`abstract` functions are still checked.

## 12. Coverage Guard (`ci_check_coverage.py`)
- **Purpose:** Verify every Kotlin production file under `app/src/main/java` has a matching unit/instrumentation test file, unless the exact filename is listed in `ci_coverage_allowlist.txt`.
- **Allowlist contract:** The allowlist is reserved for Android-only production components that cannot be meaningfully exercised by the JVM test source set. A test must prove that an exact allowlist entry suppresses only that uncovered file; broad or substring-based bypasses are not acceptable.
- **Usage:** `python3 ci_check_coverage.py`.
- **Self-test:** `scripts/test_ci_checks.py::CoverageGuardTest` covers uncovered-file rejection, matching-test acceptance, and the exact-filename allowlist bypass.

## 14. CI Evidence Sidecar (`ci_status.json`)
- **Purpose:** A machine-readable JSON record generated alongside `ci_status.md` containing worker ID, full SHA, conclusion, and timestamp.
- **Contract:** The JSON schema must contain all four fields. The timestamp must be a valid ISO 8601 UTC string. The sidecar is validated against the Markdown evidence; discrepancies trigger a build failure, ensuring the human-readable Markdown is never stale relative to the structured machine record.
- **Usage:** Generated by `scripts/record_latest_green_run.py` and validated by `scripts/check_ci_status_freshness.py`.

## 13. KDoc Link Resolution Guard (`scripts/ci_check_kdoc_links.py`)
Every KDoc `[Symbol]` reference in `app/src/main/java/**/*.kt` must resolve to a real
symbol defined in the same tree, a function/lambda parameter in scope, or a
whitelisted standard-library / Android framework type. A dangling `[Foo]` link
silently documents something that does not exist; this guard fails CI when any
KDoc reference cannot be resolved.

### Scope
- Kotlin declarations that introduce a name: `class`, `object`, `interface`,
  `enum`, `fun`, `val`, `var`, `typealias`.
- Function parameter names (`[key]` on `fun remove(key: String)` documents that
  parameter) and lambda parameter names (`{ item: Int -> ... }`).
- KDoc reference spans `[Name]` or `[Name.member]` / `[Name.member()]` — only
  the leading identifier token is checked.
- Anything in `WHITELIST` (Kotlin stdlib + common Android framework types) or
  `WHITELIST_MEMBERS` (known members of those types) is accepted without a
  project definition.

### Behavior
Fails CI with a clear report listing each dangling `[ref]` at `path:line` when
a reference cannot be resolved to any of the above.

### Usage
`python3 scripts/ci_check_kdoc_links.py [--main app/src/main/java]`

Exit codes: `0` = all links resolve, `1` = dangling link found, `2` = usage error.

### Ratchet
`WHITELIST` / `WHITELIST_MEMBERS` are shrink-only: never add to silence a new
project symbol that lacks a definition — give it a definition instead.

### Self-test
`scripts/test_ci_checks.py::KDocLinksGuardTest` proves the guard resolves links
to defined symbols, function parameters, lambda parameters, whitelisted stdlib
types, and whitelisted members; and that it fails on a dangling reference.

### CI position
Run as `Verify KDoc Links Resolve` immediately after `Verify Public API Docs/KDoc Guard` in `.github/workflows/build.yml`.

## 15. Autonomy Evidence Update Order

### `scripts/record_latest_green_run.py` (CI evidence writer)

- **Purpose:** Identifies the latest completed-successful `Build Android App` run on `main` via `gh run list` and writes the machine-readable sidecar `.autonomy/ci_status.json` and the human-readable `.autonomy/ci_status.md` and `.autonomy/last_run.md` from it. Exit 0 on success; non-zero when no green `main` run exists (never blocks a cycle — a non-green HEAD just means nothing new to record).
- **Contract:** The JSON sidecar must contain exactly `workerId`, `headSha` (full 40-char hex SHA), `conclusion`, and `timestamp` (ISO 8601 UTC). The Markdown files record the same worker ID, push SHA, conclusion, and timestamp so every cron run has visibility into current CI state without re-querying GitHub.
- **Usage:** `python3 scripts/record_latest_green_run.py`.
- **Self-test:** `scripts/test_ci_checks.py::RecordLatestGreenRunTest` covers the happy path (records a green run) and the no-green-run failure case.

### `scripts/check_ci_status_freshness.py` (freshness guard)

- **Purpose:** Compares the worker SHA recorded in `.autonomy/ci_status.md` against the latest completed-successful `Build Android App` run on `main`, so autonomy notes cannot silently claim current worker evidence after the repository advances.
- **Usage:** `python3 scripts/check_ci_status_freshness.py`; it uses `gh run list` and `git rev-parse HEAD`, returning non-zero when no green run exists or the recorded worker SHA differs from the latest green run's head SHA.
- **Fail-closed evidence:** A missing, malformed, or truncated recorded worker SHA is rejected as invalid evidence, distinct from a valid but stale SHA. The SHA must be exactly 40 hexadecimal characters; a full-length value containing non-hex characters is malformed.
- **Self-test:** `scripts/test_ci_checks.py::CiStatusFreshnessTest` covers matching, stale, malformed, truncated, and missing-green-run cases with injected command results; it does not contact GitHub.

### Evidence update order (the contract)

Every cycle that pushes code to `main` must follow this order so the freshness guard never sees a window where pushed code is unmatched by recorded green evidence:

1. **Record** — run `scripts/record_latest_green_run.py` after a green worker build to capture the latest successful run's ID, full SHA, conclusion, and timestamp into `.autonomy/ci_status.json`, `.autonomy/ci_status.md`, and `.autonomy/last_run.md`.
2. **Co-commit** — commit all three autonomy files together in the same commit. A partial commit (only one or two of the three) is rejected by `.githooks/pre-push` (vision #316).
3. **Push** — push the commit to `main`. The GitHub worker builds and tests it.
4. **Verify** — confirm with `gh run list` that a new green `Build Android App` run exists at the new HEAD. If the worker run is red, fix it before starting any unrelated work (AUTONOMY.md failure policy).

A cron run that finds the tree already green and clean simply re-confirms freshness via `check_ci_status_freshness.py` and records IDLE if there is no new work.

### 15.3 Hook Activation (`core.hooksPath`)

The `.githooks/pre-commit`, `.githooks/pre-push`, and `.githooks/post-push` guards only run when Git is configured to look in `.githooks`:

```
git config core.hooksPath .githooks
```

Without this activation, contributors can bypass the Kotlin style guard, the autonomy status-file co-staging rule, and the post-push CI-evidence sync. GitHub Actions CI enforces the pre-push rules regardless (workflow step "Run Pre-Push Guard on Changed Files"), but local commits depend on `core.hooksPath` being set — new contributors should run the activation command once after cloning.
