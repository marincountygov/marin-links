#!/usr/bin/env python3
"""Exercise the real starter over HTTP. External feeds are test fixtures only."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
import shutil
import sys
from threading import Thread
from urllib.parse import urlsplit

from html_fixture import remove_from_html

ROOT = Path(__file__).resolve().parents[1]
SITES = {site["id"]: site["url"] for site in json.loads((ROOT / "vendor/marinos/sites.json").read_text(encoding="utf-8"))}  # the catalog copy the shell ships
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from server_settings import read_settings  # noqa: E402  (the server address comes from marin.yml)

SERVER = read_settings()
PREFIX = "/template-test/"
MANIFEST = json.loads((ROOT / "vendor/marinos/manifest.json").read_text(encoding="utf-8"))
SECURITY = json.loads((ROOT / "security.json").read_text(encoding="utf-8"))
CATALOG = [{"name": "Smoke Test App", "url": SITES["marin-os"].rsplit("/", 2)[0] + "/smoke-test/"}]
# The page is served under this name, not 127.0.0.1, so the shell reads the published data address, which the app's
# content policy allows (on localhost it reads marin-data's local server, which that policy blocks). Chromium sends any
# *.localhost name to this machine and treats it as secure, like the live https site.
TEST_HOST = "app.localhost"
DATA_URL = SITES["marin-data"] + "data/"
# The daily updates file at the data address (updates/<repo>.json, saved by marin-data). The score and Tech files are
# empty, so those sections say there is nothing yet.
PULLS = {'repo': 'marin-test-fixture',
 'generatedAt': '2026-01-02T12:00:00Z',
 'updates': [{'number': 7,
              'url': 'https://github.com/marincountygov/test-fixture/pull/7',
              'title': 'fix: shell integration smoke test',
              'body': '## Updates\n\n- Test fixture only.',
              'mergedAt': '2026-01-01T12:00:00Z'}]}

EMPTY_DATA = {"apps": {}}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self) -> None:
        if not self.path.startswith(PREFIX):
            self.send_error(404)
            return
        # Only the project subpath works, catching accidental root-relative URLs.
        self.path = "/" + self.path[len(PREFIX):]
        super().do_GET()

    def log_message(self, *args) -> None:
        pass


@contextmanager
def serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{TEST_HOST}:{server.server_port}{PREFIX}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


# ---- Test data for the Brand Center and the tracker. No real network is used. ----

BRAND_CENTER_ROOT = SITES["marin-brand"]
TRACKER_API = SERVER["api"]
BRAND_LIST = {"brands": [
    {"slug": "alpha-brand", "name": "Alpha Brand", "qrCodeLogo": "brands/alpha-brand/assets/qr-code-logos/square.png"},
    {"slug": "zeta-brand", "name": "Zeta Brand", "qrCodeLogo": "brands/zeta-brand/assets/qr-code-logos/square.png"},
    {"slug": "outside", "name": "Outside Brand", "qrCodeLogo": "https://example.com/outside.png"},
]}
LINK_ID = "0123456789abcdef0123456789abcdef"
VIA_VALUES = [{"value": "qr", "redirects": 7}, {"value": "link", "redirects": 3}]
TRACKER_DATA = {
    "summary": {"period_redirects": 10, "all_time_redirects": 25, "tracked_links": 2,
                "likely_automated_redirects": 1, "estimated_daily_unique_ips": 8},
    "daily": [{"date": "2026-10-21", "redirects": 4, "estimated_daily_unique_ips": 3},
              {"date": "2026-10-22", "redirects": 6, "estimated_daily_unique_ips": 5}],
    "links": {"items": [
        {"id": LINK_ID, "host": "marincounty.gov", "display": "marincounty.gov/innovation",
         "created_at": "2026-10-01T00:00:00Z", "last_seen_at": "2026-10-22T00:00:00Z", "redirects": 10}],
        "total": 1, "limit": 100, "offset": 0},
    "parameters": [{"name": "utm_source", "redirects": 10}, {"name": "via", "redirects": 10}],
    "agents": [{"label": "Safari", "redirects": 6}, {"label": "Chrome", "redirects": 4}],
}
TRACKER_META = {"from": "2026-10-01", "to": "2026-10-22", "traffic": "all", "suppressed": False, "note": "Test data."}


def small_square_png(size: int = 160) -> bytes:
    """A plain two-color square PNG, made with the standard library only."""
    import struct
    import zlib
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            row += bytes((230, 180, 60)) if (x // 20 + y // 20) % 2 else bytes((30, 90, 180))
        rows.append(bytes(row))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def fulfill_app_data(route, brand_list: dict | None = BRAND_LIST, calls: list[str] | None = None) -> bool:
    """Answer the Brand Center and tracker requests with test data. Returns False for other requests."""
    url = urlsplit(route.request.url)
    full = route.request.url
    headers = {"Access-Control-Allow-Origin": "*"}
    if calls is not None and (full.startswith(BRAND_CENTER_ROOT) or full.startswith(TRACKER_API)):
        calls.append(full)
    if full == BRAND_CENTER_ROOT + "brands.json":
        if brand_list is None:
            route.fulfill(status=404, body="not found", headers=headers)
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(brand_list), headers=headers)
        return True
    if full.startswith(BRAND_CENTER_ROOT + "brands/") and full.endswith(".png"):
        route.fulfill(status=200, content_type="image/png", body=small_square_png(), headers=headers)
        return True
    if full.startswith(TRACKER_API):
        path = url.path.split("/api/v1/", 1)[1]
        query = dict(part.split("=", 1) for part in url.query.split("&") if "=" in part)
        if path == "capabilities":
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": {
                "api_version": "v1", "short_url_base_url": SERVER["url"],
                "server_base_url": SERVER["url"] + "s/",
                "creation": {"anonymous_enabled": True, "key_enabled": False}}}), headers=headers)
            return True
        if path == "short-links" and route.request.method == "POST":
            # Deterministic test data only; no live link creation.
            import hashlib
            payload = json.loads(route.request.post_data or "{}")
            code = "s" + hashlib.sha256(payload.get("destination", "").encode()).hexdigest()[:9]
            route.fulfill(status=201, content_type="application/json",
                          body=json.dumps({"data": {"id": hashlib.sha256(code.encode()).hexdigest()[:32], "code": code, "short_url": SERVER["url"] + code, "status": "active", "revision": 1, "created_at": "2026-10-28T18:00:00Z"}}), headers=headers)
            return True
        if path == "short-links/summary":
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": {
                "visits": 22, "active_short_links": 3, "estimated_daily_unique_ips": 12,
                "daily": [{"date": "2026-10-21", "visits": 9}, {"date": "2026-10-22", "visits": 13}]}}), headers=headers)
            return True
        if path.startswith("short-links/") and path.endswith("/stats"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": {
                "code": path.split("/")[1], "visits": 7, "estimated_daily_unique_ips": 6,
                "daily": [{"date": "2026-10-21", "visits": 3}, {"date": "2026-10-22", "visits": 4}],
                "browsers": [{"browser": "Chrome", "visits": 7}],
                "countries": [{"country": "US", "visits": 7}],
                "cities": [{"country": "US", "subdivision": "CA", "city": "Novato", "region": "north-marin", "visits": 7}]}, "meta": {"suppressed": False}}), headers=headers)
            return True
        if route.request.method != "GET":
            route.fulfill(status=405, body="read only", headers=headers)
            return True
        meta = dict(TRACKER_META)
        if path == "summary":
            data = TRACKER_DATA["summary"]
        elif path == "daily":
            data = TRACKER_DATA["daily"]
        elif path == "links":
            data = TRACKER_DATA["links"]
        elif path == "parameters":
            data = TRACKER_DATA["parameters"]
        elif path == "parameters/values":
            data = VIA_VALUES if query.get("name") == "via" else [{"value": "flyer", "redirects": 6}]
        elif path == "agents":
            data = TRACKER_DATA["agents"]
            meta["group_by"] = "browser"
        else:
            route.fulfill(status=404, body="not found", headers=headers)
            return True
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"data": data, "meta": meta}), headers=headers)
        return True
    return False


def configure(context, base_url: str) -> tuple[list[str], list[str]]:
    context.set_default_timeout(10000)
    context.set_default_navigation_timeout(15000)
    problems: list[str] = []
    external: list[str] = []
    origin = urlsplit(base_url).netloc

    def intercept(route) -> None:
        url = urlsplit(route.request.url)
        if url.netloc == origin:
            route.continue_()
        elif url.hostname == "marincountygov.github.io" and url.path == "/marin-os/catalog.json":
            external.append(route.request.url)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(CATALOG),
                          headers={"Access-Control-Allow-Origin": "*"})
        elif route.request.url.startswith(DATA_URL):
            external.append(route.request.url)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(PULLS if "/updates/" in url.path else EMPTY_DATA),
                          headers={"Access-Control-Allow-Origin": "*"})
        elif fulfill_app_data(route):
            external.append(route.request.url)
        else:
            problems.append(f"Unexpected external request: {route.request.url}")
            route.abort()

    context.route("**/*", intercept)

    def observe(page) -> None:
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on("console", lambda msg: problems.append(f"console {msg.type}: {msg.text}")
                if msg.type in ("error", "warning") else None)
        page.on("response", lambda response: problems.append(f"HTTP {response.status}: {response.url}")
                if response.status >= 400 else None)

    context.on("page", observe)
    return problems, external


def ready(page) -> None:
    page.wait_for_function("v => window.MarinAppShell?.version === v", arg=MANIFEST["shellVersion"])
    page.evaluate("document.fonts.ready")


def route_is(page, key: str) -> None:
    page.wait_for_function("key => !document.getElementById(key).hidden", arg=key)
    require(page.locator(f"#{key}").is_visible(), f"#{key} is not visible")
    require(page.locator("[data-tab-section]:visible").count() == 1, "Multiple routes are visible")


def no_overflow(page) -> None:
    require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),
            "The page has horizontal overflow")


def fixture_page(context, current_page, url: str, *, javascript: bool = True):
    """Render the real source bytes without browser networking.

    This mode tests components, not HTTP loading or the home-link navigation.
    Every load uses a new page so the one-time shell cannot inherit old handlers.
    """
    if current_page:
        current_page.close()
    page = context.new_page()
    # about:blank permits a real location.search in this no-network fixture.
    # The mode override must read the app URL, not a mocked JS global.
    location = urlsplit(url)
    fixture_url = "about:blank"
    if location.query:
        fixture_url += f"?{location.query}"
    if location.fragment:
        fixture_url += f"#{location.fragment}"
    page.goto(fixture_url)
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    # Component-only fixture: it inlines scripts/CSS, so it cannot enforce the app CSP.
    # The separate browser_security.py fixture keeps the exact policies for real CSP probes.
    html = remove_from_html(html, "csp", "scripts", "stylesheets")
    css = (ROOT / "vendor/marinos/marinos.css").read_text(encoding="utf-8")
    for relative in MANIFEST["fontPathContract"]:
        font = (ROOT / "vendor/marinos" / relative).read_bytes()
        mime = "font/woff2" if relative.endswith(".woff2") else "font/ttf"
        css = css.replace(relative, f"data:{mime};base64,{base64.b64encode(font).decode('ascii')}")
    app_css = (ROOT / "assets/app.css").read_text(encoding="utf-8")
    html = html.replace("</head>", f"<style>{css}</style><style>{app_css}</style></head>")
    page.set_content(html)
    if javascript:
        page.evaluate("""([catalog, security, pulls, hash, serverRoot]) => {
          window.location.hash = hash;
          window.__fixtureRequests = [];
          window.fetch = async (input, options={}) => {
            const url = String(input);
            window.__fixtureRequests.push(url);
            let body;
            if (url.includes('/short-links') && options.method === 'POST') {
              const payload = JSON.parse(options.body);
              const code = 'sample0123';
              return new Response(JSON.stringify({data: {id: '00000000000000000000000000000001', code, short_url: serverRoot+code, status: 'active', revision: 1, created_at: '2026-10-28T18:00:00Z'}}), {status: 201, headers: {'Content-Type':'application/json'}});
            }
            if (url.includes('/short-links/summary')) body = {data: {visits: 22, active_short_links: 3, estimated_daily_unique_ips: 12, daily: [{date:'2026-10-21',visits:9},{date:'2026-10-22',visits:13}]}};
            else if (url.includes('/short-links/') && new URL(url).pathname.endsWith('/stats')) body = {data: {code:'sample0123', visits:7, estimated_daily_unique_ips:6, daily:[{date:'2026-10-21',visits:3},{date:'2026-10-22',visits:4}], browsers:[{browser:'Chrome',visits:7}], countries:[{country:'US',visits:7}], cities:[{country:'US',subdivision:'CA',city:'Novato',visits:7}]}, meta: {suppressed:false}};
            else if (url.includes('/capabilities')) body = {data: {short_url_base_url: serverRoot, creation: {anonymous_enabled: true}}};
            else if (url.includes('catalog.json')) body = catalog;
            else if (url.includes('security.json')) body = security;
            else if (url.includes('/updates/')) body = pulls;
            else if (url.includes('/lighthouse/') || url.includes('/tech/')) body = {apps: {}};
            else throw new Error(`Unexpected fixture request: ${url}`);
            return new Response(JSON.stringify(body), {
              status: 200, headers: {'Content-Type': 'application/json'}
            });
          };
        }""", [CATALOG, SECURITY, PULLS, urlsplit(url).fragment, SERVER["url"]])
        for relative in (
            "assets/page-mode.js",
            "vendor/marinos/marinos.js",
            "vendor/qrcode/qrcode.js",
            "assets/tracker-config.js",
            "assets/agencies.js",
            "assets/tracking-options.js",
            "assets/presets.js",
            "assets/authorized-domains.js",
            "assets/qr-image.js",
            "assets/qr-safety.js",
            "assets/short-links-api.js",
            "assets/app.js",
            "assets/stats.js",
        ):
            page.add_script_tag(content=(ROOT / relative).read_text(encoding="utf-8"))
    return page


def run(screenshots: Path | None, in_memory: bool = False) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError("Browser tests require Playwright for this Python interpreter.") from error

    with serve() as base_url, sync_playwright() as pw:
        executable = (shutil.which("chromium") or shutil.which("chromium-browser")
                      or shutil.which("google-chrome"))
        options = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if executable:
            options["executable_path"] = executable
        # Without a system executable, Playwright uses its installed Chromium.
        browser = pw.chromium.launch(**options)
        def navigate(context, page, url: str, *, javascript: bool = True):
            if in_memory:
                return fixture_page(context, page, url, javascript=javascript)
            page.goto(url, wait_until="networkidle")
            return page

        try:
            if screenshots:
                screenshots.mkdir(parents=True, exist_ok=True)
            context = browser.new_context(viewport={"width": 1440, "height": 960}, color_scheme="light")
            problems, external = configure(context, base_url)
            page = context.new_page()
            page = navigate(context, page, base_url)
            ready(page)
            route_is(page, "start")
            for selector in ("header.app-header", "footer.app-footer", ".marinos-banner",
                             ".app-feedback", ".skip-link", "#app-status-message"):
                require(page.locator(selector).count() == 1, f"Expected exactly one {selector}")
            require(page.locator("#main").get_attribute("tabindex") == "-1", "Main lacks focus support")
            require(page.locator("#app-status-message").get_attribute("aria-live") == "polite",
                    "Live status region is missing")
            require(page.locator("#app-nav a").count() == 0,
                    "The header holds only the app's own tabs; About and Updates are in the footer")
            require(not page.locator("#menu-toggle").is_visible(), "An app with no tabs of its own has no Menu button")
            require(page.locator(".app-footer__list a").all_text_contents()
                    == ["About", "Security", "Accessibility", "Tech", "Updates"], "Footer links differ")
            require(page.locator(".app-footer__group .app-footer__app-name").evaluate("el => el.tagName") == "SPAN",
                    "Footer app name should remain plain text")
            require(page.locator(".app-icon svg").count() == 1, "App icon did not render")
            require(page.locator(".app-icon svg rect").count() == 0
                    and page.locator(".app-icon svg path").count() == 2,
                    "Marin Links icon differs from the expected Lucide link icon")
            home = page.locator(".app-title-row h1 > a.app-title__link[href='./']")
            require(home.count() == 1, "The app title is not the home link")
            require(page.locator(".app-title-row a[href='./']").count() == 1,
                    "Only the title text should link home (not the icon, subtitle, or status badge)")
            duplicates = page.evaluate("""() => {
              const ids = [...document.querySelectorAll('[id]')].map(el => el.id);
              return ids.filter((id, index) => ids.indexOf(id) !== index);
            }""")
            require(not duplicates, f"Duplicate rendered IDs: {duplicates}")
            no_overflow(page)
            if screenshots:
                page.screenshot(path=str(screenshots / "desktop-light.png"), full_page=True)

            page.locator(".app-footer__nav a[href='#about']").click()
            route_is(page, "about")
            require(page.locator("#about h2").count() == 1, "About heading duplicated")
            page.locator(".app-footer__nav a[href='#security']").click()
            route_is(page, "security")
            # The shell shows "Built for" (from marin.yml's audience) or the security profile label.
            page.locator("[data-security-content]").get_by_text(re.compile("Built for|Security profile")).first.wait_for()
            for control in SECURITY["publicSecurity"]["controls"]:
                page.locator("[data-security-content]").get_by_text(control).first.wait_for()
            page.locator(".app-footer__nav a[href='#accessibility']").click()
            route_is(page, "accessibility")
            require(page.locator("#accessibility h2").count() == 1, "Accessibility heading duplicated")
            page.locator(".app-footer__nav a[href='#updates']").click()
            route_is(page, "updates")
            # The pull request title links to GitHub, another site, so the shell adds its icon and "(external site)" (App Shell 2.20.0).
            pull = page.locator("[data-updates-list]").get_by_role("link", name="Shell integration smoke test (external site)", exact=True)
            pull.wait_for()
            require(pull.locator("svg[data-link-icon='end']").count() == 1, "Updates pull request link has the external icon")
            require(pull.get_attribute("target") is None, "Updates pull request link opens in the same tab")
            repo = page.locator("marin-app-info").get_attribute("repo")
            repo_name = repo.split("/")[-1]
            feed_requests = page.evaluate("window.__fixtureRequests") if in_memory else external
            require(any(urlsplit(url).path.endswith(f"/data/updates/{repo_name}.json") for url in feed_requests),
                    "Updates used the wrong repository")
            page.go_back()
            route_is(page, "accessibility")
            page.go_forward()
            route_is(page, "updates")

            page.locator(".marinos-menu__toggle").click()
            page.locator("#marinos-menu-panel").get_by_text("Smoke Test App", exact=True).wait_for()
            page.keyboard.press("Escape")
            require(page.locator("#marinos-menu-panel").is_hidden(), "Catalog menu did not close")
            require(page.locator(".marinos-menu__toggle").evaluate("el => el === document.activeElement"),
                    "Catalog Escape did not restore focus")

            for key in ("start", "about", "security", "accessibility", "updates"):
                page = navigate(context, page, f"{base_url}#{key}")
                ready(page)
                route_is(page, key)
            page = navigate(context, page, f"{base_url}#unknown-route")
            ready(page)
            route_is(page, "start")

            if not in_memory:
                page.goto(f"{base_url}?example=1#about", wait_until="networkidle")
                ready(page)
                page.evaluate("window.__homeNavigationSentinel = true")
                page.locator("a.app-title__link").click()
                page.wait_for_url(base_url)
                ready(page)
                route_is(page, "start")
                require(page.evaluate("window.__homeNavigationSentinel === undefined"),
                        "Identity navigation did not reload the document")
            # Exercise the actual first keyboard stop, then the skip-link target.
            page.keyboard.press("Tab")
            require(page.locator(".skip-link").evaluate("el => el === document.activeElement"),
                    "Skip link was not the first keyboard stop")
            page.keyboard.press("Enter")
            require(page.locator("#main").evaluate("el => el === document.activeElement"),
                    "Skip link did not focus the main landmark")
            require(not problems, f"Desktop browser errors: {problems}")
            context.close()

            for width, mode in ((390, "dark"), (320, "light")):
                mobile_context = browser.new_context(viewport={"width": width, "height": 844}, color_scheme=mode)
                mobile_problems, _ = configure(mobile_context, base_url)
                mobile = mobile_context.new_page()
                mobile = navigate(mobile_context, mobile, base_url)
                ready(mobile)
                route_is(mobile, "start")
                no_overflow(mobile)
                # An app with no tabs of its own has no Menu button and no empty navigation; the standard pages are in the footer.
                require(mobile.locator("#menu-toggle").is_hidden() and mobile.locator("#app-nav").is_hidden(),
                        "An app with no tabs of its own has no Menu button on a narrow screen")
                mobile.locator(".app-footer__nav a[href='#about']").click()
                route_is(mobile, "about")
                no_overflow(mobile)
                if screenshots:
                    mobile.screenshot(path=str(screenshots / f"mobile-{width}-{mode}.png"), full_page=True)
                require(not mobile_problems, f"Mobile browser errors: {mobile_problems}")
                mobile_context.close()

            disabled = browser.new_context(java_script_enabled=False)
            disabled_problems, _ = configure(disabled, base_url)
            page = disabled.new_page()
            page = navigate(disabled, page, base_url, javascript=False)
            require(page.locator("noscript .app-alert").is_visible(), "JavaScript-disabled message is missing")
            require(not disabled_problems, f"JavaScript-disabled errors: {disabled_problems}")
            disabled.close()
        finally:
            browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, help="Optional directory for review screenshots")
    parser.add_argument("--in-memory", action="store_true",
                        help="Component-only fallback: no HTTP asset-loading or home-navigation test")
    args = parser.parse_args()
    run(args.screenshots, args.in_memory)
    if args.in_memory:
        print("Browser component fixture checks: PASS")
        print("NOT TESTED in this mode: HTTP asset loading, defer timing, identity-link reload, and CSP enforcement.")
    else:
        print("Browser integration (local HTTP; external feed fixtures): PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
