#!/usr/bin/env python3
"""Guard: every KDoc `[Symbol]` reference in `app/src/main/java/**/*.kt`
must resolve to a real public symbol defined in the same tree, a function
parameter in scope, or a whitelisted standard library / Android framework
type or method.

KDoc cross-references are the project's public documentation surface — a
broken `[Foo]` link silently documents something that does not exist. This
guard fails CI when any KDoc reference is dangling.

Scope
-----
- Kotlin declarations that introduce a name: `class`, `object`, `interface`,
  `enum`, `fun`, `val`, `var`, `typealias`.
- Function parameter names (a `[key]` in KDoc documents the `key` parameter).
- KDoc reference spans `[Name]` or `[Name.member]` / `[Name.member()]`.
  Only the leading identifier token is checked.
- Anything in `WHITELIST` (Kotlin stdlib + common Android framework types
  and known framework methods) is accepted without definition.

Usage
-----
    python3 scripts/ci_check_kdoc_links.py [--main app/src/main/java]

Exit codes: 0 = all links resolve, 1 = dangling link found, 2 = usage error.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_MAIN = Path("app/src/main/java")

# Kotlin declarations that introduce a name into the documented surface.
SYMBOL_RE = re.compile(
    r"\b(?:class|object|interface|enum|fun|val|var|typealias)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*)\b"
)

# A KDoc reference span: [Foo] or [Foo.bar] or [Foo.bar()] — leading token captured.
KDOC_REF_RE = re.compile(r"\[([A-Za-z_][A-Za-z0-9_]*)(?:\.[A-Za-z_][A-Za-z0-9_]*)?(?:\s*\(\s*\))?\]")

# Names the project cannot define (stdlib / Android framework / testing shadows)
# but whose KDoc links are legitimate. Shrink-only: never add to silence a new
# project symbol that lacks a definition — give it a definition instead.
WHITELIST = {
    # Kotlin stdlib
    "String", "Int", "Boolean", "Long", "Double", "Float", "Char", "Byte", "Short",
    "Unit", "Nothing", "Any", "Array", "List", "Map", "Set", "Pair", "Triple",
    "Optional", "Throwable", "Exception", "RuntimeException", "IllegalArgumentException",
    "IllegalStateException", "NullPointerException", "IndexOutOfBoundsException",
    # Android framework commonly referenced in KDoc
    "Context", "Activity", "Application", "Service", "BroadcastReceiver",
    "Intent", "Bundle", "View", "ViewGroup", "Window", "WindowInsetsControllerCompat",
    "WebView", "WebViewClient", "WebSettings", "WebResourceRequest", "WebResourceError",
    "CookieManager", "WebStorage", "DownloadManager", "AlertDialog", "DialogInterface",
    "ConnectivityManager", "Network", "NetworkCapabilities", "NetworkInfo",
    "CustomTabsIntent", "CustomTabsServiceConnection",
    "SharedPreferences", "Editor",
    "AssetManager",
    # Robolectric / testing shadows referenced in KDoc
    "ShadowWebStorage", "ShadowAlertDialog", "ShadowCookieManager",
    "RobolectricTestRunner", "ApplicationProvider",
    # Misc
    "MainThread", "UiThread", "WorkerThread",
}

# Known members of whitelisted Android types referenced by bare name in KDoc,
# e.g. `[loadUrl]` on a `WebView`. Shrink-only.
WHITELIST_MEMBERS = {
    "loadUrl", "clearCache", "removeAllCookies", "flush", "getCookie", "setCookie",
    "deleteAllData", "deleteOrigin", "getOrigins",
    "applyDesktopMode", "toggle", "isLocked", "unlock",
    "handleTokenRefresh", "displayNotification",
    "checkConnectivity", "observe", "stopObserving",
    "registerShortcuts", "allShortcuts", "shortcutById",
    "applyTo", "isDeepLink", "getChatPlaygroundUrl",
    "downloadStarted", "downloadCompleted", "handleFling",
    "canGoBack", "canGoForward", "canContentScrollHorizontally",
    "getCurrentToken", "getDisplayedNotifications",
    "saveCachedResponse", "getCachedResponse", "clearCache",
    "shouldInterceptRequest",
    # WebSettings members
    "userAgentString", "loadWithOverviewMode", "useWideViewPort",
    "javascriptEnabled", "domStorageEnabled", "mixedContentMode",
    # DialogInterface members
    "BUTTON_NEUTRAL",
}


def load_symbols(main_dir: Path) -> set[str]:
    """Return every name introduced by a declaration in the source tree."""
    symbols: set[str] = set()
    for path in sorted(main_dir.rglob("*.kt")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for match in SYMBOL_RE.finditer(text):
            symbols.add(match.group(1))
    return symbols


def load_parameter_names(main_dir: Path) -> set[str]:
    """Return every function parameter name declared in the source tree.

    A KDoc `[key]` on `fun remove(key: String)` documents that parameter, so
    parameter names are valid KDoc reference targets. Lambda parameters
    (`{ dialog, which -> }`) count too, since KDoc can document them as well.
    """
    params: set[str] = set()
    # Match `fun name(...)`, `fun name<T>(...)`, `override fun name(...)`, etc.
    FUN_RE = re.compile(
        r"\b(?:public|private|internal|protected|override|suspend|inline|"
        r"operator|infix|tailrec|external|expect|actual|open|abstract|final|"
        r"sealed|data|companion|val|var|typealias|fun\s+)*fun\s+"
        r"(?:<[^>]*>\s*)?[A-Za-z_][A-Za-z0-9_]*\s*\(([^)]*)\)"
    )
    # Match lambda parameter lists: `{ dialog, which -> ... }`
    LAMBDA_RE = re.compile(r"\{\s*([^}]*?)\s*->")
    for path in sorted(main_dir.rglob("*.kt")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for match in FUN_RE.finditer(text):
            param_list = match.group(1)
            for raw_param in param_list.split(","):
                raw_param = raw_param.strip()
                if not raw_param:
                    continue
                # Strip default value: `key: String = "x"` -> `key: String`
                raw_param = re.sub(r"\s*=\s*.*$", "", raw_param)
                # `key: String` -> `key`
                name_match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", raw_param)
                if name_match:
                    params.add(name_match.group(1))
                # Named function-type parameter: `(item: Int) -> Unit` -> `item`
                for ft_match in re.finditer(
                    r"\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*:", raw_param
                ):
                    params.add(ft_match.group(1))
        for match in LAMBDA_RE.finditer(text):
            param_list = match.group(1)
            for raw_param in param_list.split(","):
                raw_param = raw_param.strip()
                if not raw_param:
                    continue
                # Strip type annotation: `item: Int` -> `item`
                name_match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", raw_param)
                if name_match:
                    params.add(name_match.group(1))
                elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", raw_param):
                    params.add(raw_param)
    return params


def find_dangling_refs(
    main_dir: Path, symbols: set[str], parameters: set[str]
) -> list[tuple[str, int, str]]:
    """Return [(path, line_no, ref)] for KDoc references that do not resolve."""
    valid = symbols | parameters | WHITELIST | WHITELIST_MEMBERS
    findings: list[tuple[str, int, str]] = []
    for path in sorted(main_dir.rglob("*.kt")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line_no, line in enumerate(lines, 1):
            for match in KDOC_REF_RE.finditer(line):
                ref = match.group(1)
                if ref not in valid:
                    findings.append((path.relative_to(main_dir).as_posix(), line_no, ref))
    return findings


def main() -> int:
    args = sys.argv[1:]
    main_dir = DEFAULT_MAIN
    i = 0
    while i < len(args):
        if args[i] == "--main" and i + 1 < len(args):
            main_dir = Path(args[i + 1])
            i += 2
        else:
            print("Usage: python3 scripts/ci_check_kdoc_links.py [--main app/src/main/java]")
            return 2

    if not main_dir.is_dir():
        print(f"Error: Main source directory missing: {main_dir}")
        return 1

    symbols = load_symbols(main_dir)
    parameters = load_parameter_names(main_dir)
    dangling = find_dangling_refs(main_dir, symbols, parameters)

    if dangling:
        print("KDoc references found that do not resolve to a defined symbol:")
        for rel, line_no, ref in dangling:
            print(f"  - {rel}:{line_no} — `[{ref}]`")
        print(
            "\nFix: add a matching declaration, correct the reference, or "
            "add the standard-library/Android type or known member to "
            "WHITELIST / WHITELIST_MEMBERS in "
            "scripts/ci_check_kdoc_links.py (shrink-only — never to silence a "
            "project symbol that lacks a definition)."
        )
        return 1

    print("OK: all KDoc `[Symbol]` references resolve to defined symbols.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
