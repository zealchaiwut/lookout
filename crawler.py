"""crawler.py — read-only page crawler for a running UAT app (#288).

Starts at the start page, follows menu links, links and tabs, adds routes known from the code
index, and records per page: path, title, how to reach it, status, load time, console errors,
sideways scroll at 390 px and the API calls made. Reports code routes no menu reaches and menu
links with no route. Every request except GET/HEAD/OPTIONS is blocked in the browser.

The browser sits behind a small driver (callable(path, width) -> dict) so tests use recorded
data. The Playwright driver is the only part that touches a browser; it is imported lazily.
"""
import time
from urllib.parse import urldefrag, urlparse

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
LOAD_TIMEOUT_S = 15
PHONE = (390, 844)
DESKTOP = (1440, 900)
MAX_PAGES = 60


def allow_request(method: str) -> bool:
    return (method or "").upper() in SAFE_METHODS


def guard(route, blocked=None):
    """Playwright route handler: continue safe methods, abort everything else."""
    req = route.request
    if allow_request(req.method):
        route.continue_()
    else:
        if blocked is not None:
            blocked.append((req.method, req.url))
        route.abort()


def _norm(href, base_path="/"):
    """Same-site path for an href, or None for external / non-navigation links."""
    if not href:
        return None
    href, _ = urldefrag(href.strip())
    if not href or href.startswith(("mailto:", "tel:", "javascript:")):
        return None
    u = urlparse(href)
    if u.scheme or u.netloc:
        return None  # callers pass same-origin hrefs as paths; absolute ones are external
    path = u.path or base_path
    if not path.startswith("/"):
        path = base_path.rsplit("/", 1)[0] + "/" + path
    return path + (("?" + u.query) if u.query else "")


def _record(driver, path, how):
    desk = driver(path, DESKTOP[0])
    phone = driver(path, PHONE[0])
    status = desk.get("status")
    page = {
        "path": path,
        "title": desk.get("title", ""),
        "how": how,
        "status": status,
        "load_ms": desk.get("load_ms"),
        "result": "still loading" if desk.get("loading") else ("ok" if (status or 0) < 400 else "error"),
        "console_errors": sorted(set(desk.get("console_errors") or [])),
        "overflow_390": max(int(phone.get("overflow_px") or 0), 0),
        "api_calls": sorted(set(desk.get("api_calls") or [])),
    }
    return page, desk.get("links") or []


def crawl(driver, start="/", code_routes=(), max_pages=MAX_PAGES):
    """Walk from `start`, following menu links, links and tabs. driver(path, width) -> dict with
    title, status, load_ms, loading, console_errors, overflow_px, api_calls, links
    [{href, text, kind}] (kind: menu|link|tab). Routes known from the code that the walk did not
    reach are then visited directly and marked how == "code" (they are the unreachable ones).
    Returns {"pages", "unreachable_routes", "dead_links"}."""
    code_routes = [r for r in code_routes if "{" not in r]
    queue, seen, pages = [(start, "start")], set(), []
    while queue and len(pages) < max_pages:
        path, how = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        page, links = _record(driver, path, how)
        pages.append(page)
        for ln in links:
            t = _norm(ln.get("href"), path)
            if t and t not in seen:
                label = (ln.get("text") or t).strip()[:40]
                queue.append((t, f"{ln.get('kind', 'link')} \"{label}\" on {path}"))
    for r in code_routes:
        if r not in seen and len(pages) < max_pages:
            seen.add(r)
            pages.append(_record(driver, r, "code")[0])
    unreachable, dead = reconcile_how(pages, code_routes)
    return {"pages": pages, "unreachable_routes": unreachable, "dead_links": dead}


def reconcile_how(pages, code_routes):
    """-> (code routes no menu or link reaches, walked links that answered with an error)."""
    unreachable = sorted(p["path"] for p in pages if p["how"] == "code" and (p.get("status") or 0) < 400)
    dead = [{"path": p["path"], "how": p["how"], "status": p.get("status")}
            for p in pages if p["how"] not in ("start", "code") and (p.get("status") or 0) >= 400]
    return unreachable, dead


def playwright_driver(base_url, auth=None, load_timeout_s=LOAD_TIMEOUT_S, blocked=None):
    """-> (driver, close). Read-only: non-GET/HEAD/OPTIONS requests are aborted in the browser."""
    from playwright.sync_api import sync_playwright  # lazy: optional dependency
    pw = sync_playwright().start()
    browser = pw.chromium.launch()
    auth = auth or {}

    def open_page(path, width):
        ctx = browser.new_context(viewport={"width": width, "height": 844},
                                  storage_state=auth.get("storage_state"),
                                  http_credentials=auth.get("http_credentials"),
                                  service_workers="block")
        try:
            if auth.get("cookies"):
                ctx.add_cookies(auth["cookies"])
            ctx.route("**/*", lambda r: guard(r, blocked))
            pg = ctx.new_page()
            errs, api = [], []
            pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
            pg.on("request", lambda r: api.append(f"{r.method} {urlparse(r.url).path}")
                  if "/api" in urlparse(r.url).path else None)
            t0 = time.monotonic()
            resp, loading = None, False
            try:
                resp = pg.goto(base_url.rstrip("/") + path, timeout=load_timeout_s * 1000,
                               wait_until="domcontentloaded")
                pg.wait_for_load_state("networkidle", timeout=load_timeout_s * 1000)
            except Exception as e:
                loading = "imeout" in str(e)
                if not loading and resp is None:
                    return {"status": None, "title": "", "load_ms": None, "loading": False,
                            "console_errors": [str(e)[:160]], "overflow_px": 0, "api_calls": [], "links": []}
            load_ms = int((time.monotonic() - t0) * 1000)
            links = pg.evaluate("""() => [...document.querySelectorAll('a[href],[role=tab][data-href]')]
              .filter(e => e.offsetParent !== null || e.closest('nav,header'))
              .map(e => ({href: e.getAttribute('href') || e.dataset.href, text: (e.innerText||'').trim(),
                          kind: e.closest('nav,header') ? 'menu' : (e.getAttribute('role') === 'tab' ? 'tab' : 'link')}))""")
            base_host = urlparse(base_url).netloc
            links = [l for l in links if not (l["href"] or "").startswith("http")
                     or urlparse(l["href"]).netloc == base_host]
            for l in links:
                if (l["href"] or "").startswith("http"):
                    l["href"] = urlparse(l["href"]).path
            return {"status": resp.status if resp else None, "title": pg.title(), "load_ms": load_ms,
                    "loading": loading, "console_errors": errs,
                    "overflow_px": pg.evaluate("document.documentElement.scrollWidth - innerWidth"),
                    "api_calls": api, "links": links}
        finally:
            ctx.close()

    def close():
        browser.close()
        pw.stop()
    return open_page, close
