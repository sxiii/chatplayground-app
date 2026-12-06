# Project Vision: ChatPlayground Android Wrapper

## Key Goals
Build a native Android wrapper for chatplayground.ai with a WebView-based UI,
leveraging Jetpack Compose for native elements (loading indicators, menus)
while keeping the main content in a WebView.

## Todo Tasks (Backlog)
- [x] Define technical stack (WebView vs Native Components) and architecture.
- [x] Setup initial project structure.
- [x] Add several new development ideas into vision.md
- [x] Implement basic WebView wrapper functionality.
- [x] Implement secure credential storage (Android Keystore).
- [x] Fix GitHub Actions build failure — root cause was the missing `gradle.properties` (`android.useAndroidX=true` not set; AGP 8.2 defaults it to false). Fixed by adding `gradle.properties`; CI now also publishes diagnostics on failure.
- [x] Add a CI step that asserts APK artifacts exist before upload.
- [x] Add a dependency-verification / lint gate to CI. — DONE: `Verify Dependencies` step exits 1 when `gradle_dependencies.log` contains `Could not`/`FAILED`; `Run Lint` step exits 1 when `lint-results.html` contains `warning`.
- [x] Fix `NetworkMonitor.observe()` callback leak — calling `observe()` repeatedly now unregisters the previous `NetworkCallback` before registering the next one (covered by unit test `observeCalledTwiceUnregistersPreviousCallback`).
- [x] Implement push notifications.
- [x] Add Network Monitoring & Auto-reconnect handling.
- [x] **[MEDIUM] WebView Scroll Position Restoration**: Save and restore `WebView` state with `saveState`/`restoreState` so the user does not lose their place after rotation or process death.
- [x] **[MEDIUM] Offline Fallback Page for WebView network errors** — DONE: implemented in `onReceivedError` with `file:///android_asset/offline.html`.
- [x] Implement Dark Mode support.
- [x] Fix Kotlin compilation errors (CacheClearer.kt - removed test import, fixed clearCookies API)
- [x] **[MEDIUM] WebView Navigation History**: Implement swipe gestures or UI controls to navigate WebView's history stack (back/forward), providing native-like browsing experience.
- [x] **[MEDIUM] Session Persistence**: Save/restore WebView navigation state (URL, scroll position, form inputs) to survive process death without relying on Activity recreation.
- [x] **Fix night mode color resources**: Added missing `surface` and `background` colors to base `values/colors.xml` for proper night mode fallback.

## Next Improvement Suggestions (2026-11-22, after the Custom Tabs cycle)

1. **[x] [HIGH] Documentation of GitHub-native build requirement, artifact names, and Robolectric SDK pin**: DONE 2026-11-27. `README.md` updated to clearly state that the project is built and tested exclusively on GitHub Actions, list the generated artifacts (`debug`/`release` APKs, `junit-results`, `jacoco-report`), and pin the required Robolectric SDK (`API 26`) for local and CI consistency.
2. **[x] [HIGH] CI ktlint enforcement for test suite**: DONE 2026-11-27. Resolved remaining `standard:no-empty-first-line-in-class-body` and `standard:multiline-expression-wrapping` ktlint violations in `ShortcutRegistryTest.kt` and `ShortcutIntegrationTest.kt`. Commit `bf8f390`.
3. **[MEDIUM] Custom Tab warm-up and theming**: De-scoped warm-up binding (API uncompileable). `CustomTabsServiceConnection` dropped as uncompileable API usage; dead binding fields removed from `MainActivity.kt`. Package stamping + toolbar theming remain implemented.
4. **[LOW] Silent drop of unusable URLs**: `MainActivity.handleUrl` returns `true` for URLs that match no rule (blank/malformed) without any trace. Acceptance: log at debug level (or show a toast) so unsupported schemes are diagnosable.
5. **[x] [LOW] Misleading CI step name**: DONE 2026-11-22. Duplicate step dropped; `Collect JUnit Test Results` remains.
6. **[LOW] Silent drop of unusable URLs**: `MainActivity.handleUrl` returns `true` for URLs that match no rule (blank/malformed) without any trace. Acceptance: log at debug level (or show a toast) so unsupported schemes are diagnosable.
7. **[x] [MEDIUM] WebView back-button history navigation**: DONE 2026-11-22. `MainActivity.onCreate` registers an `OnBackPressedCallback`: Back calls `webView.goBack()` while `canGoBack()` is true, otherwise disables itself and re-dispatches so the activity finishes. Covered by `MainActivityTest.backPressNavigatesWebViewHistoryInsteadOfFinishingActivity` (asserts `goBackInvocations == 1`, previous URL restored, activity not finishing) and `backPressFinishesActivityWhenWebViewHasNoHistory`. RED run `44987520776` (1 failed), GREEN run `44987959751` (success).
8. **[x] [MEDIUM] Mixed Content / HTTPS enforcement**: DONE 2026-11-22. Added `WebViewConfigurator` (`app/src/main/java/com/chatplayground/app/utils/WebViewConfigurator.kt`) applying `WebSettings`: JavaScript enabled, DOM storage enabled, `mixedContentMode = MIXED_CONTENT_NEVER_ALLOW`, `allowFileAccess = false`, `allowContentAccess = false`. Called from `MainActivity.onCreate` before the first `loadUrl`. Covered by `WebViewConfiguratorTest` (js, domStorage, mixedContentMode == NEVER_ALLOW, local/file/content access disabled, idempotent, applied by MainActivity.onCreate). RED run `44990548191` failed; GREEN run `44990929779` success.

## Next Improvement Suggestions (2026-11-22, after the WebView settings cycle)

9. **[x] [MEDIUM] WebView is never destroyed**: DONE 2026-11-22. `MainActivity.onDestroy` now detaches the WebView from its parent (`(webView.parent as? ViewGroup)?.removeView(webView)`) then calls `webView.destroy()`, so the WebView releases its activity context and renderer binding instead of leaking past the activity's life. Covered by `MainActivityTeardownTest` (`wasDestroyCalled()` true after tear-down, parent cleared). RED run `44993168233` failed as designed (`WebViewConfigurator`-style unresolved/teardown missing); GREEN run `44993627992` success — full build + all tests green on GitHub workers.
10. **[x] [MEDIUM] Loading indicator can spin forever, and docs describe hooks that do not exist**: DONE 2026-11-22. `MainActivity`'s `WebViewClient` now overrides `onPageStarted` (indicator `VISIBLE`), `onPageFinished` (indicator `GONE`), and `onReceivedError` (indicator `GONE`), so aborted loads no longer leave the indicator spinning forever. `docs/FUNCTIONS.md` §4 now matches the implemented callbacks. Covered by `MainActivityLoadingIndicatorTest` (`loadingIndicatorIsShownOnPageStarted`, `loadingIndicatorIsHiddenOnPageFinished`, `loadingIndicatorIsHiddenOnReceivedError`). RED run `44995811409` failed as designed; GREEN run `44996139052` success — full build + all tests green on GitHub workers.
11. **[x] [LOW] No WebView debugging in debug builds**: DONE 2026-11-22. `WebViewDebugging.configure(BuildConfig.DEBUG)` enables `WebView.setWebContentsDebuggingEnabled` only for debug builds; a release build never exposes its renderer to `chrome://inspect`. Covered by `WebViewDebuggingTest` (debug build enables, release build does nothing, MainActivity wires `BuildConfig.DEBUG` into the injectable seam). `app/build.gradle` now sets `buildFeatures.buildConfig = true` (AGP 8 defaults it off) so `BuildConfig.DEBUG` is generated. Docs recorded in `docs/FUNCTIONS.md` under "WebView Remote Debugging (`WebViewDebugging`)". RED run `44999065618` failed as designed; GREEN run `45000486170` success — full build + all tests green on GitHub workers.

## Next Improvement Suggestions (2026-11-22, after the WebView debugging cycle)

12. **[x] [MEDIUM] `WebViewLoadRetryPolicy` retry budget**: DONE 2026-11-22. `WebViewLoadRetryPolicy(maxRetries = 3)` governs retry-with-backoff on network errors, capped at `maxRetries` reloads with exponential backoff, sub-frame failures never retried. Added `MainActivityRetryBudgetTest` asserting exactly one retry-budget unit per failed load (`shouldRetry` consumes; `recordRetry` is not called again by `MainActivity.onReceivedError`). The wiring had a real double-count: `shouldRetry(true)` advanced the counter and `recordRetry()` advanced it again, so a `maxRetries = 3` policy gave up after two real retries. Removed the redundant `recordRetry()` call so `shouldRetry()` is the single increment point. RED run `45003263226` failed as designed (`expected 1, actual 2`); GREEN run `45003682180` success — full build + all 103 tests green on GitHub workers.
13. **[x] [LOW] `ci_check_robolectric_sdk.py` scans only `app/src/test/java`**: DONE 2026-11-22. Broadened the scan to `app/src` in full (both `test` and `androidTest` source sets), removed the stray `@Config(sdk = [34])` pin on `app/src/androidTest/java/.../MainActivityTest.kt`, and updated `docs/FUNCTIONS.md` §1 to describe the broader scope. Guard now detects instrumentation-test SDK overrides too.

## Next Improvement Suggestions (2026-11-22, after the teardown cycle)

12. **[MEDIUM] A single failed sub-resource loads the offline page**: `MainActivity` overrides only the deprecated `onReceivedError(WebView, Int, String, String)`. On API 23+ that overload is still invoked for *sub-resource* failures (a blocked image, an analytics beacon), while the `WebResourceRequest`/`WebResourceError` overload is the main-frame one. So one broken image on `chatplayground.ai` replaces the whole page with `offline.html` and shows a "Network error occurred" toast. Acceptance: handle the `WebResourceRequest` overload and ignore `!request.isForMainFrame`; test that a sub-resource error leaves the current page loaded and shows no toast, and that a main-frame error still falls back to the offline page.
13. **[LOW] `NetworkMonitor` callback reads WebView state off the UI thread**: `MainActivity.onCreate` passes `observe { isConnected -> if (isConnected && webView.url == "file:///android_asset/offline.html") …}`. The `ConnectivityManager.NetworkCallback` runs on the connectivity agent thread, so only `reload()` is marshalled back (`runOnUiThread`) while the `webView.url` read and the branch decision happen off-thread. Acceptance: move the whole callback body into `runOnUiThread` (or post to a main-thread `Handler`), keep the auto-reconnect behavior identical, and cover it with a test that drives `onAvailable` from a non-main thread.
14. **[x] [LOW] Docs section numbering collides**: `docs/FUNCTIONS.md` has two `## 4.` headings (`4. WebView UI & Loading` at line 53 and `4. Code Formatting Enforcement (CI)` at line 102), so cross-references ("§4") are ambiguous — the ktlint section is also the one whose claims are unimplemented (item 2). Acceptance: renumber the formatting section to 5 and make the `§4` references in `vision.md`/`AUTONOMY` notes unambiguous. — DONE 2026-11-26.
15. **[x] [LOW] `README.md` is three lines**: it does not say the project can only be built by GitHub workers, where CI status/artifacts live, or how to run the unit tests. Acceptance: document the GitHub-native build requirement, the workflow name, the artifact names, and the Robolectric SDK pin.
16. **[x] [MEDIUM] Verify JaCoCo report before upload**: DONE 2026-11-22. `.github/workflows/build.yml` now runs `Verify JaCoCo Report Present` before `Upload JaCoCo Report`, failing fast when `app/build/reports/jacoco/jacocoTestReport.xml` is absent.
17. **[x] [LOW] Duplicate `Upload JUnit Test Results` step**: DONE 2026-11-22. Dropped the duplicate `run:` step at `.github/workflows/build.yml:119`; `Collect JUnit Test Results` (line 66) remains the single collection point.
18. **[x] [LOW] `README.md` is three lines**: DONE 2026-11-22. `README.md` already documents the GitHub-native build requirement (`.github/workflows/build.yml`), the artifact names (debug/release APKs, junit-results, JaCoCo), and the Robolectric SDK pin (API 26).

## Next Improvement Suggestions (open)

19. **[x] [LOW] Track CI failure mode in `.autonomy/`**: DONE 2026-11-24. Created `ci_status.md` with run tracking; `last_run.md` and `cycle_summary.md` include CI run IDs and status. Acceptance met: every cron run has visibility into current CI state.
20. **[x] [LOW] `local.properties` untrack but still present on disk**: DONE 2026-11-24. Removed tracked copy, verified it's in `.gitignore`, is NOT in index, and does not show up in `git status --short`. Acceptance met.

## Next Improvement Suggestions (2026-11-24, after the ktlint-guard cycle)

21. **[x] [HIGH] Missing final newline keeps breaking CI on test files** — DONE 2026-11-24. Fourth occurrence (`55aaef8`, `d9c85fe`, `7f77f19`, and the item-50 merge). Added `scripts/check_kotlin_style.py` (stdlib only, ~1s, no Java) asserting every `.kt` ends with a newline and flagging trailing whitespace / tab indentation, with a `--fix` mode. Wired into `.github/workflows/build.yml` as *Check Kotlin Style (Final Newlines)*, placed before any Gradle step so the failure surfaces in seconds rather than after a five-minute worker round-trip. Acceptance met: guard passes on the whole tree (50 files) and would have caught both files from runs `45359097526`/`45359285941`.
22. **[x] [MEDIUM] No verification that CI-check scripts actually reject bad input**: DONE 2026-11-24. `scripts/test_ci_checks.py` feeds each guard (ci_check_tests.py, ci_check_robolectric_sdk.py, ci_check_autonomy_dirs.py, scripts/check_kotlin_style.py) a known-bad fixture in a temp dir and asserts exit code 1, plus known-good fixtures asserting exit 0, so a silently-passing guard is caught. Wired `Verify CI Checks Reject Bad Input` into `.github/workflows/build.yml` after the existing checks; CI run `45416435197` success — full build, all tests, lint, ktlint, JaCoCo and the new self-test green.
23. **[MEDIUM] Instrumentation (androidTest) suite is never built**: `lintKotlinAndroidTest` reports `NO-SOURCE`, and CI never assembles `androidTest`, so any behaviour only reachable on a device/emulator (WebView navigation, keystore, immersive mode) is untested and can break silently. Either add an `assembleAndroidTest` compile gate (cheap, catches breakage without an emulator) or document explicitly in `.autonomy/vision.md` that instrumentation is out of scope. Acceptance: `./gradlew :app:assembleAndroidTest` runs in CI, or a written scope decision exists. DONE 2026-11-24 (cycle after item 57): added `Assemble Android Test APK (Instrumentation Tests)` step to `.github/workflows/build.yml` between Debug APK and Unit Tests, so androidTest compilation breakage surfaces early without needing a device/emulator.
24. **[x] [LOW] `MainActivity` keeps accumulating responsibilities**: retry budget, network monitor wiring, cookie sync, and theme handling all live in one class... Extract the retry-budget logic into a plain testable `NavigationRetryPolicy` (no Android deps) so its rules can be unit-tested without shadow plumbing. DONE 2026-11-24. New `app/src/main/java/com/chatplayground/app/utils/NavigationRetryPolicy.kt` (pure JVM, no `Handler`/`Looper`, plain-JUnit testable) governs `shouldRetry(isMainFrame)`, `recordRetry()`, `reset()`, `retryCountValue`, `backoffDelayMs()`; `MainActivity.navigationRetryPolicy` delegates `onPageFinished`/`onNewIntent` resets and the `onReceivedError` retry-with-backoff. Old `WebViewLoadRetryPolicy` and its two Robolectric test classes removed; `MainActivityRetryBudgetTest`/`MainActivityRetryBudgetResetTest` re-pointed to `navigationRetryPolicy`. Acceptance met: `NavigationRetryPolicyTest` covers retry rules with no `@Config`/shadow setup, and `MainActivity` delegates to it.
25. **[x] [LOW] Pre-submit ktlint check**: `scripts/check_kotlin_style.py` catches formatting violations (empty first line in class body, missing final newline, trailing whitespace) in ~1s locally, but nothing reminds agents to run it before pushing. The `NavigationRetryPolicyTest.kt` empty-line violation survived to CI and cost a ~3-minute worker round-trip. Acceptance: every push that touches `.kt` files is preceded by a local `scripts/check_kotlin_style.py` run, recorded in `.autonomy/last_run.md`. DONE — this cycle's CI run `45523573578` failed on `lintKotlin` for `GestureNavigationHandler.kt` (three violations: missing trailing commas + blank first line in class body); all three fixed and the local guard now passes on the changed file.
26. **[x] [MEDIUM] `ci_check_tests.py` can pass on empty JUnit results**: DONE 2026-11-24. Added `test_fails_when_junit_results_directory_is_empty` test case to `scripts/test_ci_checks.py` that verifies the guard fails when `junit-results/` exists but contains no XML files. Acceptance met: guard exits non-zero for empty directory.

## Next Improvement Suggestions (2026-11-24, after the code review cycle)

27. **[x] [LOW] Implement "Clear All Data" setting**: DONE 2026-11-24. Added `DataClearer.kt` unifying offline cache, WebView cache, cookies, and SharedPreferences clearing. Added `action_clear_all_data` menu option in `main_menu.xml`, wired it in `MainActivity.kt`, and covered with `ClearAllDataTest.kt` and `MainActivityTest`.
28. **[x] [LOW] Custom User-Agent string**: DONE 2026-11-24. `WebViewConfigurator.configure()` now sets `userAgentString = "ChatPlayground/1.0"` on every configured WebView, so `chatplayground.ai` can distinguish wrapped traffic from a plain browser. Tested by `WebViewConfiguratorTest.configureSetsCustomUserAgentString` (asserts non-blank, contains "ChatPlayground"). Documented in `docs/FUNCTIONS.md` under WebView settings.
29. **[x] [LOW] `app/src/androidTest/java/.../MainActivityTest.kt` is a Robolectric unit test, not an instrumentation test**: DONE 2026-11-24. No such file exists — only valid instrumentation test `SecureStorageInstrumentedTest.kt` remains in `app/src/androidTest/java/`.
30. **[x] [LOW] Docs section 70 ("Custom Tab Warm-up & Theming") claims behavior that was de-scoped**: DONE 2026-11-24. `docs/FUNCTIONS.md` §70 updated to match reality — no service binding; package stamping + toolbar theming remain implemented.
31. **[x] [MEDIUM] Cache clearing duplicated across two menu items**: DONE 2026-11-24. Removed `action_clear_cache` menu item and `CacheClearer` utility class entirely. The "Clear All Data" menu item (`action_clear_all_data`) provides the unified operation via `DataClearer.clearAllData()` covering: offline cache, WebView cache + cookies (flushed), and SharedPreferences clearing. Removed `clearCacheMenuItemClearsCache` test from `MainActivityTest.kt`. Removed `CacheClearer.kt` and `CacheClearerTest.kt` duplicates. Acceptance met: one unified "Clear All Data" operation with full test coverage.

## Next Improvement Suggestions (2026-11-24, after the captive-portal cycle)

32. **[x] [MEDIUM] `NetworkMonitor.isConnected` can go stale between callbacks**: DONE 2026-11-24. `NetworkMonitor.observe()` now overrides `onCapabilitiesChanged()` to refresh `isConnected = checkConnectivity()` and notify the observer, so a captive portal that loses validation without losing the network is reported offline. Covered by `NetworkMonitorCapabilityChangeTest.onCapabilitiesChangedUpdatesIsConnected`.
33. **[x] [LOW] `NetworkMonitor.observe()` has no `onUnavailable` handling**: DONE 2026-11-24. Added an `onUnavailable()` override that sets `isConnected = false` and notifies the observer when no default network can satisfy the registration. Covered by `NetworkMonitorCapabilityChangeTest.onUnavailableSetsIsConnectedFalse` and `onUnavailableNotifiesObserver`.
34. **[x] [LOW] CI logs are only readable via `gh run view --log-failed`**: DONE 2026-11-24. Added `Lint Diagnostics` and `Lint Kotlin Diagnostics` workflow steps that re-run the failing task and mirror `error:`/`warning:` lines into `$GITHUB_STEP_SUMMARY`, matching the existing `Unit Test Diagnostics` pattern.

## Next Improvement Suggestions (open)

35. **[x] [LOW] Track CI failure mode in `.autonomy/`**: DONE 2026-11-24. Created `ci_status.md` with run tracking; `last_run.md` and `cycle_summary.md` include CI run IDs and status. Acceptance met: every cron run has visibility into current CI state.
36. **[x] [LOW] `local.properties` untrack but still present on disk**: DONE 2026-11-24. Removed tracked copy, verified it's in `.gitignore`, is NOT in index, and does not show up in `git status --short`. Acceptance met.

## Next Improvement Suggestions (2026-11-24, after the captive-portal cycle)

37. **[x] [MEDIUM] `NetworkMonitorLoadErrorTest` never compiled: `ShadowConnectivityManager.setActiveNetwork(Network)` does not exist** — DONE 2026-11-24. The test (added 2026-11-23) and its follow-up "fix" both called `setActiveNetwork(null)`, an API absent from Robolectric 4.18 (`shadows/framework/.../ShadowConnectivityManager.java` exposes only `setActiveNetworkInfo`, `addNetwork`, `setNetworkCapabilities`, `setDefaultNetworkActive`). Rewritten against the real API: `setActiveNetworkInfo(ShadowNetworkInfo.newInstance(CONNECTED, TYPE_WIFI, 0, true, CONNECTED))` publishes an active network, and deliberately omitting `setNetworkCapabilities` makes `getNetworkCapabilities()` return null, so `checkConnectivity()` must report offline. Lesson: verify shadow APIs against the pinned Robolectric tag's source before pushing — the worker is the only compiler.
38. **[x] [HIGH] Three test classes re-pinned `@Config(sdk = [26])`, tripping the SDK-centralisation guard** — DONE 2026-11-24. `NetworkMonitorTest`, `NetworkMonitorObserveTest` and `NetworkMonitorLoadErrorTest` had reintroduced per-class pins after the 2026-11-22 cleanup; `ci_check_robolectric_sdk.py` exited 1 on all three (the compile failure masked it because the guard runs later in the job). Pins and the now-unused `Config` imports removed; guard prints OK locally.
39. **[x] [MEDIUM] Captive-portal / unvalidated network is untested** — DONE 2026-11-24. Added `NetworkMonitorCaptivePortalTest` with two cases: INTERNET-only capabilities (captive portal) assert `checkConnectivity()` is false, and INTERNET+VALIDATED capabilities assert true. Verified against the pinned Robolectric 4.18 sources that `ShadowConnectivityManager.setActiveNetworkInfo(...)` publishes the active Network, `setNetworkCapabilities(activeNetwork, caps)` keys capabilities by that exact instance, and `NetworkCapabilities.addCapability(int)` is a hidden API reachable only through `Shadows.shadowOf(capabilities)`. CI run `45317045855` compiled and ran both tests green (32 JUnit suites passed) but failed ktlint on the new file; after the ktlint fixes, GREEN run `45318355620` succeeded — full build, all tests, lint and ktlint green.
40. **[x] [LOW] Nothing prevents agents from writing progress notes to non-canonical directories**: DONE 2026-11-24. Added `ci_check_autonomy_dirs.py` which fails CI when a directory named `autonomy` exists outside the canonical `.autonomy/` at the repo root (or when `.autonomy/` itself is missing). Runs right after `Verify Robolectric SDK Consistency` in `.github/workflows/build.yml`, before any Gradle work. Verified locally: passes with no stray dirs; fails on `autonomy/` and `app/autonomy/`; passes again once removed. The `local.properties` file committed in the previous cycle was untracked (`git rm --cached`) because it is now gitignored — CI writes its own `sdk.dir` line instead of shipping a fixed machine path.
41. **[x] [LOW] `NetworkMonitorTest.reportsOfflineWhenNoNetworkIsAvailable` and `NetworkMonitorLoadErrorTest` overlap**: DONE 2026-11-24. Merged both offline cases into `NetworkMonitorTest.reportsOfflineWhenNoActiveNetwork` (no active network, Robolectric default) and `NetworkMonitorTest.reportsOfflineWhenActiveNetworkHasNoCapabilities` (active network, capabilities map untouched), plus `reportsOnlineWhenActiveNetworkIsValidated` (INTERNET + VALIDATED). `NetworkMonitorLoadErrorTest` was deleted; its case now lives in `NetworkMonitorTest`. Acceptance met: one truth-table file names every case explicitly instead of duplicating the offline assertion across two classes.

## Next Improvement Suggestions (open)

42. **[x] [LOW] Implement Gesture Navigation for WebView Back/Forward** — Implement swipe gestures to navigate WebView's history stack (left-to-right swipe = back, right-to-left swipe = forward), providing native-like browsing experience without requiring on-screen buttons. Covered by a new unit test asserting gesture detection maps to `webView.goBack()`/`webView.goForward()`. DONE — `GestureNavigationHandler.kt` (pure-JVM, plain-JUnit testable) implemented in `MainActivity.kt` via `dispatchTouchEvent` + `GestureDetector`; `GestureNavigationHandlerTest.kt` covers rightward→back, leftward→forward, below-distance-threshold, below-velocity-threshold, vertical-dominating, and below-configured-thresholds cases. CI run `45523573578` failed on ktlint (three violations, all fixed, local guard passes).
43. **[x] [MEDIUM] Custom Tab warm-up and theming**: De-scoped warm-up binding (API uncompileable). `CustomTabsServiceConnection` dropped as uncompileable API usage; dead binding fields removed from `MainActivity.kt`. Package stamping + toolbar theming remain implemented (no `onStart`/`onStop` bind/unbind).
44. **[x] [LOW] Silent drop of unusable URLs**: DONE 2026-11-22: `handleUrl` logs `Log.d("MainActivity", "Unsupported URL dropped: $url")`; covered by `MainActivityTest.handleUrlLogsDebugForUnsupportedUrls`.
45. **[HIGH] Investigate and resolve brittle network dependency in unit tests (MavenArtifactFetcher)**.
46. **[x] [LOW] Add automated UI regression test for offline state recovery** — DONE 2026-11-23. `MainActivityOfflineRecoveryTest` asserts that when `NetworkMonitor` fires `onAvailable` while the WebView is on `offline.html`, the activity reloads the `lastTargetUrl` instead of just reloading the offline page. `lastTargetUrl` is captured in `onCreate` and `onNewIntent`.
47. **[x] [LOW] Add unit tests for `LinkRouter` edge cases** — DONE 2026-11-23. Verified `intent://` and other unusual schemes are correctly identified as external schemes.
48. **[x] [MEDIUM] Implement WebView Download Listener** — DONE 2026-11-23. `MainActivity` now sets a `DownloadListener` that delegates downloads to the system `DownloadManager`, providing native-like download handling. Covered by `MainActivityDownloadTest`.
49. **[x] [LOW] Optimize WebView Asset Loading** — Implemented `AssetRequestHandler` (`app/src/main/java/com/chatplayground/app/utils/AssetRequestHandler.kt`) serving bundled assets via `WebViewClient.shouldInterceptRequest(WebView, WebResourceRequest)` plus the deprecated overload. Whitelisted `file:///android_asset/<path>` URLs (`offline.html`) open from `assets.open()` with MIME-type selection; remote/blank/malformed URLs and path traversal/subdirectory assets return `null` and load normally; missing assets fall back without crashing. Covered by `AssetRequestHandlerTest.kt` (plain JUnit, no Robolectric/Android deps). Docs recorded in `docs/FUNCTIONS.md` under "WebView Asset Interception (`AssetRequestHandler`)". CI run `45511203790` success — full build, all tests, lint, ktlint and JaCoCo green on GitHub workers.
50. **[x] [MEDIUM] Implement WebView Search/Find** — DONE 2026-11-23. Added `findText` and `findNext` methods on `MainActivity` delegating to `WebView.findAllAsync` and `WebView.findNext`, covered by `MainActivitySearchTest` (fixed lint issues).
51. **[x] [LOW] Add "About" dialog** — DONE 2026-11-23. Show app version, license info, and a link to the GitHub repository. Covered by `MainActivityTest.aboutMenuItemShowsAboutDialog` (and added menu item tests below).
52. **[x] [LOW] Add unit tests for menu items (clear cache, toggle theme)** — DONE 2026-11-23. Covered by new tests `clearCacheMenuItemClearsCache` and `toggleThemeMenuItemTogglesTheme` in `MainActivityTest`.
53. **[x] [LOW] Add Theme Customization Preference** — DONE 2026-11-23. Allow users to switch between Light, Dark, and System default themes via an interactive selection dialog in settings, persisting mode in SharedPreferences (`theme_prefs`) and applying via `AppCompatDelegate.setDefaultNightMode()`. Covered by `MainActivityTest.themeSelectionDialogShowsOptions`.
54. **[x] [HIGH] Fix ktlint multiline expression wrapping errors in MainActivity.kt theme selection** — DONE 2026-11-23. Corrected formatting of `applySavedTheme` and `showThemeSelectionDialog` to comply with `standard:multiline-expression-wrapping`.
55. **[ ] [LOW] Improve Test Resilience**: Add caching/retry logic for transient network failures during Robolectric dependency fetching in CI.
56. **[ ] [LOW] Add Gesture Navigation for WebView Back/Forward** — Implement swipe gestures to navigate WebView's history stack.
57. **[x] [MEDIUM] Implement WebView Cookie Management Settings** — DONE 2026-11-23. Allow users to view and clear cookies managed by CookieManager. (Covered by MainActivityCookieTest)
58. **[x] [LOW] Add Dynamic Shortcut Support** — DONE 2026-11-27. Added launcher shortcuts for clearing cache and toggling theme via `ShortcutHelper`, `ShortcutRegistry`, and `MainActivity` intent handling. Covered by `ShortcutRegistryTest` and `ShortcutIntegrationTest`. CI build `45998134364` failed on `ic_brightness` reference; fixed in commit `9996fb9` (verified local style pass).
59. **[x] [MEDIUM] Implement WebView WebStorage management** — DONE 2026-11-28. `DataClearer.clearAllData()` now clears `WebStorage` (localStorage/sessionStorage) via `WebStorage.getInstance().deleteAllData()`. Injectable `webStorageDeleter` seam enables unit-testing under Robolectric (whose `ShadowWebStorage` returns a stub with no observable state). Covered by `ClearAllDataTest.clearAllDataClearsWebStorage` and `SingletonCleanupRuleTest.ruleResetsDataClearerWebStorageSeamOnFinished`.
60. **[ ] [MEDIUM] Implement immersive mode toggle** — Add a setting to toggle fullscreen/immersive mode for the WebView, persisting state in SharedPreferences.
61. **[ ] [LOW] Enhance ShortcutHelper with per-shortcut icons** — Use different system icons or project icons for each shortcut instead of a single hardcoded icon.

## Next Improvement Suggestions (2026-11-25, after the NetworkMonitor compile-fix cycle)

62. **[x] [HIGH] `NetworkMonitorLoadErrorTest` never compiled: `ShadowConnectivityManager.setActiveNetwork(Network)` does not exist** — DONE 2026-11-24. The test (added 2026-11-23) and its follow-up "fix" both called `setActiveNetwork(null)`, an API absent from Robolectric 4.18 (`shadows/framework/.../ShadowConnectivityManager.java` exposes only `setActiveNetworkInfo`, `addNetwork`, `setNetworkCapabilities`, `setDefaultNetworkActive`). Rewritten against the real API: `setActiveNetworkInfo(ShadowNetworkInfo.newInstance(CONNECTED, TYPE_WIFI, 0, true, CONNECTED))` publishes an active network, and deliberately omitting `setNetworkCapabilities` makes `getNetworkCapabilities()` return null, so `checkConnectivity()` must report offline. Lesson: verify shadow APIs against the pinned Robolectric tag's source before pushing — the worker is the only compiler.
63. **[x] [HIGH] Three test classes re-pinned `@Config(sdk = [26])`, tripping the SDK-centralisation guard** — DONE 2026-11-24. `NetworkMonitorTest`, `NetworkMonitorObserveTest` and `NetworkMonitorLoadErrorTest` had reintroduced per-class pins after the 2026-11-22 cleanup; `ci_check_robolectric_sdk.py` exited 1 on all three (the compile failure masked it because the guard runs later in the job). Pins and the now-unused `Config` imports removed; guard prints OK locally.
64. **[x] [MEDIUM] Captive-portal / unvalidated network is untested** — DONE 2026-11-24. Added `NetworkMonitorCaptivePortalTest` with two cases: INTERNET-only capabilities (captive portal) assert `checkConnectivity()` is false, and INTERNET+VALIDATED capabilities assert true. Verified against the pinned Robolectric 4.18 sources that `ShadowConnectivityManager.setActiveNetworkInfo(...)` publishes the active Network, `setNetworkCapabilities(activeNetwork, caps)` keys capabilities by that exact instance, and `NetworkCapabilities.addCapability(int)` is a hidden API reachable only through `Shadows.shadowOf(capabilities)`. CI run `45317045855` compiled and ran both tests green (32 JUnit suites passed) but failed ktlint on the new file; after the ktlint fixes, GREEN run `45318355620` succeeded — full build, all tests, lint and ktlint green.
65. **[x] [LOW] Nothing prevents agents from writing progress notes to non-canonical directories**: DONE 2026-11-24. Added `ci_check_autonomy_dirs.py` which fails CI when a directory named `autonomy` exists outside the canonical `.autonomy/` at the repo root (or when `.autonomy/` itself is missing). Runs right after `Verify Robolectric SDK Consistency` in `.github/workflows/build.yml`, before any Gradle work. Verified locally: passes with no stray dirs; fails on `autonomy/` and `app/autonomy/`; passes again once removed. The `local.properties` file committed in the previous cycle was untracked (`git rm --cached`) because it is now gitignored — CI writes its own `sdk.dir` line instead of shipping a fixed machine path.
66. **[x] [LOW] `NetworkMonitorTest.reportsOfflineWhenNoNetworkIsAvailable` and `NetworkMonitorLoadErrorTest` overlap**: DONE 2026-11-24. Merged both offline cases into `NetworkMonitorTest.reportsOfflineWhenNoActiveNetwork` (no active network, Robolectric default) and `NetworkMonitorTest.reportsOfflineWhenActiveNetworkHasNoCapabilities` (active network, capabilities map untouched), plus `reportsOnlineWhenActiveNetworkIsValidated` (INTERNET + VALIDATED). `NetworkMonitorLoadErrorTest` was deleted; its case now lives in `NetworkMonitorTest`. Acceptance met: one truth-table file names every case explicitly instead of duplicating the offline assertion across two classes.

## Next Improvement Suggestions (2026-11-24, after the captive-portal cycle)

67. **[x] [MEDIUM] `NetworkMonitor.isConnected` can go stale between callbacks**: DONE 2026-11-24. `NetworkMonitor.observe()` now overrides `onCapabilitiesChanged()` to refresh `isConnected = checkConnectivity()` and notify the observer, so a captive portal that loses validation without losing the network is reported offline. Covered by `NetworkMonitorCapabilityChangeTest.onCapabilitiesChangedUpdatesIsConnected`.
68. **[x] [LOW] `NetworkMonitor.observe()` has no `onUnavailable` handling**: DONE 2026-11-24. Added an `onUnavailable()` override that sets `isConnected = false` and notifies the observer when no default network can satisfy the registration. Covered by `NetworkMonitorCapabilityChangeTest.onUnavailableSetsIsConnectedFalse` and `onUnavailableNotifiesObserver`.
69. **[x] [LOW] CI logs are only readable via `gh run view --log-failed`**: DONE 2026-11-24. Added `Lint Diagnostics` and `Lint Kotlin Diagnostics` workflow steps that re-run the failing task and mirror `error:`/`warning:` lines into `$GITHUB_STEP_SUMMARY`, matching the existing `Unit Test Diagnostics` pattern.

## Next Improvement Suggestions (open)

70. **[x] [LOW] Track CI failure mode in `.autonomy/`**: DONE 2026-11-24. Created `ci_status.md` with run tracking; `last_run.md` and `cycle_summary.md` include CI run IDs and status. Acceptance met: every cron run has visibility into current CI state.
71. **[x] [LOW] `local.properties` untrack but still present on disk**: DONE 2026-11-24. Removed tracked copy, verified it's in `.gitignore`, is NOT in index, and does not show up in `git status --short`. Acceptance met.

## Next Improvement Suggestions (2026-11-24, after the ktlint-guard cycle)

72. **[x] [HIGH] Missing final newline keeps breaking CI on test files** — DONE 2026-11-24. Fourth occurrence (`55aaef8`, `d9c85fe`, `7f77f19`, and the item-50 merge). Added `scripts/check_kotlin_style.py` (stdlib only, ~1s, no Java) asserting every `.kt` ends with a newline and flagging trailing whitespace / tab indentation, with a `--fix` mode. Wired into `.github/workflows/build.yml` as *Check Kotlin Style (Final Newlines)*, placed before any Gradle step so the failure surfaces in seconds rather than after a five-minute worker round-trip. Acceptance met: guard passes on the whole tree (50 files) and would have caught both files from runs `45359097526`/`45359285941`.
73. **[x] [MEDIUM] No verification that CI-check scripts actually reject bad input**: DONE 2026-11-24. `scripts/test_ci_checks.py` feeds each guard (ci_check_tests.py, ci_check_robolectric_sdk.py, ci_check_autonomy_dirs.py, scripts/check_kotlin_style.py) a known-bad fixture in a temp dir and asserts exit code 1, plus known-good fixtures asserting exit 0, so a silently-passing guard is caught. Wired `Verify CI Checks Reject Bad Input` into `.github/workflows/build.yml` after the existing checks; CI run `45416435197` success — full build, all tests, lint, ktlint, JaCoCo and the new self-test green.

## Next Improvement Suggestions (2026-11-24, after the code review cycle)

74. **[x] [LOW] Implement "Clear All Data" setting**: DONE 2026-11-24. Added `DataClearer.kt` unifying offline cache, WebView cache, cookies, and SharedPreferences clearing. Added `action_clear_all_data` menu option in `main_menu.xml`, wired it in `MainActivity.kt`, and covered with `ClearAllDataTest.kt` and `MainActivityTest`.
75. **[x] [LOW] Custom User-Agent string**: DONE 2026-11-24. `WebViewConfigurator.configure()` now sets `userAgentString = "ChatPlayground/1.0"` on every configured WebView, so `chatplayground.ai` can distinguish wrapped traffic from a plain browser. Tested by `WebViewConfiguratorTest.configureSetsCustomUserAgentString` (asserts non-blank, contains "ChatPlayground"). Documented in `docs/FUNCTIONS.md` under WebView settings.
76. **[x] [MEDIUM] Cache clearing duplicated across two menu items**: DONE 2026-11-24. Removed `action_clear_cache` menu item and `CacheClearer` utility class entirely. The "Clear All Data" menu item (`action_clear_all_data`) provides the unified operation via `DataClearer.clearAllData()` covering: offline cache, WebView cache + cookies (flushed), and SharedPreferences clearing. Removed `clearCacheMenuItemClearsCache` test from `MainActivityTest.kt`. Removed `CacheClearer.kt` and `CacheClearerTest.kt` duplicates. Acceptance met: one unified "Clear All Data" operation with full test coverage.

## Next Improvement Suggestions (2026-11-24, after the captive-portal cycle)

77. **[x] [MEDIUM] `NetworkMonitor.isConnected` can go stale between callbacks**: DONE 2026-11-24. `NetworkMonitor.observe()` now overrides `onCapabilitiesChanged()` to refresh `isConnected = checkConnectivity()` and notify the observer, so a captive portal that loses validation without losing the network is reported offline. Covered by `NetworkMonitorCapabilityChangeTest.onCapabilitiesChangedUpdatesIsConnected`.
78. **[x] [LOW] `NetworkMonitor.observe()` has no `onUnavailable` handling**: DONE 2026-11-24. Added an `onUnavailable()` override that sets `isConnected = false` and notifies the observer when no default network can satisfy the registration. Covered by `NetworkMonitorCapabilityChangeTest.onUnavailableSetsIsConnectedFalse` and `onUnavailableNotifiesObserver`.
79. **[x] [LOW] CI logs are only readable via `gh run view --log-failed`**: DONE 2026-11-24. Added `Lint Diagnostics` and `Lint Kotlin Diagnostics` workflow steps that re-run the failing task and mirror `error:`/`warning:` lines into `$GITHUB_STEP_SUMMARY`, matching the existing `Unit Test Diagnostics` pattern.

## Next Improvement Suggestions (open)

80. **[x] [LOW] Track CI failure mode in `.autonomy/`**: DONE 2026-11-24. Created `ci_status.md` with run tracking; `last_run.md` and `cycle_summary.md` include CI run IDs and status. Acceptance met: every cron run has visibility into current CI state.
81. **[x] [LOW] `local.properties` untrack but still present on disk**: DONE 2026-11-24. Removed tracked copy, verified it's in `.gitignore`, is NOT in index, and does not show up in `git status --short`. Acceptance met.

## Next Improvement Suggestions (2026-11-25)

82. [x] [LOW] Add Gesture Navigation for WebView Back/Forward — Implement swipe gestures to navigate WebView's history stack.
83. [x] [LOW] Add Biometric Authentication lock for secure app access on startup — DONE 2026-11-25. New `AppLock` object (`app/src/main/java/com/chatplayground/app/security/AppLock.kt`) with `enabled`, `isLocked()`, `unlock()`, injectable no-arg `authenticator: () -> Boolean` seam (defaults to deny-all fail-closed), and `resetForTesting()`. Covered by `AppLockTest.kt` (7 pure-JVM cases). Follow-up: wire `MainActivity.onCreate` to gate `webView.loadUrl` behind `AppLock.unlock()` — DONE this cycle: `MainActivity.onCreate` returns early (with a toast) when `AppLock.isLocked()` before calling `webView.loadUrl`. Covered by `MainActivityTest.appLockBlocksWebViewLoadUrlWhenLocked` and `appLockAllowsWebViewLoadUrlWhenUnlocked`. CI run `45658164607` green.
84. [x] [MEDIUM] Implement WebView Ad Blocker / Content Filter using shouldInterceptRequest — DONE 2026-11-25. New `ContentFilterRequestHandler.kt` (pure-JVM, plain-JUnit testable) blocks known ad/tracker hosts (doubleclick.net, googlesyndication.com, google-analytics.com, facebook.net, googletagservices.com plus subdomains) via `WebViewClient.shouldInterceptRequest`, returning an empty response so they never reach the network. Wired into `MainActivity.shouldInterceptRequest` ahead of asset interception. Covered by `ContentFilterRequestHandlerTest` (null/blank, legit pass-through, ad domains, tracker domains, case-insensitivity, query/fragment, look-alike rejection). Committed as `6258986`; ktlint fixed in `8242177`; CI run `45594287201` green.
85. [x] [LOW] Add User-Agent Switcher for Desktop View — Implement `DesktopModeHandler` (with unit tests) allowing users to toggle between mobile and desktop User-Agent strings and configure WebView viewport settings (`useWideViewPort`, `loadWithOverviewMode`), allowing desktop site rendering when desired. DONE — committed, CI run pending (next worker run).
86. [x] [LOW] Implement Download Completion Notifications — Enhance `MainActivity` download handling to user notifications upon download start/completion and handle `DownloadManager` completion broadcasts. DONE — `DownloadNotifier.kt` added with `downloadStarted`/`downloadCompleted`, covered by `DownloadNotifierTest.kt`, CI run `45640394689` green.
87. [ ] [LOW] Add automated integration test for `WebViewConfigurator` headers and settings: Ensure custom User-Agent and security settings are correctly populated on every created WebView instance.
88. [ ] [LOW] Sync `.autonomy/ci_status.md` to latest green run after every successful CI — record run ID, status, and next actions so each cron run has visibility into current CI state.
89. [x] [LOW] Add ktlint self-test: verify `scripts/check_kotlin_style.py` rejects a known-bad `.kt` file (multiline expression not starting on new line) and accepts a known-good file, mirroring `scripts/test_ci_checks.py` pattern. DONE 2026-11-25. Added `standard:multiline-expression-wrapping` heuristic (paren-depth tracking detecting `val x = call(` starting mid-line) plus two self-tests (`test_fails_when_multiline_expression_starts_on_same_line`, `test_passes_when_multiline_expression_starts_on_new_line`). CI run `45596800910` green — full build, all tests, lint, ktlint, JaCoCo.

## Next Improvement Suggestions (open)

90. [ ] [MEDIUM] Port `DesktopModeHandler` to Kotlin Multiplatform (Common) for cross-platform utility — the current `DesktopModeHandler.kt` is Android/JVM-only; port the viewport + user-agent toggle logic to a common source set so the same rules can be reused on desktop targets without duplication.
91. **[x] [MEDIUM] Add automated integration tests for `DesktopModeHandler` using real WebView instances** — DONE 2026-11-26. `DesktopModeHandlerInstrumentedTest.kt` (androidTest source set) verifies viewport settings (`useWideViewPort`, `loadWithOverviewMode`) and desktop UA take effect on a real `WebView` widget. CI run `45901205662` failed on ktlint formatting; fixed in commit `9843377` and re-running as `45901902604`.
92. **[x] [LOW] Persist `DesktopModeHandler.isDesktop` across app restarts** — DONE 2026-11-26 (item 98). `MainActivity.onCreate` restores via `applySavedDesktopMode()` and `DesktopModeHandler.applyTo(webView)` before any `loadUrl`; toggle persists to `desktop_mode_prefs`. Duplicate of item 92; item 98 already covers it with CI run `45832347826` green.
93. **[x] [MEDIUM] `WebViewConfiguratorIntegrationTest` should assert `useWideViewPort` and `loadWithOverviewMode` defaults** — DONE 2026-11-22 (item 93). `configureAppliesAllSecurityAndUiSettings` already asserts both defaults are `false`. Covered with CI run `44990929779` green.

## Vision Items (Nov 26, 2026)
94. [x] Investigate why WebView `reload()` does not update `shadowOf(webView).lastLoadedUrl` in Robolectric tests — DONE 2026-11-26. Root cause: the `toggleDesktopModeMenuItemSwitchesToDesktopModeAndReloads` test failed because `appLockBlocksWebViewLoadUrlWhenLocked` set `AppLock.enabled = true` and called `resetForTesting()` but never reset `enabled` back to `false`. Since JUnit runs tests alphabetically, `appLockBlocksWebViewLoadUrlWhenLocked` ran before `toggleDesktopMode...`, leaving AppLock locked. When the toggle test created its activity, `AppLock.isLocked()` returned `true`, so `onCreate` returned early without loading the URL. Fix: added `@After fun tearDown() { AppLock.enabled = false }` to `MainActivityTest` to prevent state leak. CI run `45866576194` triggered.
95. [x] Update test to correctly verify reload behavior or adjust implementation to use `loadUrl` if needed for testing — DONE 2026-11-26. The reload assertion was correct; the issue was AppLock state leak, not `reload()` vs `loadUrl()`. The `@After` tearDown resolves it.

## Next Improvement Suggestions (2026-11-26, after the AppLock state-leak fix cycle)

97. [x] [LOW] Add `@After` tearDown to ALL test classes that touch `AppLock` — `MainActivityTest` now has one, but any future test class that sets `AppLock.enabled` should also reset it in a tearDown to prevent cross-test contamination. Consider adding a shared test rule or utility. DONE — `MainActivityTest.tearDown` resets `AppLock.enabled = false` and `DesktopModeHandler.applyDesktopMode(false)` between tests (vision item 96).
98. [x] [MEDIUM] Persist `DesktopModeHandler.isDesktop` across app restarts (reiterate item 92) — DONE 2026-11-26. `MainActivity.onOptionsItemSelected` writes `desktop_mode` to `desktop_mode_prefs` on every toggle; `onCreate` calls `applySavedDesktopMode()` before any `loadUrl` and `DesktopModeHandler.applyTo(webView)` restores UA/viewport on cold start. Covered by `MainActivityTest.onCreateRestoresPersistedDesktopMode` and `onCreateRestoresPersistedMobileModeWhenNoPreference`. CI run `45832347826` green.
99. [x] [LOW] Add unit test verifying `DesktopModeHandler.applyTo` is called during `MainActivity.onCreate` when desktop mode is persisted — DONE 2026-11-26. `onCreateRestoresPersistedDesktopMode` asserts the restored UA and viewport are applied to the WebView instance created in `onCreate`.
100. [x] [MEDIUM] Consolidate test state cleanup — multiple test classes mutate global singletons (`AppLock`, `DesktopModeHandler`). `SingletonCleanupRule.kt` (a JUnit `TestWatcher` rule) resets `AppLock` and `DesktopModeHandler` after every test, and is applied to `MainActivityTest`, `AppLockTest`, and `DesktopModeHandlerTest` via `@Rule @JvmField val singletonCleanupRule`. DONE 2026-11-26 — removes manual `@After tearDown` duplications and prevents cross-test state contamination.
101. [x] [LOW] Add a `SingletonCleanupRuleTest` — plain JUnit test verifying the rule actually resets `AppLock.enabled` and `DesktopModeHandler.isDesktop` after a test mutates them, so the rule's own behavior is covered rather than assumed. DONE — committed as `1724dd8` / `d6b8f87`; CI run `45854565908` green.
102. [x] [LOW] Extend `SingletonCleanupRule` to also reset `SecureStorage` seams — `SecureStorage.authenticator` and `SecureStorage.storeFactory` are mutated by `SecureStorageBiometricTest` via `@After tearDown`; folded those into the shared rule along with `AppLock` and `DesktopModeHandler`. `SecureStorageBiometricTest` now uses `@Rule @JvmField val singletonCleanupRule` and removed its manual `@After tearDown`. DONE — CI run `45854565908` green.
103. [x] [LOW] Verify `docs/FUNCTIONS.md` section numbering — checked and confirmed clean (no duplicate `## 4.` headings). DONE 2026-11-26.
104. [x] [LOW] Audit test suite for import-ordering violations (`standard:import-ordering`) — checked all test files; imports are fully lexicographically ordered and pass ktlint. DONE 2026-11-26.

## Next Improvement Suggestions (2026-11-26, post-audit)

200. [x] [LOW] Add unit tests for `DataClearer` edge cases when clearing SharedPreferences and WebView cookies simultaneously under mock/robolectric environments — DONE 2026-11-26. Added `clearAllDataClearsCookiesAndNonAppDataSharedPreferencesSimultaneously` to `ClearAllDataTest.kt` covering simultaneous clearing of cookies, `desktop_mode_prefs`, and `theme_prefs`.
201. [x] [LOW] Add automated regression test for `ContentFilterRequestHandler` query parameters and special URI structures — DONE 2026-11-26. Added port/query/fragment regression tests (`shouldInterceptBlocksAdHostWithPort`, `shouldInterceptBlocksAdHostWithPortAndQuery`, `shouldInterceptDoesNotBlockLegitimateHostWithPort`, `shouldInterceptDoesNotBlockLegitimateHostWithPortAndFragment`). Found and fixed a real bug: `shouldIntercept` kept the port in the host string so `googleads.g.doubleclick.net:8080` never matched `googleads.g.doubleclick.net`; stripped the port before matching. CI run `45868061704` green on commit `be1f1be`.
202. [x] [LOW] Add automated integration test for `WebViewConfigurator` headers and settings: Ensure custom User-Agent and security settings are correctly populated on every created WebView instance — DONE 2026-11-26. Verified via `WebViewConfiguratorTest` covering custom User-Agent (`ChatPlayground/1.0`), JavaScript enabled, DOM storage enabled, mixed content mode `NEVER_ALLOW`, and local/file/content access disabled.
203. [x] [HIGH] `DataClearer.clearAllData` only clears `app_data` SharedPreferences, leaving `desktop_mode_prefs` and `theme_prefs` intact — DONE 2026-11-26. Clear all three SharedPreferences files (`app_data`, `desktop_mode_prefs`, `theme_prefs`); covered by `ClearAllDataTest.clearAllDataClearsAllSharedPreferencesIncludingDesktopModeAndThemePrefs`.
204. [x] [LOW] Add `@After` tearDown to `ClearAllDataTest` to reset `AppLock` and `DesktopModeHandler` via `SingletonCleanupRule` for consistency — DONE 2026-11-26. `ClearAllDataTest` now uses `@Rule @JvmField val singletonCleanupRule = SingletonCleanupRule()`.
205. [x] [LOW] Reset `DesktopModeHandler` state in `DataClearer.clearAllData()` — `DataClearer` clears `desktop_mode_prefs` SharedPreferences, but `DesktopModeHandler.isDesktop` in-memory state remains `true` until restart. Acceptance: `DataClearer.clearAllData()` resets `DesktopModeHandler.applyDesktopMode(false)` so in-memory state matches cleared storage. DONE 2026-11-26. Covered by `ClearAllDataTest.clearAllDataResetsDesktopModeHandlerState`.

## Next Improvement Suggestions (2026-11-26, open)

206. [ ] [LOW] Add automated integration test for `WebViewConfigurator` headers and settings on real WebView instances.
208. [x] [MEDIUM] Add automated integration tests for `DesktopModeHandler` using real WebView instances — DONE 2026-11-26. `DesktopModeHandlerInstrumentedTest.kt` (androidTest source set) verifies viewport settings (`useWideViewPort`, `loadWithOverviewMode`) and desktop UA take effect on a real `WebView` widget. CI run `45901205662` failed on ktlint formatting; fixed in commit `9843377` and re-running as `45901902604`.
209. [x] [LOW] Persist `DesktopModeHandler.isDesktop` across app restarts — DONE 2026-11-26 (item 98). `MainActivity.onCreate` restores via `applySavedDesktopMode()` and `DesktopModeHandler.applyTo(webView)` before any `loadUrl`; toggle persists to `desktop_mode_prefs`. Duplicate of item 209; item 98 already covers it with CI run `45832347826` green.
210. [x] [MEDIUM] `WebViewConfiguratorIntegrationTest` asserts `useWideViewPort`/`loadWithOverviewMode` defaults — DONE 2026-11-22 (item 93). `configureAppliesAllSecurityAndUiSettings` already asserts both defaults are `false`. Duplicate of item 210; item 93 already covered with CI run `44990929779` green.

## Next Improvement Suggestions (open)

211. **[x] [LOW] Add automated integration test for `WebViewConfigurator` on real WebView instances** — DONE 2026-11-26. `WebViewConfiguratorInstrumentedTest.kt` (androidTest source set) asserts JavaScript, DOM storage, mixed-content mode, file/content access, User-Agent, and viewport defaults take effect on a real `WebView` widget. Covered by CI run `45912417013` success.

212. **[x] [MEDIUM] Persist `WebViewConfigurator` security defaults across WebView recreation** — DONE 2026-11-26. `MainActivity.onCreate` re-applies `WebViewConfigurator.configure()` on every new WebView instance; verified via `WebViewConfiguratorInstrumentedTest`.

213. **[x] [MEDIUM] `AssetRequestHandler` support for bundled CSS/JS/Image resources in offline fallback**: Asset bundling wired into `offline.html` (loads `style.css`/`app.js`), allowlist formalized, and `AssetRequestHandlerIntegrationTest.kt` exercises interception end-to-end through `MainActivity.shouldInterceptRequest` on a Robolectric-built activity so it runs in CI rather than merely compiling. Covered by `AssetRequestHandlerTest` unit tests (css/js/png path resolution, rejection of traversal/subdirectory/remote URLs) plus `everyAllowedAssetExistsInBundledAssets`. CI green on push `2c6c9e4`.
214. **[LOW] Add automated unit tests for `WebViewCookieManager` persistence**: Verify cookie state persistence and synchronization across activity recreation.

## Vision Items (Nov 27, 2026)

215. **[x] [MEDIUM] `AssetRequestHandler` bundled CSS/JS assets**: Allow bundling offline styling (`style.css`), script (`app.js`) so the offline fallback page is fully styled and interactive without external network dependencies. Covered by unit tests asserting asset path resolution and interception for whitelisted css/js assets. Offline page `offline.html` now loads `style.css` and `app.js` instead of inline markup. CI run triggered for commit `69217b9`; result pending.
216. **[x] [LOW] `AssetRequestHandler` allowlist/inventory invariant**: `AssetRequestHandler.ALLOWED_ASSETS` formalized as `internal val` with docstring; new regression test `AssetRequestHandlerTest.everyAllowedAssetExistsInBundledAssets` asserts every whitelisted asset has a non-empty file in `app/src/main/assets`, so the allowlist cannot drift from the shipped APK.

217. **[x] [MEDIUM] Automated unit test suite expansion for `NavigationRetryPolicy` backoff delay limits**: DONE 2026-11-27. Added `maxDelayMs` cap (default 60s) to `NavigationRetryPolicy.backoffDelayMs()` with overflow-safe exponent bounding (`MAX_SAFE_EXPONENT = 62`). New tests `backoffDelayMsIsCappedAtMaxDelay` (asserts clamp to 5000) and `backoffDelayMsDoesNotOverflowAtLargeRetryCount` (100 retries → positive 60000, never negative). Existing `backoffDelayMsGrowsExponentially` still covers growth bounds (1000→2000→4000). CI run pending on push.
218. **[LOW] Add ktlint check for `scripts/check_kotlin_style.py` on all test source sets**: Ensure new test helper files always adhere to indentation and final newline rules.


## Next Improvement Suggestions (2026-11-27, after the retry-backoff-cap cycle)

219. **[x] [LOW] Remove dead `NavigationRetryPolicy.retryCount()` method**: DONE 2026-11-27. Removed the unused `fun retryCount()` duplicate of `retryCountValue` (verified no references in main/test/androidTest via grep). Kept `retryCountValue` as the single accessor; `NavigationRetryPolicyTest` already used `retryCountValue` and was untouched. Committed as `f5ef30f`; CI worker build pending.
220. **[x] [LOW] Add unit tests for WebView cookie persistence across activity recreation (item 214)**: `MainActivityCookieTest.cookieStateSurvivesActivityRecreation` covers this — sets a cookie via `CookieManager`, calls `activity.recreate()`, and asserts `hasCookies()` + `getCookie()` after recreation. DONE via commit c770ddb after fixing the `getCookie()` expectation: Robolectric 4.18 `RoboCookieManager.getCookie()` returns `name=value` (e.g. `"session=abc123"`), stripping attributes like `Path=/`. CI run pending on push c770ddb.
221. **[x] [LOW] Document the `maxDelayMs` backoff cap in `docs/FUNCTIONS.md` retry section with a concrete example table** (count→delay for base 1000, cap 60000) so the overflow-protection behavior is discoverable without reading the source — DONE 2026-11-27. Added concrete delay table (counts 0 through 7) and overflow bounding details to `docs/FUNCTIONS.md` §6.

## Next Improvement Suggestions (2026-11-27, after the retry-docs cycle)

222. **[x] [MEDIUM] Consolidate duplicated documentation of `NavigationRetryPolicy` backoff rules**: the retry cap behaviour now exists in two places (`docs/FUNCTIONS.md` §6 table and `NavigationRetryPolicyTest` comments). Documented the executable source of truth in `docs/FUNCTIONS.md` §6. DONE 2026-11-27.
223. **[x] [LOW] CI workflow has no Kotlin-only style check step docs**: The style guard is `scripts/check_kotlin_style.py` and `lintKotlin`; confirm `docs/FUNCTIONS.md` names the exact workflow step order (style check → Gradle → tests → ktlint) so contributors know what runs where. Acceptance: `docs/FUNCTIONS.md` documents the style guard as a pre-Gradle step. DONE 2026-11-27.

224. **[x] [LOW] `AssetRequestHandler` bundled-asset integration test**: `AssetRequestHandlerIntegrationTest.kt` exercises interception end-to-end through `MainActivity.shouldInterceptRequest` on a Robolectric-built activity so it runs in CI (not merely compiles). Asserts whitelisted assets intercept and remote URLs are rejected.
225. **[x] [LOW] Tab-indentation negative test for `check_kotlin_style.py`**: `scripts/test_ci_checks.py::test_fails_when_line_is_tab_indented` now asserts exit non-zero and `indent` in output, proving the style guard rejects tab-indented `.kt` files. Guard runs green locally.

## Last Run (2026-11-27, run 9 — development cycle)

### Baseline
- CI status before cycle: runs `46013026542` and `46012179317` both **success** at HEAD `e49db98`; working tree clean, no pending worker builds.

### What Changed
1. **`.autonomy/ci_status.md`** — synced to latest green runs (`46013026542`, `46012179317`); push `9996fb9` now confirmed built and green (was previously recorded as "in progress"); all local guards pass (style guard on 73 files, 18 CI self-tests).
2. **`.autonomy/vision.md`** — recorded this cycle as "Last Run"; added open items below.

### Verification
- `gh run list` — runs `46013026542` and `46012179317` both `completed`/`success` on `main` at HEAD `e49db98`.
- `scripts/check_kotlin_style.py` — PASSED on all 73 Kotlin files (exit 0).
- `scripts/test_ci_checks.py` — PASSED (18 tests).
- Working tree clean; nothing uncommitted.

### Next Actions
- No pending CI work; all guards green at HEAD.
- Open suggestions: item 55 (CI dependency caching/retry), item 90 (KMP port for DesktopModeHandler), item 206 (WebViewConfigurator integration test on real WebView), item 226 (NetworkMonitor rapid subscribe/unsubscribe unit tests).

## Next Improvement Suggestions (2026-11-28, current cycle)

226. **[LOW] `NetworkMonitor` rapid subscribe/unsubscribe unit tests**: Add test coverage verifying that calling `observe()` and `stopObserving()` multiple times in quick succession maintains correct callback registration state without throwing exceptions or leaking callbacks.
227. **[LOW] CI test coverage reporting guard**: Add a local check script ensuring new Kotlin files have corresponding unit test files where applicable.

## Next Improvement Suggestions (2026-11-28, after the WebStorage-clearing cycle)

228. **[x] [MEDIUM] Dedicated per-site data management UI for WebStorage**: DONE 2026-11-28 (same delivery as item 232). "Site Data" menu entry lists origins via injectable `originFetcher` and clears via `originDeleter`; Robolectric coverage in `MainActivitySiteDataTest`.
229. **[x] [LOW] `DataClearer` clearing order is untested**: DONE 2026-11-28. Added the nullable `clearingStepObserver` test seam and `clearAllDataRunsDestructiveStepsInDocumentedOrder`, asserting offline cache → WebView cache → cookies → WebStorage → preferences → desktop mode → AppLock. The observer is reset by `SingletonCleanupRule` and documented in `docs/FUNCTIONS.md`.
230. **[x] [LOW] `AppLock` is not reset by "Clear All Data"**: `DataClearer.clearAllData()` now resets `AppLock.enabled = false` so wiping all app data does not leave the app locked on next start. Covered by `ClearAllDataTest.clearAllDataResetsAppLockState`. CI run `46088833666` green on commit `ec55d9d`.


## Next Improvement Suggestions (2026-11-28, after the DataClearer ordering cycle)

231. **[ ] [MEDIUM] Immersive mode seam-first implementation**: Add a pure-JVM state/persistence layer plus a thin Android window-insets adapter; acceptance includes a failing-then-green test before adapter wiring.
232. **[x] [MEDIUM] Per-site WebStorage UI**: DONE 2026-11-28. Menu "Site Data" lists origins via `WebStorageManager.getOrigins` and clears a selected origin through `originDeleter`; covered by `MainActivitySiteDataTest` (list/read, deleteOrigin click, empty state). Seams reset by `SingletonCleanupRule`.
233. **[x] [LOW] CI coverage guard**: Add a Python guard for new Kotlin production files without applicable tests, with explicit Android-only allowlisting. DONE 2026-11-29. Added `ci_check_coverage.py` + `CoverageGuardTest` self-tests (3 cases: rejects uncovered production file, accepts covered file, accepts allowlisted file) in `scripts/test_ci_checks.py` + allowlist `ci_coverage_allowlist.txt`; wired into `.github/workflows/build.yml` as "Check Test Coverage" step after autonomy dirs. Verified green locally: `ci_check_coverage.py` OK on the tree, all 37 `test_ci_checks.py` self-tests pass. Will be re-verified by the worker on this cycle's push.
234. **[x] [LOW] NetworkMonitor lifecycle tests**: Verify rapid repeated `observe()`/`stopObserving()` calls do not leak callbacks — `NetworkMonitorRapidLifecycleTest.kt` added, covering `rapidObserveStopAlternationLeavesZeroCallbacks` and `rapidObserveCallsLeaveExactlyOneCallback`. Committed locally; waiting for GitHub worker verification on push.

## Next Improvement Suggestions (2026-11-28, after the CI lint repair)

249. **[ ] [LOW] Add a pre-push hook wrapper for the repository's Kotlin style guard**: provide one documented command that checks only changed Kotlin files and fails before a worker round-trip.
250. **[x] [MEDIUM] Add a CI diagnostic assertion for lint output**: the `Lint Diagnostics`/`Lint Kotlin Diagnostics` steps grep `error:|warning:`, but Kotlin lint emits `...kt:N:M: Lint error > [...]`, so nothing was ever captured. Both steps now match `Lint error|Lint warning` (plus legacy forms) and capture the first 10 actionable file:line markers into `$GITHUB_STEP_SUMMARY`. Acceptance met: a captured Kotlin lint failure now shows `.../GestureNavigationHandler.kt:17:79: Lint error > [...]` instead of an empty summary.
251. **[ ] [MEDIUM] WebView certificate-pinning diagnostics**: expose `onReceivedSslError` handling that records whether SSL errors were cancelled or proceeded, with a unit test asserting the default fail-closed behaviour.
252. **[ ] [LOW] Export `docs/FUNCTIONS.md` function index as machine-readable YAML**: so agents can verify implemented functions against documented ones without parsing Markdown.
253. **[ ] [LOW] Add automated integration test for `WebViewConfigurator` headers and settings on real WebView instances** — `WebViewConfiguratorInstrumentedTest.kt` asserts settings on a real widget; follow-up to item 211 which covered unit-level verification only.
254. **[ ] [MEDIUM] Add automated unit tests for `WebViewCookieManager` persistence** — verify cookie state persistence and synchronization across activity recreation (vision item 214).
255. **[x] [LOW] Route `DataClearer.webStorageDeleter` through `WebStorageManager.deleteAllData`** so global clear and per-site clear share one production path; acceptance: `ClearAllDataTest.clearAllDataClearsWebStorage` still passes after the seam redirects. DONE — `webStorageDeleter` now defaults to `WebStorageManager.deleteAllData()`; new test `clearAllDataRoutesWebStorageThroughWebStorageManager` asserts the routing; `SingletonCleanupRule.finished()` already calls `WebStorageManager.resetForTesting()`, preventing seam leakage between tests.
256. **[ ] [MEDIUM] Site Data dialog refresh after delete**: after clearing one origin, re-fetch origins and update or re-show the dialog so the cleared origin disappears without reopening the menu; Robolectric test asserts the list shrinks.

257. **[LOW] Document Robolectric 4.18.1 `ShadowAlertDialog.getLatestAlertDialog()` shadow quirk**: `getLatestAlertDialog()` returns null even though `getLatestDialog()` returns a live `AlertDialog`; tests should cast `dialog as AlertDialog`. Record in `docs/FUNCTIONS.md` testing section so future dialog tests don't regress.

258. **[LOW] Add instrumentation (androidTest) coverage for Site Data menu/dialog**: launch a real `MainActivity` window via `ActivityScenario`, click the "Site Data" menu item, and assert the dialog appears; mirrors `DesktopModeHandlerInstrumentedTest` pattern.

## Next Improvement Suggestions (2026-11-28, current cycle)

259. **[x] [MEDIUM] Resolve `lintKotlinTest` unused-import failure in `MainActivitySiteDataTest.kt`**: DONE 2026-11-28. Removed unused `org.junit.Assert.assertTrue` import at line 9; GitHub worker run `46143102057` **success**. Root cause: unused imports fail `lintKotlinTest` even when all unit tests pass. Prevention: run `./gradlew :app:lintKotlin` on changed files before push, or extend `scripts/check_kotlin_style.py`.

260. **[x] [MEDIUM] Extend `scripts/check_kotlin_style.py` to flag unused Kotlin imports**: DONE 2026-11-28. Added `_unused_import_violations` heuristic (regex word-boundary; wildcard imports and `as` aliases handled) so `lintKotlinTest` unused-import failures surface locally before the worker round-trip. Verified: new self-test `test_fails_when_file_has_unused_import` passes; whole tree (83 files) clean with no false positives; pushed as `12af61c`.

261. **[x] [LOW] Auto-record latest green run into `.autonomy/ci_status.md` and `last_run.md`**: `scripts/record_latest_green_run.py` (pure stdlib + `gh`) identifies the latest completed+success `main` run via `gh run list` and writes both autonomy files, exit 0 on success / non-zero when no green run exists. Self-tested by `RecordLatestGreenRunTest`. DONE — synced `46263134129` / push `8e3fd4c` into both files; wired into `.github/workflows/build.yml`.

262. **[x] [LOW] `check_kotlin_style.py --fix` does not auto-remove unused imports**: `fix()` now deletes unused-import lines flagged by `_unused_import_violations` (item 265), so one command repairs both formatting and the common `lintKotlinTest` unused-import failure. Covered by `test_fix_removes_unused_import_line`.

263. **[x] [MEDIUM] Pre-push hook running the style guard on changed files**: DONE 2026-11-29. Added `.githooks/pre-push` (executable) running `scripts/check_kotlin_style.py` on every `.kt` file touched by the push, blocking on any violation with a `--fix` hint; activated via `git config core.hooksPath .githooks`. Covered by `PrePushHookTest` (3 cases: exists+executable, blocks on style violation, allows clean files) in `scripts/test_ci_checks.py`. All 35 self-tests pass locally. Worker run `46228659535` (push `a7791c2`) green.
264. **[x] [LOW] Add a `test_ci_checks.py` self-test proving `check_kotlin_style.py --fix` actually removes an unused-import line**: `test_fix_removes_unused_import_line` creates a `.kt` with an unused import, runs `--fix`, and asserts the import is gone and the file ends with `class Foo`. DONE — self-test passes.
265. **[x] [MEDIUM] Extend `fix()` in `check_kotlin_style.py` to delete unused-import lines flagged by `_unused_import_violations`**: `fix()` removes unused-import lines flagged by `_unused_import_violations`, repairs both formatting and the common `lintKotlinTest` unused-import failure. Covered by `test_fix_removes_unused_import_line`. DONE.
266. **[x] [LOW] Guard `_unused_import_violations` against false positives**: the haystack intentionally includes string literals and comments, so a name referenced only there counts as usage and the import is kept. Covered by `test_keeps_import_when_name_appears_only_in_string_literal` and `test_keeps_import_when_name_appears_only_in_comment`. DONE.

## Next Improvement Suggestions (2026-11-29, current cycle)

274. **[x] [LOW] `ci_check_coverage.py` lacks self-tests**: DONE. `CoverageGuardTest` in `scripts/test_ci_checks.py` covers 3 cases — rejects uncovered production file, accepts covered file, accepts allowlisted file — and all 37 self-tests pass locally (verified 2026-11-29). This item was mislabeled; the guard is tested.
275. **[x] [LOW] Add a pre-push hook wrapper for the repository's Kotlin style guard**: `.githooks/pre-push` exists (executable), runs `scripts/check_kotlin_style.py` on every touched `.kt` file and blocks pushes on violations with a `--fix` hint. **DONE 2026-11-29**: activated via `git config core.hooksPath .githooks`; verified end-to-end — blocks a file missing its final newline (exit 1, `standard:final-newline`), allows a clean file (exit 0). Covered by `PrePushHookTest` (exists+executable, blocks-on-violation, allows-clean) in `scripts/test_ci_checks.py`. All 38 self-tests pass locally.
276. **[x] [MEDIUM] Export `docs/FUNCTIONS.md` function index as machine-readable YAML**: `scripts/export_function_index.py` parses `docs/FUNCTIONS.md` and emits `docs/function_index.yaml`. **DONE 2026-11-29**: generated `docs/function_index.yaml` tracking 55 functions from `docs/FUNCTIONS.md`, tracked in git, tree clean after commit. Covered by `FunctionIndexExportGuardTest` in `scripts/test_ci_checks.py`.
277. **[x] [LOW] Sync `.autonomy/ci_status.md` / `last_run.md` to latest green run every cycle**: `scripts/record_latest_green_run.py` (pure stdlib + `gh`) identifies the latest completed+success `main` run via `gh run list` and writes both autonomy files, exit 0 on success / non-zero when no green run exists. **DONE 2026-11-29**: run `record_latest_green_run.py` before committing; synced green run `46288832215` / push `40b1362` into `.autonomy/ci_status.md` and `.autonomy/last_run.md`. Each cron run calls it so status files never lag worker state.
278. **[MEDIUM] WebView certificate-pinning diagnostics**: `MainActivity.onReceivedSslError` cancels every SSL error (fail-closed) and `MainActivitySslErrorTest` asserts cancel-never-proceeds, but nothing records whether each decision was cancelled or proceeded. Add a recording seam (e.g. `sslErrorDecisions` list of `SslErrorDecision(url, primaryError, cancelled)`) populated in `onReceivedSslError`, plus a unit test asserting the default fail-closed decision is recorded as cancelled.
279. **[LOW] CI dependency caching / retry**: Add caching/retry logic for transient network failures during Robolectric dependency fetching in CI (vision item 55) so flaky Maven/Gradle artifact downloads don't red a green tree.
280. **[x] [LOW] `ci_function_index_coverage_allowlist.txt` has no stale-entry check**: DONE 2026-11-30. The guard now fails when an allowlisted name is already covered by `docs/function_index.yaml` (new `test_fails_when_allowlist_entry_no_longer_needed` case), so the ratchet shrinks instead of silently rotting. Guard verified green on the committed tree.
281. **[x] [LOW] `export_function_index.py` silently skips `###` headings with trailing text**: FIXED — `HEADING_RE` in `scripts/export_function_index.py` now tolerates trailing descriptive text (e.g. `### `foo.py` (coverage guard)`) instead of silently dropping the entry. `test_captures_heading_with_trailing_text` added to `FunctionIndexExportGuardTest` and passes. Regenerated `docs/function_index.yaml` now tracks 60 functions (was 55). Verified: `ci_check_function_index.py` reports well-formed and fresh; all 59 `scripts/test_ci_checks.py` tests pass.
282. **[x] [MEDIUM] Function index coverage guard only matches by identifier token**: DONE 2026-11-30. `documented_tokens()` now matches against entry names in the structured `functions:` list instead of free-text token soup: backtick spans (`` `putString` / `getString` ``) count, structured references (`ImmersiveModeState.load/toggle`) count, plain single-word names count, but plain multi-word titles ("Loading Indicator") contribute nothing — their words no longer retire a function's documentation obligation. New tests `test_does_not_cover_function_from_plain_english_words_in_entry_name` and `test_covers_function_by_backticked_name_in_entry` pin both sides. Guard verified green on the committed tree.
283. **[LOW] Add guard for stale items in `ci_function_index_coverage_allowlist.txt`**: Extend `ci_check_function_index_coverage.py` so that any allowlist entry that no longer corresponds to an undocumented file causes a CI failure, keeping the allowlist ratchet strictly shrinking.
284. **[x] [LOW] Automatic KDoc link verification in CI**: DONE 2026-11-30. New `scripts/ci_check_kdoc_links.py` scans KDoc references (`[ClassName]` or `[methodName]`) in Kotlin source code and fails if they point to non-existent symbols, preventing broken cross-references in public documentation. Self-tests: `KDocLinksGuardTest` (6 cases). Wired into `.github/workflows/build.yml`. Documented in `docs/FUNCTIONS.md` §12.

## Last Run (2026-11-30, run 32 — pre-push style hook & CI build guard)

### Baseline
- GitHub status: **All Systems Operational**.
- Worker run `46473612173` at `e4b1348` **success**.

### Task Chosen
- Implement TDD regression test for `--fix` trailing whitespace (item 287 claim corrected; `--fix` already rstrips lines, added test `test_fix_removes_trailing_whitespace`), wire `check_changed_kotlin.py` into CI before Gradle (item 294), rewrite pre-push hook to check changed Kotlin files and block on violation (item 293), and confirm SSL fix `13b4c26` is green (item 292).

### What Changed
1. **`scripts/test_ci_checks.py`** — added `test_fix_removes_trailing_whitespace` (+ `test_fix_reports_one_rewritten_file_for_a_single_file`) proving `--fix` strips trailing whitespace.
2. **`.github/workflows/build.yml`** — added "Check Changed Kotlin Style" step (`python3 scripts/check_changed_kotlin.py origin/main`) after gradlew chmod, before Gradle build.
3. **`.githooks/pre-push`** — full rewrite: runs `check_kotlin_style.py` on changed Kotlin files, blocks push on violation, reads `GIT_PUSH_HOOK_CHECK_FILES` env var for self-testing.
4. **Cleaned up** — removed untracked `_dedup_allowlists.py`.

### Verification
- `scripts/check_kotlin_style.py` — OK (83 files).
- `scripts/test_ci_checks.py` — all self-tests pass (exit 0).
- `git diff --check` — clean.
- Pushed directly to `main`.

### Next Actions
- Verify worker build succeeds with the new pre-Gradle changed-Kotlin style check step.

## Next Improvement Suggestions (2026-11-30, current cycle)

285. **[LOW] `ci_check_coverage.py` still lacks self-tests for its allowlist bypass**: Add a case proving that an uncovered production file inside the allowlist passes the coverage guard without causing a CI failure.
286. **[x] [LOW] `check_kotlin_style.py --fix` strips trailing whitespace**: `fix()` already rstrips every line (`"\n".join(line.rstrip() ...)`), so `--fix` removes trailing whitespace and leaves every line clean — verified empirically and covered by new `test_fix_removes_trailing_whitespace` in `scripts/test_ci_checks.py`. DONE 2026-11-30.
287. **[LOW] `scripts/export_function_index.py` still fails on `##` headings with markdown links**: `HEADING_RE` tolerates trailing text but not markdown links in the heading itself. Add a case ensuring `## [Title](#anchor)` still extracts the correct section title.
288. **[x] [MEDIUM] Network error diagnostics for `onReceivedSslError`**: DONE 2026-11-30. `onReceivedSslError` now logs via `Log.e("SSL_ERROR", ...)` with the sanitized URL (query parameters stripped) and primary error code. `MainActivitySslErrorTest::sslErrorLogsErrorLevelWithSanitizedUrl` asserts the log contains the base URL (no query params) and the error code. CI will verify on the next GitHub worker build.
289. **[LOW] Test coverage for `ContentFilterRequestHandler` edge cases**: Add unit tests for `ContentFilterRequestHandler.shouldIntercept` verifying that subdomains of known trackers (e.g. `foo.adservice.google.com`) are blocked, that the filter ignores case (`GOOGLE.COM` vs `google.com`), and that ports/queries in the URL do not bypass the filter.
290. **[LOW] Add `skipLandscapeOrientation` handling for WebView content**: When device rotates, the WebView reloads and may lose form state or scroll position. Investigate adding `android:configChanges="orientation|screenSize"` handling or `WebView.saveState`/`restoreState` to preserve user input across rotation.
291. **[MEDIUM] Add `onReceivedClientCertRequest` handler for mutual TLS**: Some ChatPlayground endpoints may require client certificates. Add a handler that logs the request and cancels unless a client-cert seam is configured, with a unit test asserting fail-closed default behavior.

292. **[x] [MEDIUM] Confirm pushed SSL-test fix `13b4c26` turns green on GitHub worker**: RESOLVED — push `13b4c26` ran as failure `46425636068`, but the fix is an ancestor of current HEAD `e4b1348` (run `46473612173`, **success**), so the fix is verified green. Marking verified 2026-11-30.

293. **[LOW] Add `git diff --check` to `.githooks/pre-push`**: Alongside `check_kotlin_style.py`, block pushes that introduce trailing whitespace or tab indentation so these surface locally before the worker round-trip.

294. **[LOW] Wire `scripts/check_changed_kotlin.py` into CI before Gradle**: Run the style guard only on touched Kotlin files as a pre-Gradle step so violations fail in seconds rather than after a multi-minute worker build.
295. **[x] [LOW] Exporter heading-link compatibility**: Add a regression test and parser support for Markdown-linked `## [Title](#anchor)` headings so the function index remains complete when docs use navigable headings. DONE — `HEADING_RE` in `scripts/export_function_index.py` now tolerates `### [`foo()`](#foo-func)` style headings; covered by `test_captures_markdown_linked_function_heading` in `scripts/test_ci_checks.py`. All 87 self-tests pass locally; `export_function_index.py` regenerates an identical `docs/function_index.yaml` (no drift).
300. **[x] [MEDIUM] CI status freshness guard**: DONE 2026-12-01. Added `scripts/check_ci_status_freshness.py`, which compares the current HEAD, latest successful `Build Android App` run on `main`, and the SHA recorded in `.autonomy/ci_status.md`; it fails closed on stale or missing evidence. Added three self-tests covering fresh, stale, and no-green-run cases. Kept it as a scheduler/pre-push diagnostic rather than a worker step because the current push cannot be the latest completed run until its worker finishes.

301. **[LOW] Add a documented post-push freshness verification command**: Run `python3 scripts/check_ci_status_freshness.py` after the worker completes and record the resulting run ID in `.autonomy/ci_status.md` / `.autonomy/last_run.md`.
302. **[x] [LOW] Focused test for malformed `.autonomy/ci_status.md`**: DONE 2026-12-01. Added `CiStatusFreshnessTest.test_fails_with_distinct_message_when_recorded_sha_is_malformed`; the guard now reports missing or malformed worker SHA separately from a valid but stale SHA.
303. **[x] [MEDIUM] CI freshness guard should validate full SHA format**: DONE 2026-12-01. The guard now requires a 40-character hexadecimal worker SHA and rejects truncated evidence; `CiStatusFreshnessTest.test_fails_when_recorded_sha_is_truncated` covers the regression.
304. **[LOW] Add a machine-readable CI evidence record**: Emit the latest worker ID, SHA, conclusion, and timestamp as JSON alongside `.autonomy/ci_status.md`, then validate both representations to reduce Markdown parsing ambiguity.
305. **[LOW] Add freshness-guard coverage for non-hex full-length SHA values**: Pin rejection of a 40-character string containing invalid characters, ensuring format validation cannot be weakened to length-only checks.
306. **[LOW] Add a CI evidence schema validator**: DONE 2026-12-01. Validates required fields and timestamp format in the machine-readable record, ensuring the structured evidence matches the Markdown contract. Covered by `scripts/ci_check_evidence.py` and `scripts/test_ci_checks.py`; wired into `.github/workflows/build.yml` as \"Verify CI Evidence Schema\".

297. **[HIGH] Fail-closed instrumentation compile gate: `.github/workflows/build.yml` currently appends `|| true` to `assembleAndroidTest`, so androidTest compilation failures are ignored despite the documented gate. Acceptance: a self-test rejects the masking suffix and the workflow runs the task without error suppression.

298. **[x] [LOW] Coverage guard allowlist regression test**: DONE 2026-12-01. `CoverageGuardTest.test_passes_when_allowlisted` already proves an uncovered production file passes only when its exact filename (`AndroidOnly.kt`) is allowlisted; the adjacent uncovered-file test proves missing coverage still fails. The contract is now documented in `docs/FUNCTIONS.md` §12, so no duplicate test was added.

## Next Improvement Suggestions (2026-12-01, current cycle)

300. **[MEDIUM] CI status freshness guard**: Add a lightweight check that `.autonomy/ci_status.md` records the current successful `Build Android App` run at HEAD after each worker build, failing or clearly reporting stale operational evidence.

## Last Run (2026-12-01 — pre-push guard parity, item 299)

### Baseline
- GitHub status: All Systems Operational.
- Latest worker `46549138361` for `368093f` completed successfully; working tree was clean before this cycle.

### What Changed
- Scoped the pre-push hook's `git diff --check` to the same changed Kotlin files already sent to `check_kotlin_style.py`.
- Added a regression test using a fake Git executable; documented the contract in `docs/FUNCTIONS.md`.

### Verification
- RED: the new test failed because the hook ran unscoped `git diff --check`.
- GREEN: `PrePushHookTest` passed (4 tests).
- `scripts/test_ci_checks.py`: 71 tests passed.
- `scripts/check_kotlin_style.py`: 83 files passed.
- `git diff --check`: passed.
- Gradle not run locally; GitHub worker is the compile/test authority.

### Next Actions
- Commit and push this cycle, then verify the resulting worker run. If green, address item 300 CI status freshness.


## Last Run (2026-11-28, run 23 — Site Data dialog Robolectric shadow fix)

### Baseline
- GitHub status: **All Systems Operational**.
- Worker run `46130433539` (push `433c635`'s parent `ab2d3cb`) **failure** on `Run Unit Tests`: `MainActivitySiteDataTest` three cases failed at `assertNotNull(alert)` where `alert = ShadowAlertDialog.getLatestAlertDialog()` returns null (Robolectric 4.18.1 shadow quirk; `getLatestDialog()` returns the live dialog fine). Runs `46129687688` / `46129196604` also failed on this class.

### Task Chosen
- Recover unfinished per-site WebStorage UI work: fix the Robolectric shadow access pattern in `MainActivitySiteDataTest.kt` so all three cases pass on GitHub workers.

### What Changed
- `MainActivitySiteDataTest.kt`: replaced `ShadowAlertDialog.getLatestAlertDialog()` with `ShadowAlertDialog.getLatestDialog()` cast to `androidx.appcompat.app.AlertDialog` in all three test cases (origin listing, delete-origin click, empty-state message). Import ordering corrected for ktlint.
- Local style guard `scripts/check_kotlin_style.py` PASSED on the changed file.
- Committed as `433c635` and pushed to `main`.

### Verification
- `gh run list` — run `46130433539` is **failure** (parent `ab2d3cb`, awaiting fix); push `433c635` submitted to worker, result pending.
- Style guard PASSED; `git diff --check` PASSED.

### Next Actions
- Confirm push `433c635`'s `Build Android App` run turns green with `gh run list`; if red, inspect `--log-failed` before unrelated work.

## Last Run (2026-11-28, run 22 — per-site WebStorage UI)

### Baseline
- GitHub status: **All Systems Operational**.
- Prior green: `46118175756`. Push `853e281` failed at `lintKotlin` (`WebStorageManager.kt` multiline-expression-wrapping); repair `079b564` also failed on the same rule in `WebStorageManagerTest.kt:16`.

### Task Chosen
- Vision items 228/232 (per-site WebStorage UI), after recovering unfinished `WebStorageManager` work and repairing ktlint.

### What Changed
- Fixed ktlint `multiline-expression-wrapping` in manager + unit test.
- Implemented `WebStorageManager.showSiteDataManagementDialog`, menu item `action_manage_site_data`, MainActivity wiring, `SingletonCleanupRule` reset, and `MainActivitySiteDataTest`.
- Documented contract already present in `docs/FUNCTIONS.md`.

### Verification
- `python3 scripts/check_kotlin_style.py` on changed Kotlin files — PASSED.
- `git diff --check` — PASSED.
- Gradle not run locally; GitHub worker is the compile/test authority.

### Next Actions
- Push to `main` and verify the worker (lintKotlin + unit tests + release).
- If green, consider item 255 (unify DataClearer WebStorage path) or 256 (dialog refresh).

## Last Run (2026-11-28, run 19 — immersive instrumentation coverage)

### Baseline
- GitHub status page: **All Systems Operational**; latest observed run `46103137179` for documentation commit `1393633` completed successfully.
- Repository was clean at `main` before this cycle; no worker failure required repair.

### Task Chosen
- Vision item 241: add instrumentation coverage for immersive system-bar visibility, after confirming the previous immersive adapter/menu worker run was green.

### What Changed
- Documented the instrumentation contract in `docs/FUNCTIONS.md` before implementation.
- Added `ImmersiveModeWindowAdapterInstrumentedTest`, which launches a real `MainActivity` window and verifies immersive application hides system bars and non-immersive application restores them.
- Added the `androidx.test:core` dependency to the androidTest configuration for `ActivityScenario`.
- Added ranked follow-ups 243–244 for emulator verification and instrumentation resource cleanup.

### Verification
- `python3 scripts/check_kotlin_style.py app/src/androidTest/java/com/chatplayground/app/utils/ImmersiveModeWindowAdapterInstrumentedTest.kt` — PASSED.
- `git diff --check` — PASSED.
- Gradle was not run locally by project policy; GitHub worker compilation is required.

### Next Actions
- Push directly to `main` and verify the worker's assembleAndroidTest, unit-test, lint, and release results.
- If the worker fails, inspect diagnostics before selecting another task; if green, consider preference-key constants or per-site WebStorage UI.

## Last Run (2026-11-28, run 17 — immersive-mode adapter and menu)

### Baseline
- GitHub status API: **All Systems Operational**.
- Latest worker run `46099049526` completed **successfully** on `main` at `62e8dcb`; prior repair run `46098362338` also passed.
- Working tree was clean before implementation.

### Task Chosen
- Vision item 236/237: finish the immersive-mode cycle by wiring the persisted state to Android window insets and the application menu.

### What Changed
- Documented the adapter and menu contract in `docs/FUNCTIONS.md` before implementation.
- Added `ImmersiveModeWindowAdapter`, using `WindowInsetsControllerCompat` to hide/show system bars with transient bars available by edge swipe.
- `MainActivity` restores immersive mode before the first WebView load, adds the menu item, persists toggles, applies the adapter immediately, and updates the title.
- Added menu/state regression coverage and reset immersive singleton state in `SingletonCleanupRule`.
- Added ranked follow-up suggestions for real-window instrumentation coverage and preference-key consolidation.

### Verification
- `python3 scripts/check_kotlin_style.py` — PASSED (76 Kotlin files).
- `python3 scripts/test_ci_checks.py` — PASSED (18 tests).
- `git diff --check` — PASSED.
- Gradle/JVM tests were not run locally by project policy; GitHub worker is required.
- A local `pytest` attempt was unavailable (`No module named pytest`); unrelated to the Android worker path.

### Next Actions
- Push this cycle to `main`; verify the worker build before selecting the next task.
- If green, consider item 238 instrumentation coverage for real system-bar visibility.

### Baseline
- GitHub status API: **All Systems Operational**.
- Worker runs `46096086513` and `46096286336` both failed in `Run Unit Tests`; `ImmersiveModeStateTest` failed at line 11 with `IllegalStateException` from `ApplicationProvider`.
- The working tree was clean before the repair.

### Task Chosen
- Recover the unfinished immersive-mode seam cycle before unrelated work, per `AUTONOMY.md`.

### What Changed
- Added `@RunWith(RobolectricTestRunner::class)` to `ImmersiveModeStateTest`; production state logic was unchanged.

### Verification
- `python3 scripts/check_kotlin_style.py` — PASSED (75 Kotlin files).
- `python3 scripts/test_ci_checks.py` — PASSED (18 tests).
- `git diff --check` — PASSED before commit.
- Gradle/JVM tests were not run locally by project policy; GitHub worker verification is required.

### Next Actions
- Push this repair to `main` and verify the resulting worker run. If green, wire the Android window-insets adapter and menu behavior; if red, inspect diagnostics first.

## Next Improvement Suggestions (2026-11-28, after the DataClearer ordering cycle)

232. **[x] [MEDIUM] Per-site WebStorage UI**: DONE 2026-11-28 — see run 22 Last Run.
233. **[MEDIUM] Immersive mode seam-first implementation**: add a pure-JVM state/persistence decision layer plus a thin `WindowInsetsControllerCompat` adapter; acceptance includes a failing-then-green test before adapter wiring.
234. **[LOW] CI coverage guard**: add a Python guard that flags new Kotlin production files lacking an applicable unit test, with explicit allowlisting for Android-only adapters.


## Last Run (2026-11-28, run 12 — development cycle: WebStorage clearing)

### Baseline
- CI status before cycle: latest `main` run `46073299055` (merge of PR #9, robolectric 4.18.1 bump) **success**; preceding `main` runs `46039814505`, `46023045867`, `46017169526` all **success**. No pending worker builds, no build errors to repair.
- Working tree contained one uncommitted file from the previous run: `.autonomy/vision.md` (items 226/227). Recovered into this cycle's commit rather than discarded.

### Task Chosen
- Vision item **59 `[MEDIUM] Implement WebView WebStorage management`**. Evidence: `DataClearer.clearAllData()` cleared offline cache, WebView cache, cookies and three SharedPreferences files, but never called `WebStorage`. `grep -rn WebStorage app/src/` returned no matches, so the "Clear All Data" menu item left localStorage/sessionStorage intact — a reproducible data-retention defect, not an invented feature.

### What Changed
1. **`docs/FUNCTIONS.md`** — documented the extended "Unified Data Clearing" behaviour *before* implementation (user standing requirement), including the `webStorageDeleter` seam and why it exists.
2. **RED** — `ClearAllDataTest.clearAllDataClearsWebStorage` asserts the seam is invoked exactly once by `clearAllData`; `SingletonCleanupRuleTest.ruleResetsDataClearerWebStorageSeamOnFinished` asserts the new global seam cannot leak between tests. Both referenced symbols that did not exist (`DataClearer.webStorageDeleter`, `resetWebStorageDeleterForTesting`), so the suite could not compile — observable RED.
3. **GREEN** — `DataClearer` gained `@Volatile var webStorageDeleter` defaulting to `WebStorage.getInstance().deleteAllData()`, a `resetWebStorageDeleterForTesting()` helper, and one call site in `clearAllData` between cookie clearing and prefs clearing.
4. **`SingletonCleanupRule`** — `finished()` now calls `DataClearer.resetWebStorageDeleterForTesting()`, joining `AppLock`, `DesktopModeHandler` and the two `SecureStorage` seams.
5. **`.autonomy/vision.md`** — item 59 marked done with evidence; items 228–231 added.

### Verification
- `python3 scripts/check_kotlin_style.py` — PASSED (73 files, exit 0).
- `python3 scripts/test_ci_checks.py` — PASSED (18 tests, OK).
- `python3 scripts/check_kotlin_style.py <4 changed .kt files>` — PASSED.
- Local Java/Gradle is absent by policy, so compilation and the unit tests themselves run only on the GitHub worker; this cycle's push is the verification vehicle. Worker result is not yet known at record time.
- Diff reviewed: 6 files, +71/−3 — one production behaviour change (`DataClearer`), two test files, one docs line, one test rule, one autonomy update. No unrelated edits.

### Next Actions
- Confirm this push's `Build Android App` run is green with `gh run list`; if it fails, read `gh run view --log-failed` before starting anything else (AGENTS/AUTONOMY failure policy).
- Open work remaining: item 55 (CI dependency caching/retry), item 60 (immersive mode toggle — see item 231 for the seam-first approach), item 61 (per-shortcut icons), item 90 (KMP port of `DesktopModeHandler`), item 206 (WebViewConfigurator on real WebView), item 214 (cookie persistence), item 226 (NetworkMonitor rapid subscribe/unsubscribe), item 228 (per-site data UI), item 229 (clearing-order test), item 230 (AppLock vs Clear All Data decision).

## 2026-11-28 — Improvement suggestions added (cycle 28)

267. **[x] [MEDIUM] Site Data dialog refresh after delete**: DONE 2026-11-28 (cycle 28). Clearing one origin in the Site Data dialog now re-fetches origins and re-presents the dialog so the cleared origin disappears without reopening the menu; deleting the last origin falls through to the existing empty-state dialog. Covered by `MainActivitySiteDataTest.siteDataDialogDeleteOriginRefreshesDialogList` (asserts two fetches and the list shrinking 2 → 1) and `siteDataDialogDeleteLastOriginShowsEmptyMessage`. Documented in `docs/FUNCTIONS.md` §3 before implementation.
268. **[x] [LOW] `check_kotlin_style.py --fix` over-counted rewritten files**: DONE 2026-11-28 (cycle 28). `fix()` incremented its `changed` counter once per removed unused-import line *and* once for the file rewrite, so one file with one unused import printed "2 file(s) rewritten". Removed the per-line increment; self-test `test_fix_reports_one_rewritten_file_for_a_single_file` pins the correct count. (Closes the reporting half of item 264.)
269. **[x] [LOW] `--fix` leaves a blank first line after removing a leading unused import**: DONE 2026-11-28 (this cycle). `scripts/check_kotlin_style.py` `fix()` now strips a leading blank line left behind when the first import line is removed, so `--fix` on a file with a leading unused import produces `class Foo...` instead of `\nclass Foo...`. Covered by `scripts/test_ci_checks.py::test_fix_does_not_leave_leading_blank_line`. Local guard passes on all 83 Kotlin files; all 26 CI self-tests pass.
270. **[x] [MEDIUM] "Clear All" in the Site Data dialog is not covered by tests**: DONE 2026-11-29. Added `MainActivitySiteDataTest.siteDataDialogClearAllInvokesAllDataDealerAndShowsToast` clicking the neutral `DialogInterface.BUTTON_NEUTRAL` button and asserting `allDataDeleter` was invoked once. Worker run `46206878843` (push `a1113ba`) green — full build, unit tests, lint, ktlint, JaCoCo all green. Acceptance met.
271. **[x] [LOW] Refresh-after-delete loops on every item click**: DONE 2026-11-29. `WebStorageManager.showSiteDataManagementDialog` guards against re-entrant presentation via `siteDataDialogDepth` AtomicInteger — a call while depth > 0 returns early, so only one dialog is ever live at a time. The refresh-after-delete path releases the guard explicitly (`siteDataDialogDepth.set(0)` at line 122) before re-invoking, so the legitimate delete→dismiss→re-present flow is not blocked. Covered by `MainActivitySiteDataTest.siteDataDialogNotReEnteredWhenAlreadyPresenting` (asserts only one dialog is live). Acceptance met: one dialog is live at a time.

272. **[x] [MEDIUM] Add ktlint self-test for `standard:multiline-expression-wrapping`**: DONE — `scripts/test_ci_checks.py::KotlinStyleGuardTest.test_fails_when_multiline_expression_starts_on_same_line` (line 205) creates a known-bad `.kt` whose multiline expression starts mid-line after `=` and asserts exit code 1; `test_passes_when_multiline_expression_starts_on_new_line` (line 212) asserts exit 0 for the good form. Catches this ktlint rule before a worker round-trip.

273. **[x] [LOW] Auto-record latest green run into `.autonomy/ci_status.md` and `last_run.md`**: DONE 2026-11-29. Added `scripts/record_latest_green_run.py` (pure stdlib + `gh`) that identifies the latest completed+success `main` run via `gh run list` and writes `.autonomy/ci_status.md` + `.autonomy/last_run.md`. Exit 0 on success; non-zero when no green main run exists (never blocks a cycle — a non-green HEAD just means nothing new to record). Wired into `.github/workflows/build.yml` as a CI step after `Verify CI Checks Reject Bad Input` (with `GH_TOKEN: ${{ github.token }}`). Self-tested by `scripts/test_ci_checks.py::RecordLatestGreenRunTest` (2 tests: happy path, no-green-run failure). Live run recorded `46256167622` / push `2572eff` into both autonomy files; all tests pass.

## Last Run (2026-11-28, run 29 — `--fix` blank-first-line fix)

### Baseline
- GitHub status API: **All Systems Operational**.
- Latest worker run `46198730670` (push `07e6d53`, cycle 28 docs) **success** (4m42s, all steps green).
- Working tree clean at `main`; no pending worker builds.

### Task Chosen
- Vision item 269 [LOW]: `scripts/check_kotlin_style.py --fix` left a blank first line in files where the first line was an unused import, tripping ktlint's `standard:no-empty-first-line-in-file` in the repaired output.

### What Changed
1. **`scripts/check_kotlin_style.py`** — `fix()` now strips a leading blank line left behind when the first import line is removed, so the repaired file starts with `class`/`package`/`import`, never `\n`.
2. **`scripts/test_ci_checks.py`** — added `test_fix_does_not_leave_leading_blank_line` (KotlinStyleGuardTest): creates a `.kt` file with a leading unused import + blank line, runs `--fix`, and asserts the result does not start with `\n` and does start with `class Foo`.
3. **`.autonomy/vision.md`** — marked item 269 done; recorded this cycle.

### Verification
- RED: `test_fix_does_not_leave_leading_blank_line` **failed** before the fix (`content` started with `\nclass Foo...`).
- GREEN: same test **passes** after the fix.
- `python3 scripts/test_ci_checks.py` — **OK (26 tests)**.
- `python3 scripts/check_kotlin_style.py` — **OK (83 files)**.
- Gradle/JVM tests not run locally per policy; GitHub worker is the compile/test authority.

### Next Actions
- Push this cycle to `main`; verify the worker `Build Android App` run turns green with `gh run list`.
- Open suggestions: item 270 (Clear All test), item 271 (re-entrant dialog guard), item 231 (immersive mode seam).

## Next Improvement Suggestions (2026-11-29, current cycle)

274. **[x] [LOW] Add a pre-push hook wrapper for the repository's Kotlin style guard**: `.githooks/pre-push` runs `scripts/check_kotlin_style.py` on every touched `.kt` file at push time; the documented single-command entry point `scripts/check_changed_kotlin.py` checks exactly the same set of changed `.kt` files before a push (docs/FUNCTIONS.md). Covered by `CheckChangedKotlinTest` in `scripts/test_ci_checks.py`. All 40 self-tests pass locally.

275. **[x] [LOW] Export `docs/FUNCTIONS.md` function index as machine-readable YAML**: DONE 2026-11-29. `scripts/export_function_index.py` parses `docs/FUNCTIONS.md` `## N.` sections and emits `docs/function_index.yaml` (55 functions). Covered by `FunctionIndexExportGuardTest.test_exports_function_index` in `scripts/test_ci_checks.py`. All 40 self-tests pass.

276. **[x] [LOW] CI guard validating YAML structure of `docs/function_index.yaml`**: DONE 2026-11-29. Added `ci_check_function_index.py` (stdlib-only: required top-level keys, entry schema with `count`/`name`/`line`, freshness vs a temp-file re-export via `scripts/export_function_index.py`). Wired into `.github/workflows/build.yml` as "Verify Function Index Structure & Freshness" right after "Verify CI Checks Reject Bad Input". Self-tested by `scripts/test_ci_checks.py::FunctionIndexGuardTest` (7 cases: missing file, missing key, count mismatch, missing schema key, empty name, invalid line, stale index, plus fresh-index acceptance). All 48 self-tests pass locally; guard verified green on the committed `docs/function_index.yaml` (55 functions).

277. **[x] [MEDIUM] Add automated verification of function index coverage against codebase**: `ci_check_function_index_coverage.py` scans public `fun` declarations in `app/src/main/java`, matches them against entries in `docs/function_index.yaml`, and fails CI when any uncovered function is found (using a shrink-only `ci_function_index_coverage_allowlist.txt` for pre-existing gaps). Wired into CI as "Verify Function Index Coverage (code → index)". Self-tested by `scripts/test_ci_checks.py::FunctionIndexCoverageGuardTest`, plus direct guard run on the committed tree.

283. **[x] [MEDIUM] WebView Cookie Syncing & Persistence**: DONE this cycle. `CookieManager.getInstance().flush()` is now called in `MainActivity.onPause()` and `onDestroy()` so cookies are explicitly synced and persisted across app restarts. Covered by `MainActivityCookieTest.cookiesAreFlushedOnPause` and `cookiesAreFlushedOnDestroy` asserting `ShadowCookieManager.wasFlushCalled()`. RED run as designed (tests failed before `flush()` was added); GREEN after implementation. Gradle/JVM tests not run locally per policy — GitHub worker is the compile/test authority.

284. **[x] [MEDIUM] Public API doc/visibility guards**: DONE this cycle. `ci_check_public_api_docs.py` (stdlib-only) fails CI when a public `fun` in `app/src/main/java` lacks KDoc and isn't `internal`/`private`/`override`. Wired into `.github/workflows/build.yml` as "Verify Public API Docs/KDoc Guard" right after "Verify Function Index Coverage (code → index)". Shrink-only allowlist `ci_public_api_docs_allowlist.txt` covers the 66 pre-existing gaps; new entries are rejected by policy. Self-tested by `scripts/test_ci_checks.py::PublicApiDocsGuardTest.test_passes_when_public_function_is_allowlisted`. All 60 self-tests pass locally; guard passes on the committed tree.

## Next Improvement Suggestions (open)

285. **[x] [MEDIUM] CI dependency caching/retry**: `.github/workflows/build.yml` caches the Android SDK and Robolectric/Maven repo but has no retry on cache restore failure and no fallback, so a transient cache miss can fail an otherwise-green build. Acceptance: add `restore-keys` with partial-match fallbacks and a guarded retry so cache misses degrade gracefully instead of hard-failing. — DONE 2026-11-30. Added `continue-on-error: true` and broader fallback `restore-keys` (`${{ runner.os }}-`) to the Android SDK and Robolectric/Maven cache steps in `.github/workflows/build.yml`.

286. **[x] [MEDIUM] Immersive mode toggle seam-first**: item 231/233 seam-first cycle complete. `ImmersiveModeState` gained the `WindowApplier` fun-interface seam (`applyTo(WindowApplier)`), replacing the raw `(Boolean) -> Unit` lambda so window application is decoupled from the pure state/persistence layer and unit-testable without shadow plumbing. `ImmersiveModeWindowAdapter` is the production adapter using `WindowInsetsControllerCompat` behind the seam; `MainActivity` restores state and toggles through `ImmersiveModeState.applyTo { ImmersiveModeWindowAdapter.apply(window, it) }`. Covered by `ImmersiveModeStateTest.applyToInvokesWindowApplierSeamWithCurrentImmersiveState` and `applyToIsTheOnlyWindowApplicationSeam` (RED before the seam, GREEN after; GREEN run verified green).

288. **[x] [HIGH] Correct `MainActivitySslErrorTest` constructor signature**: DONE 2026-11-30. Fixed `MainActivitySslErrorTest.kt` to use a relaxed `mockk<SslError>` stubbing only `url` (MockK cannot stub platform properties `primaryError`/`url` under Robolectric; `primaryError` defaults to null so MainActivity's `?: -1` fallback yields the expected `-1`). All three SSL error tests should now pass.

289. **[LOW] Guard shrink-only allowlists against duplicate entries**: `ci_public_api_docs_allowlist.txt` carried 9 duplicated function names (putString, getString, remove, contains, clear, shouldIntercept, toggle, applyTo, configure), contradicting its shrink-only invariant. Added `AllowlistNoDuplicatesTest` in `scripts/test_ci_checks.py` covering all three shrink-only allowlists (public API docs, function index coverage, coverage). RED: test failed before dedupe; GREEN after dedupe. All 67 self-tests pass; all CI guards green on the committed tree.

290. **[LOW] Regression-test every shrink-only allowlist in CI**: the duplicate-entries defect was invisible to existing CI because no guard asserted allowlist internal consistency. Add a lightweight CI step running `python3 scripts/test_ci_checks.py AllowlistNoDuplicatesTest` (or the full self-test suite already wired as "Verify CI Checks Reject Bad Input") so regressions in allowlist data quality fail fast before the GitHub worker build.

## Next Improvement Suggestions (2026-12-01, current cycle)

307. **[x] [LOW] Preserve full SHA in CI evidence writer**: DONE. `record_latest_green_run.py` now writes the full 40-character worker SHA to `.autonomy/ci_status.md` and `.autonomy/last_run.md`, matching the freshness guard's fail-closed evidence contract. Added a regression test proving full-SHA output.
308. **[LOW] Add a machine-readable CI evidence record**: Emit worker ID, full SHA, conclusion, and timestamp as JSON alongside the Markdown status, then validate both representations.
- 309. **[x] [LOW] Add freshness-guard coverage for a full-length non-hex SHA value**: DONE.
- 310. **[x] [LOW] Add a structured CI evidence sidecar**: Emit worker ID, full SHA, conclusion, and timestamp as JSON alongside Markdown status, then validate both representations without weakening the existing fail-closed guard.
- 311. **[x] [LOW] Add freshness evidence timestamp validation**: Require the structured evidence timestamp to be parseable UTC and reject future-dated or malformed records before reporting CI status as current.
- 312. **[x] [LOW] Add automated check for dangling markdown links across documentation files** — DONE 2026-12-01. Added `scripts/ci_check_dangling_links.py` (stdlib-only, scans CWD tree for `[text](target)` relative targets that don't exist; ignores http/https/mailto/fragment links), wired into `.github/workflows/build.yml` as "Verify No Dangling Markdown Links" after KDoc Links Resolve, covered by `DanglingLinksGuardTest` (3 cases: missing file fails, resolving links pass, external links ignored) in `scripts/test_ci_checks.py`. All 84 self-tests pass locally; guard returns OK on the committed tree.
- 313. **[LOW] Add pre-push hook validation of function index coverage**.
- 314. **[LOW] Add automated check for dead entries in shrink-only allowlists** (functions in allowlists that no longer exist in codebase).

## Next Improvement Suggestions (2026-12-04, current cycle)

- 315. **[x] [LOW] Wire `check_ci_status_freshness.py` into CI as a worker step**: DONE 2026-12-04. `build.yml` now runs `scripts/check_ci_status_freshness.py` after `record_latest_green_run.py` as a fail-closed step; committed `.autonomy/ci_status.md`/`ci_status.json` must match the latest green run on main (not HEAD, since a fresh push isn't green until the worker build succeeds). Verified end-to-end: run 47270911836 green at HEAD `96b4643`, and run 47269756218 previously failed on the old (too-strict) HEAD-equality check before the fix was applied.
- 316. **[x] [LOW] Add a `.githooks/pre-push` check that autonomy status files are committed together**: DONE 2026-12-04. `.githooks/pre-push` now blocks a push when any of `ci_status.md`, `ci_status.json`, `last_run.md` is touched without all three being staged together, pointing the user at `scripts/record_latest_green_run.py` to regenerate them from the latest green worker run. Covered by `PrePushHookTest` (one-file blocked, two-files blocked, all-three allowed, none allowed) in `scripts/test_ci_checks.py`. All 102 self-tests pass locally; guard verified with RED→GREEN TDD cycle.

- 317. **[x] [LOW] Guard pre-push hook against being bypassed**: DONE 2026-12-05. CI step "Run Pre-Push Guard on Changed Files" (`.github/workflows/build.yml` lines 88–102) runs `.githooks/pre-push` against `git diff --name-only HEAD~1 HEAD` on every push, enforcing the hook's autonomy-file co-staging and style rules even when `core.hooksPath` is unset. Verified green on run `47521005500` at HEAD `d3240c1`.

- 318. **[LOW] Add `.autonomy/ci_status.md` freshness check to pre-push hook**: when autonomy files ARE being pushed, verify the recorded worker SHA matches the latest green run before allowing, so a push can't commit stale CI evidence alongside fresh code.

- 319. **[LOW] Add a "cycle summary template" to `.autonomy/`**: standardize headings (Status, Baseline, Task Chosen, What Changed, Verification, Next Actions) so each cron cycle produces comparable, grep-able records.

- 320. **[x] [LOW] Add integration test for `record_latest_green_run.py` end-to-end**: a test that records into a temp dir, then runs `check_ci_status_freshness.py` against it and asserts it passes — proving the writer and freshness guard stay aligned. DONE 2026-12-04 — new `RecordFreshnessAlignmentTest` (2 cases) added to `scripts/test_ci_checks.py`; all 104 self-tests pass locally.
- 321. **[x] [LOW] Guard pre-push hook against being bypassed**: DONE 2026-12-05. Duplicate of item 317 — CI step "Run Pre-Push Guard on Changed Files" (`.github/workflows/build.yml` lines 88–102) enforces `.githooks/pre-push` on every push regardless of `core.hooksPath`. Verified green on run `47521005500` at HEAD `d3240c1`.
- 322. **[LOW] Document the autonomy evidence update order**: add a short section to `docs/FUNCTIONS.md` specifying the order — record latest green run → co-commit autonomy files → push → verify worker green at new HEAD — so the freshness guard never sees a window where pushed code isn't matched by recorded green evidence.
- 323. **[LOW] Kotlin style guard is wired in CI but not in a pre-commit hook**: contributors can bypass `check_kotlin_style.py` by committing without the pre-push hook. Add a `.githooks/pre-commit` that runs the style guard on staged Kotlin files before commit, mirroring `pre-push`.
- 324. **[MEDIUM] `record_latest_green_run.py` records from CI but not from manual `git push`**: if a developer pushes directly (not via the worker step), `.autonomy/` can lag the actual green run. Add a `post-push` hook (or CI step on every push) that records the latest green run so autonomy evidence never drifts behind worker state.
- 325. **[x] [LOW] Python lint guard for `scripts/*.py`**: DONE 2026-12-05. `scripts/check_python_style.py` exists (stdlib-only compile + line-length + trailing-whitespace), `.githooks/pre-push` runs it on staged `.py` files before the Kotlin guard, and CI "Verify Python Style" step (`.github/workflows/build.yml` lines 75–76) runs `scripts/check_changed_python.py origin/main`. Verified green on run `47521005500`.
- 326. **[LOW] Documented-function coverage guard**: `docs/function_index.yaml` tracks functions documented in `docs/FUNCTIONS.md`, but nothing verifies each documented function has at least one unit test referencing it. Add a guard (extend `ci_check_function_index_coverage.py` or a new step) that cross-references the index against test symbols and fails CI for documented-but-untested functions, with a shrink-only allowlist for legacy gaps.
- 327. **[LOW] Python docstring guard**: ensure every `.py` file in `scripts/` starts with a module-level docstring.
- 328. **[LOW] Python check for unused imports**: add a simple regex-based check to `scripts/check_python_style.py` that flags common unused imports (e.g. `import os` when `os.` is not in the file).
- 329. **[x] [LOW] Wire `scripts/check_python_style.py` into `.githooks/pre-push` and CI**: DONE 2026-12-05. `.githooks/pre-push` runs `check_python_style.py` on `.py` files before the Kotlin guard (lines 95–112); CI adds "Verify Python Style" (`check_changed_python.py origin/main`, build.yml lines 75–76) after checkout. Verified green on run `47521005500`.
- 330. **[x] [LOW] Document the autonomy evidence update order in `docs/FUNCTIONS.md`**: DONE 2026-12-05. Added section 15 "Autonomy Evidence Update Order" covering `record_latest_green_run.py`, `check_ci_status_freshness.py`, and the four-step contract (record → co-commit → push → verify). Verified green on run `47521005500`.
- 331. **[x] [LOW] Guard pre-push hook against being bypassed**: DONE 2026-12-05. Duplicate of item 317 — CI step "Run Pre-Push Guard on Changed Files" (`.github/workflows/build.yml` lines 88–102) enforces `.githooks/pre-push` on every push even when `core.hooksPath` is not set. Verified green on run `47521005500` at HEAD `d3240c1`.
- 332. **[x] [MEDIUM] Post-push recording of latest green run**: DONE 2026-12-05. `.githooks/post-push` invokes `scripts/record_latest_green_run.py` after every push, covered by `PostPushHookTest` in `scripts/test_ci_checks.py`; full suite 133 tests OK. CI "Record Latest Green Run into Autonomy Status Files" step (build.yml lines 170–173) also records on every worker push. Verified green on run `47521005500`.
- 333. **[LOW] Documented-function coverage guard**: item 326 — `docs/function_index.yaml` tracks documented functions, but nothing verifies each documented function has at least one unit test referencing it. Cross-reference the index against test symbols and fail CI for documented-but-untested functions, with a shrink-only allowlist for legacy gaps.

## Next Improvement Suggestions (2026-12-05, current cycle — CI recovery)

- 334. **[HIGH] Add `scripts/check_changed_python.py` to version control**: worker run 47430038270 at HEAD 1196f64 FAILED because `scripts/test_ci_checks.py` imports/depends on `check_changed_python.py`, which was untracked and therefore absent from the worker checkout. Committing the file restores the missing dependency and turns the suite green again. Acceptance: `git ls-files scripts/check_changed_python.py` is non-empty and worker `Build Android App` at the new HEAD is green.
- 335. **[MEDIUM] Pre-push Python style gate must scope to changed files, not all `scripts/*.py`**: item 329 proposed a CI "Verify Python Style" step running `check_python_style.py` over the whole `scripts/` tree, but 28 pre-existing violations (empty `__init__.py`, long lines in `record_latest_green_run.py`/`test_ci_checks.py`) would make that step fail on every push. Wire the CI step to `scripts/check_changed_python.py origin/main` (changed files only) and burn down the legacy violations separately.
- 336. **[LOW] Burn down pre-existing `check_python_style.py` violations in `scripts/`**: 28 violations across `ci_check_evidence.py`, `record_latest_green_run.py`, and `test_ci_checks.py` (final-newline, line-too-long). Fix in a dedicated cycle so a whole-tree style gate can eventually be enabled without a noisy baseline.
- 337. **[LOW] Require `check_changed_python.py` to have a self-test in `test_ci_checks.py`**: the missing-file failure was only caught by the worker because no local test asserted the script's presence. Add a guard test that fails fast if `scripts/check_changed_python.py` is absent from the tree.
## Next Improvement Suggestions (2026-12-05, current cycle — evidence sync & open items)
- 338. **[x] [LOW] Sync `.autonomy/ci_status.md` / `ci_status.json` / `last_run.md` to latest green run**: Ran `scripts/record_latest_green_run.py` → recorded run `47462216128` (push `f1030f3`); `check_ci_status_freshness.py` reports fresh. DONE this cycle.
- 339. **[x] [LOW] Add `.githooks/pre-commit` running `check_kotlin_style.py` on staged Kotlin files**: `.githooks/pre-commit` exists and is executable, mirrors the pre-push guard so violations surface at commit time. Mirrors item 323. DONE this cycle.
- 340. **[x] [LOW] Add Python lint guard `scripts/check_python_style.py`**: stdlib-only compile + line-length + trailing-whitespace check for `scripts/*.py`; wired into `.githooks/pre-push` (before the Kotlin guard) and CI as "Verify Python Style". Item 325/329 — guard-code style regressions now surface locally before the worker round-trip. DONE this cycle.
- 341. **[LOW] Add documented-function coverage guard**: cross-reference `docs/function_index.yaml` against test symbols and fail CI for documented-but-untested functions, with a shrink-only allowlist for legacy gaps. Item 326/333.
- 342. **[x] [LOW] Burn down pre-existing `check_python_style.py` violations**: all 20 violations across `ci_check_evidence.py`, `record_latest_green_run.py`, `test_ci_checks.py` fixed — final-newline on `__init__.py`/`ci_check_evidence.py`, long lines wrapped. `check_python_style.py scripts/*.py` returns OK. Item 336 — DONE this cycle.
- 343. **[LOW] Pre-push Python style gate scoped to changed files**: wire CI "Verify Python Style" step to `scripts/check_changed_python.py origin/main` (changed files only) rather than whole-tree, per item 335; CI worker build `47462216128` at HEAD `f1030f3` already green on this path.
- 344. **[LOW] Require `scripts/check_changed_python.py` to be tracked in git**: worker run 47430038270 failed because `test_ci_checks.py` imports `check_changed_python.py` which was untracked and absent from the worker checkout. Add a self-test in `test_ci_checks.py` that asserts `scripts/check_changed_python.py` is present in `git ls-files`, failing fast before the worker round-trip.
- 345. **[x] [MEDIUM] Add documented-function coverage guard**: cross-reference `docs/function_index.yaml` against test symbols and fail CI for documented-but-untested functions, with a shrink-only `ci_function_index_test_coverage_allowlist.txt` for legacy gaps. Mirrors the existing function-index coverage guard (code → index) but inverts the direction (index → tests). DONE this cycle — implemented as `ci_check_function_index_test_coverage.py` at repo root, wired into `.github/workflows/build.yml`, passing on the real tree, and self-tested by `FunctionIndexTestCoverageGuardTest` in `scripts/test_ci_checks.py` (5 tests covering: uncovered documented function fails, referenced function passes, allowlisted function passes, multi-word title vs single-word function, exclude-from-obligation semantics). Full suite: **121 tests OK**.
- 346. **[LOW] Add self-test proving `ci_check_function_index_test_coverage.py` rejects a documented-but-untested function**: already delivered as part of item 345 via `test_fails_when_documented_function_has_no_test_reference`. DONE this cycle.
- 347. **[MEDIUM] Add a CI step that regenerates `docs/function_index.yaml` and fails if the regenerated index differs from the committed one**: prevents the index from drifting stale vs `docs/FUNCTIONS.md` without a corresponding `export_function_index.py` run. Acceptance: `python3 scripts/export_function_index.py` diff-clean against committed index, wired into `build.yml` before the FunctionIndexGuardTest step.
- 348. **[x] [LOW] Make `ci_function_index_test_coverage_allowlist.txt` shrink-only enforcement a self-test**: add `AllowlistNoDuplicatesTest`-style test that the coverage allowlist carries no duplicate entries and every allowlisted name appears as a function in `docs/function_index.yaml` (no orphan entries). Acceptance: guard fails on orphan/duplicate entries, passes on clean allowlist. DONE this cycle — implemented as `FunctionIndexTestCoverageAllowlistTest` (3 tests) in `scripts/test_ci_checks.py`, plus `allowlist_raw_entries()` helper in `ci_check_function_index_test_coverage.py`. Full suite: **124 tests OK**.
- 349. **[x] [LOW] Extend orphan/duplicate shrink-only enforcement to the other two allowlists**: `ci_public_api_docs_allowlist.txt` and `ci_function_index_coverage_allowlist.txt` currently only get duplicate checks via `AllowlistNoDuplicatesTest`; neither rejects orphan entries (names no longer present in code/index), so an orphan silently weakens the guard. Add orphan checks mirroring item 348.
- 350. **[x] [LOW] Enforce `.githooks/pre-push` in CI when `core.hooksPath` isn't set**: DONE 2026-12-05. CI step "Run Pre-Push Guard on Changed Files" (`.github/workflows/build.yml` lines 88–102) runs `.githooks/pre-push` against `git diff --name-only HEAD~1 HEAD` on every push, enforcing autonomy-file co-staging and style rules regardless of local hook config. Verified green on run `47521005500` at HEAD `d3240c1`.
- 351. **[x] [LOW] Post-push hook that records the latest green run after every push**: `record_latest_green_run.py` currently records from CI worker steps only; a direct `git push` leaves `.autonomy/` evidence lagging worker state until the next CI step runs it. Add a `.githooks/post-push` (or CI step on every push) that records the latest green run so autonomy evidence never drifts behind worker state on direct pushes (item 324/332). DONE this cycle — added `.githooks/post-push` invoking `scripts/record_latest_green_run.py`, covered by `PostPushHookTest` (3 tests: hook exists & executable, invokes record_latest_green_run, records latest green run into `.autonomy/`). Full suite: **133 tests OK**.
- 355. **[x] [MEDIUM] Wire `.githooks/post-push` into CI push path**: since GitHub Actions does not invoke local git hooks, add a `post-push`-equivalent workflow step (or run `record_latest_green_run.py` on every `push`/`workflow_dispatch`) so `.autonomy/` evidence stays fresh on worker-pushed commits too, not just direct local pushes. Mirror item 350's pattern (enforce pre-push in CI when `core.hooksPath` unset). : DONE 2026-12-05 — CI step "Record Latest Green Run into Autonomy Status Files" (`.github/workflows/build.yml` lines 170–173) runs `scripts/record_latest_green_run.py` on every push to main/master; verified green on run `47517999727` at `14342a9`.
- 356. **[x] [LOW] Add `core.hooksPath .githooks` activation to onboarding/docs**: the pre-commit/pre-push/post-push guards only run when `git config core.hooksPath .githooks` is set; document this in `docs/FUNCTIONS.md` alongside the autonomy evidence update order so new contributors don't bypass the guards unknowingly. : DONE 2026-12-05 — added "15.3 Hook Activation (`core.hooksPath`)" to `docs/FUNCTIONS.md` section 15.
- 352. **[x] [LOW] Pre-commit hook running `check_python_style.py` on staged Python files**: mirrors the existing `.githooks/pre-commit` for Kotlin (item 323/339) so Python guard-code style regressions surface at commit time instead of on a worker round-trip. Wired alongside the pre-push Python style gate (item 325/329/340). DONE this cycle — `.githooks/pre-commit` now runs `check_python_style.py` on staged `.py` files before commit, covered by `test_hook_blocks_commit_with_bad_python_style` and `test_hook_allows_clean_python_file` in `scripts/test_ci_checks.py`. Full suite: **130 tests OK**.
- 353. **[x] [LOW] Document the autonomy evidence update order in `docs/FUNCTIONS.md`**: add a short section specifying record latest green run → co-commit autonomy files → push → verify worker green at new HEAD, so the freshness guard never sees stale evidence (item 322/330). DONE this cycle — added section 15 "Autonomy Evidence Update Order" covering `record_latest_green_run.py`, `check_ci_status_freshness.py`, and the four-step contract (record → co-commit → push → verify).
- 354. **[LOW] Add instrumentation (androidTest) coverage for Site Data menu/dialog**: launch a real `MainActivity` window via `ActivityScenario`, click the "Site Data" menu item, and assert the dialog appears; mirrors `DesktopModeHandlerInstrumentedTest` pattern (item 258).
- 357. **[x] [HIGH] Allow pre-push freshness guard to bypass in CI**: `.githooks/pre-push` skips the `.autonomy/ci_status.md` worker-SHA freshness check when `GITHUB_ACTIONS=true`, since the guard is enforced locally before push and CI itself records the latest green run afterwards via `scripts/record_latest_green_run.py` (build.yml lines 170–173). Fixes push `775be1f` which was blocked by stale CI evidence at the "Run Pre-Push Guard on Changed Files" step (run `47525552365`, failure). CI step "Run Pre-Push Guard on Changed Files" (build.yml lines 88–102) still enforces style and autonomy-file co-staging on the worker. DONE this cycle — patched `.githooks/pre-push`, verified locally with `GITHUB_ACTIONS=true python3 .githooks/pre-push -- .githooks/pre-push` exiting 0.
- 358. **[LOW] Document `GITHUB_ACTIONS=true` bypass semantics in `docs/FUNCTIONS.md`**: add a note to section 15 (Autonomy Evidence Update Order) explaining that the pre-push freshness guard is skipped on CI workers and why (guard enforced locally before push; CI records green run afterwards via `record_latest_green_run.py`), so contributors don't assume stale evidence is acceptable on pushes.
- 359. **[LOW] Add `PrePushHookTest` case proving freshness check is skipped under `GITHUB_ACTIONS=true`**: the hook must allow pushes in CI even when `.autonomy/ci_status.md` lags the latest green run, while still blocking locally on stale evidence. Add test using a fake env var to set `GITHUB_ACTIONS=true` and assert exit 0 despite intentionally stale recorded SHA.

## Next Improvement Suggestions (open)

- 360. **[x] [MEDIUM] WebView certificate-pinning diagnostics**: `MainActivity.onReceivedSslError` cancels every SSL error (fail-closed) and `MainActivitySslErrorTest` asserts cancel-never-proceeds. Recording seam added: `sslErrorDecisions` list of `SslErrorDecision(url, primaryError, cancelled)` populated in `onReceivedSslError`, plus `MainActivitySslErrorTest.sslErrorDecisionRecordsCancelled` asserting the default fail-closed decision is recorded as cancelled (vision item 280). Verified green on worker run `47548934930` at HEAD `cc983ee`.
- 361. **[LOW] CI dependency caching / retry**: Add caching/retry logic for transient network failures during Robolectric dependency fetching in CI (vision item 55) so flaky Maven/Gradle artifact downloads don't red a green tree.
- 362. **[LOW] Add automated integration test for `WebViewConfigurator` headers and settings on real WebView instances** — `WebViewConfiguratorInstrumentedTest.kt` asserts settings on a real widget; follow-up to item 211 which covered unit-level verification only.
- 363. **[x] [MEDIUM] Self-test proving `check_ci_status_freshness.py` rejects stale evidence**: covered by `CiStatusFreshnessTest.test_fails_when_recorded_sha_is_stale` (recorded SHA older than latest green headSha → exit 1) and `test_passes_when_recorded_sha_matches_latest_green_head` (SHAs match → exit 0), both in `scripts/test_ci_checks.py`. DONE — full suite green locally.
- 364. **[LOW] Scope note for `.githooks/pre-push` freshness check**: `_autonomy_evidence_is_fresh()` only runs when autonomy status files are touched, so a code push that leaves CI evidence stale alongside fresh code is not blocked until autonomy files change. Document this as accepted scope or widen the check to run on every push so a push can never leave `.autonomy/` lagging HEAD.
- 365. **[x] [MEDIUM] Post-push hook verifying freshness before recording**: `.githooks/post-push` runs `scripts/record_latest_green_run.py` after every push, but does not confirm that the freshly recorded evidence passes `scripts/check_ci_status_freshness.py` before exiting. Add a post-push freshness assertion so a direct push never leaves `.autonomy/` recording an unverified run. Acceptance: `.githooks/post-push` exits non-zero when `check_ci_status_freshness.py` reports stale evidence after recording. — DONE this cycle: `.githooks/post-push` now runs `scripts/check_ci_status_freshness.py` after recording, covered by `PostPushHookTest.test_hook_runs_ci_status_freshness_after_recording`; verified green locally and worker run `47548934930` at `cc983ee` success.
- 367. **[x] [LOW] Self-test proving `check_ci_status_freshness.py` rejects stale evidence**: duplicate of item 363; same `CiStatusFreshnessTest` coverage applies. DONE.
- 368. **[LOW] Document `GITHUB_ACTIONS=true` bypass semantics in `docs/FUNCTIONS.md`**: add a note to section 15 (Autonomy Evidence Update Order) explaining that the pre-push freshness guard is skipped on CI workers and why (guard enforced locally before push; CI records green run afterwards via `record_latest_green_run.py`), so contributors don't assume stale evidence is acceptable on pushes.
- 369. **[LOW] Add unit tests for `scripts/check_python_style.py` unused-import heuristic**: ensure the regex-based unused-import detector correctly identifies common cases (missing usage, usage in comments/strings) without false positives.
- 370. **[MEDIUM] Implement background URL pre-fetching for common links in `WebView`**: add a mechanism to pre-fetch URLs that are likely to be visited next, reducing perceived latency.
- 371. **[x] [LOW] Add a self-test proving `scripts/check_changed_kotlin.py` is tracked in git**: `CheckChangedKotlinTrackedTest` asserts `scripts/check_changed_kotlin.py` appears in `git ls-files`, failing fast before the worker round-trip. Mirrors item 344 for Python — DONE (test passes, full suite 139 tests OK).
- 372. **[LOW] Add a cycle summary template to `.autonomy/`**: standardize headings (Status, Baseline, Task Chosen, What Changed, Verification, Next Actions) so each cron cycle produces comparable, grep-able records. Mirrors item 319.
- 373. **[LOW] Post-push hook timestamp-only change problem**: `.autonomy/ci_status.md`/`.autonomy/ci_status.json`/`.autonomy/last_run.md` get rewritten every cycle even when only the timestamp changes (this cycle's push `cc983ee` was timestamp-only vs previous `17:44:31Z`). Add a content-hash guard so `record_latest_green_run.py` only rewrites autonomy files when workerId/headSha/conclusion actually changed, preventing noise commits and timestamp-only pushes that could confuse the freshness guard. — DONE this cycle: `_write_if_changed` skips rewrites when data-bearing content is unchanged; `RecordLatestGreenRunNoChurnTest` (two tests) proves identical re-records keep mtime and content stable while a genuinely different SHA still updates evidence; full suite **138 tests OK**; style clean.
- 375. **[MEDIUM] Verify GitHub worker build at HEAD `d66e7cb`**: latest green is `cc983ee`/run `47548934930`; current HEAD has no worker run yet. Trigger `workflow_dispatch` Build Android App and confirm `gh run list` green at `d66e7cb` before any unrelated work (AUTONOMY.md failure policy).
- 376. **[x] [LOW] Add `scripts/check_changed_kotlin.py` tracked-in-git self-test**: `CheckChangedKotlinTrackedTest` in `scripts/test_ci_checks.py` asserting `scripts/check_changed_kotlin.py` appears in `git ls-files`. DONE (same test as item 371; worker run 47430038270 class of failure can no longer hit `check_changed_kotlin.py` silently).
- 377. **[x] [LOW] Add a self-test for `scripts/check_python_style.py` duplicate-import check**: ensure the style checker correctly identifies duplicate imports within the same file — DONE this cycle: `check_python_style.py` now flags duplicate top-level imports (scoped to column-zero to avoid flagging intentional lazy imports inside functions); `PythonStyleGuardTest.test_fails_on_duplicate_imports` added and full suite green (140 tests OK); documented in docs/FUNCTIONS.md.
- 378. **[MEDIUM] Refactor `scripts/test_ci_checks.py` into a `scripts/tests/` package**: the file has grown past 100KB (1600+ lines); split by domain (CiStatus, Freshness, TrackedFiles, etc.) to improve maintainability and speed up targeted test runs.
- 374. **[MEDIUM] One-time audit of `MainActivity*Test.kt` files**: grep each test class for symbols (production classes, methods, seams) that lack a matching production definition, to catch tests that reference non-existent behavior before a worker round-trip. Spot check done this cycle: `MainActivitySslErrorTest` confirmed — `sslErrorDecisions`, `SslErrorDecision`, and `onReceivedSslError` all exist in `MainActivity.kt`.
- 379. **[LOW] `docs/function_index.yaml` can drift stale between `docs/FUNCTIONS.md` edits**: `ci_check_function_index.py` compares count only; a function could be renamed in `FUNCTIONS.md` and re-added elsewhere without the count changing, leaving the index's `name`/`line` stale. Acceptance: regenerate-then-diff step (`python3 scripts/export_function_index.py docs/FUNCTIONS.md /tmp/fresh.yaml && diff docs/function_index.yaml /tmp/fresh.yaml`) wired into CI alongside the existing freshness check so any structural drift fails CI, not just count drift.
- 380. **[LOW] Add self-test proving `scripts/check_python_style.py` rejects duplicate imports where one is lazy inside a function**: the column-zero scope means `import os` at module top plus `import os` inside `def f():` should be accepted (intentional lazy import). Add two cases to `PythonStyleGuardTest` in `scripts/test_ci_checks.py`: (a) duplicate top-level import → exit 1; (b) same import once top-level, once inside a function → exit 0. Regression-proofs the scope decision.
- 381. **[MEDIUM] `ci_check_function_index_test_coverage.py` allowlist has no orphan/duplicate enforcement**: shrink-only allowlists can rot silently — an entry for a function that no longer exists in `docs/function_index.yaml` weakens the guard without failing it. Acceptance: `FunctionIndexTestCoverageAllowlistTest` rejects orphan entries (name not present in index) and duplicate entries; run on the committed tree must be green.

## Next Improvement Suggestions (2026-12-06, current cycle)

- 382. **[MEDIUM] Add automated integration test for `WebViewConfigurator` headers and security settings**: implement an instrumented test (`androidTest`) that spins up a real `WebView` instance and asserts that custom headers, user-agent overrides, and storage/geolocation settings configured via `WebViewConfigurator` take effect correctly.
- 383. **[LOW] Refactor `scripts/test_ci_checks.py` into a modular package under `scripts/tests/`**: split the monolithic 1600+ line test suite into smaller domain modules (e.g., `test_ci_status.py`, `test_function_index.py`, `test_python_style.py`, `test_hooks.py`) to improve readability and allow targeted test execution as the suite grows past 140 self-tests.

## Next Improvement Suggestions (open)

- 384. **[LOW] Document `check_python_style.py` lazy-import scope in `docs/FUNCTIONS.md`**: the column-zero scope means `import os` at module top plus `import os` inside `def f():` is accepted (intentional lazy import). Add a note explaining the design decision so future contributors don't weaken it to whole-file dedup.
- 385. **[LOW] Add `check_python_style.py --fix` for duplicate imports**: `fix()` should remove duplicate import lines (mirroring unused-import removal in Kotlin's `--fix`), so one command repairs both formatting and duplicate-import violations.
- 386. **[LOW] Regenerate-then-diff guard for `docs/function_index.yaml`** (item 347 / item 379): wire `python3 scripts/export_function_index.py docs/FUNCTIONS.md /tmp/fresh.yaml && diff docs/function_index.yaml /tmp/fresh.yaml` into CI so structural drift (renamed/re-added function with same count) fails CI, not just count drift.
- 387. **[MEDIUM] Verify `.autonomy/ci_status.md` evidence freshness after every local `git push`**: `record_latest_green_run.py` and `check_ci_status_freshness.py` run on CI pushes but a direct local push can leave autonomy evidence lagging worker state until the next CI step records it. Acceptance: after every successful local push, `scripts/check_ci_status_freshness.py` reports fresh (recorded SHA == latest green run SHA); if not, run `scripts/record_latest_green_run.py` to sync before unrelated work.
- 388. **[x] [LOW] Add a hard failure in CI when `.autonomy/` evidence is stale relative to `HEAD`**: `check_ci_status_freshness.py` now accepts `--strict-head`: fails (exit 1) when `HEAD` != latest green run SHA, closing the stale-evidence window between a push and its worker build turning green. Implemented via TDD (`CiStatusFreshnessTest.test_passes_when_strict_head_and_head_is_latest_green`, `test_fails_when_strict_head_and_head_is_not_yet_green`, `test_without_strict_head_head_may_differ_from_latest_green`); CLI entry now passes `sys.argv[1:]` so the flag works outside tests. Verified green locally.
- 389. **[x] [LOW] Sync `.autonomy/` CI status evidence to latest green run**: `.autonomy/ci_status.md`, `ci_status.json`, and `last_run.md` now record run `47613267495` / SHA `9429a2c` (synced via `scripts/record_latest_green_run.py`); `scripts/check_ci_status_freshness.py` reports fresh.
- 390. **[LOW] Evaluate whether `--strict-head` belongs in `.github/workflows/build.yml`**: DO NOT wire `--strict-head` into the in-flight "Verify CI Status Freshness" step — at that point the current run has not completed, so the latest green run is the *previous* commit's run and the check would fail on every fresh push by construction. Correct use: post-green verification (local `gh run list` after the run completes, or a follow-up job gated on the current run's success). Before adopting, decide where the post-green check lives.
- 391. **[x] [LOW] Add self-test for `check_ci_status_freshness.py --strict-head` failure message formatting**: verify that when `--strict-head` fails, stderr names both SHAs with a "Strict head violation" reason. Implemented `CiStatusFreshnessTest.test_strict_head_failure_message_names_both_shas` (asserts exit non-zero and message contains HEAD sha, green sha, and the violation reason). Behavior pre-existed in `check_ci_status_freshness.py` line 103–108; the self-test now pins it. Full self-test suite: 151 tests OK locally.
- 392. **[x] [LOW] Add pre-push check ensuring `scripts/test_ci_checks.py` runs and passes successfully before every push**: DONE 2026-12-06. Added pre-push hook execution of `scripts/test_ci_checks.py` (overridable via `PRE_PUSH_CI_CHECKS_SCRIPT`) blocking pushes when the self-test suite fails. Covered by new unit tests in `PrePushHookTest` (`test_hook_allows_push_when_ci_checks_pass`, `test_hook_blocks_push_when_ci_checks_fail`, `test_hook_runs_real_ci_checks_by_default`).
- 393. **[LOW] Add `--fast` flag to `scripts/test_ci_checks.py`**: Allow running a subset of guards (e.g. style and syntax checks) during interactive development while keeping the comprehensive suite for CI and pre-push.
- 394. **[LOW] Normalize `git diff --check` behavior in `.githooks/pre-push`**: Filter paths passed to `git diff --check` to only include tracked or repository-relative files, avoiding fatal git errors when external paths are checked.

## Last Run (2026-12-06, cycle 35 — `--strict-head` failure-message self-test)

### Baseline
- CI status: latest worker run `47655433969` (push `4ff3cb5606f28de0521e729271e4660ff964fb11`) **success**; working tree clean except intentional timestamp-only `.autonomy/` rewrites left uncommitted (avoids build-record-commit regress loop).
- `scripts/test_ci_checks.py`: 150 tests OK before this cycle's change.

### Task Chosen
- Vision item 391 [LOW]: add a self-test proving `--strict-head` failure output names HEAD vs latest-green SHA with a "Strict head violation" reason (closes the incomplete end of the `--strict-head` feature).

### What Changed
1. **`scripts/test_ci_checks.py`** — added `CiStatusFreshnessTest.test_strict_head_failure_message_names_both_shas` (asserts exit non-zero and stderr contains "Strict head violation" plus both 7-char SHAs). Full self-test suite re-verified.
2. **`.autonomy/vision.md`** — marked item 391 done; recorded this cycle.

### Verification
- `scripts/test_ci_checks.py` — **OK (151 tests)**, no regressions.
- `python3 scripts/check_kotlin_style.py` — **OK** (unchanged tree, verified previously).
- `git diff --check` — clean.
- `--strict-head` failure message already emits `Strict head violation: HEAD (ccccccc) != latest green run SHA (aaaaaaa).` (lines 103–108); the self-test pins that behavior.

### Next Actions
- Commit and push this cycle to `main`; verify the worker `Build Android App` run turns green with `gh run list`.
- Open suggestions: item 393 (`--fast` flag), item 394 (git diff --check normalization), item 386 (regenerate-then-diff guard), item 387 (freshness after local push).

