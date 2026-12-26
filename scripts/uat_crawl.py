#!/usr/bin/env python3
"""uat_crawl.py — site crawler for a built lookout site (#191, extended by #206).

Usage: python3 scripts/uat_crawl.py [site_dir] [--no-browser] [--no-report]

Static checks (standard library, always run):
  links, fragments, header, cross_project, tabs, shared_tabs, size, placeholders
Browser checks (only when Playwright is installed; skipped otherwise): every tab page of every
target at 1440 and 390 px — console/page errors, one-line header, no horizontal scroll,
fragment targets visible, nav clicks keep the project.
Failures that belong to Fix B / Fix C are listed in the report marked "expected" with the ticket
that fixes them (EXPECTED_BROWSER below); they are never silently skipped.

Exit 1 on any static failure or any unexpected browser failure. Pure filesystem + optional
local headless browser on file:// URLs: no HTTP calls. When run as a script, writes a markdown
report to <repo>/vault/inbox/site-crawl-<date>.md.
"""
import datetime
import posixpath
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

TABS = ("features", "screens", "wiki", "diagrams", "map", "trace", "findings")
NON_PROJECT_DIRS = set(TABS) | {"assets", "notes", "go"}
MAX_PAGE_BYTES = 400 * 1024
PLACEHOLDERS = [re.compile(p) for p in (r"\[N\]", r"\[UAT url\]", r"\[value\]", r"\[YOUR")]
REPORT_LIMIT = 20

# Browser-check failures owned by another ticket: check name -> ticket that fixes it.
# Anything not listed here fails the run.
EXPECTED_BROWSER: dict[str, str] = {}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.text, self.ids = [], [], set()
        self.refresh = False
        self.header_html_nav: list[str] = []      # hrefs in <header> nav
        self.switcher_summary = ""                # aria-label of the switcher toggle
        self.outside_switcher: list[str] = []     # hrefs not inside the switcher menu
        self._skip = 0
        self._in_nav = 0
        self._in_switcher = 0
        self._in_header = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "refresh":
            self.refresh = True
        if tag == "header":
            self._in_header += 1
        if tag == "details" and "shell-projects" in (a.get("class") or ""):
            self._in_switcher = 1
        elif self._in_switcher and tag == "details":
            self._in_switcher += 1
        if tag == "summary" and self._in_switcher:
            self.switcher_summary = a.get("aria-label") or ""
        if tag == "nav" and self._in_header and "shell-nav" in (a.get("class") or ""):
            self._in_nav = 1
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for k in ("href", "src"):
            v = a.get(k)
            if v:
                self.links.append(v)
                if k == "href" and not self._in_switcher:
                    self.outside_switcher.append(v)
                if k == "href" and self._in_nav:
                    self.header_html_nav.append(v)

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == "header" and self._in_header:
            self._in_header -= 1
        if tag == "nav":
            self._in_nav = 0
        if tag == "details" and self._in_switcher:
            self._in_switcher -= 1

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def _parse(path: Path) -> _Page:
    p = _Page()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    return p


def _is_external(link: str) -> bool:
    u = urlparse(link)
    return bool(u.scheme or u.netloc or link.startswith(("mailto:", "javascript:", "data:")))


def _site_path(root: Path, page: Path, link: str):
    """Link -> site-relative posix path (file), or None for external/empty/escaping links."""
    link, _ = urldefrag(link)
    if not link or _is_external(link):
        return None
    path = unquote(urlparse(link).path)
    if path.startswith("/"):
        rel = posixpath.normpath(path.lstrip("/"))
    else:
        base = page.parent.relative_to(root).as_posix()
        rel = posixpath.normpath(posixpath.join(base, path))
    if rel.startswith(".."):
        return None
    if rel == ".":
        rel = ""
    if path.endswith("/") or (root / rel).is_dir():
        rel = posixpath.join(rel, "index.html")
    return rel


def _resolve(root: Path, page: Path, link: str):
    if not urldefrag(link)[0] or _is_external(link):
        return True
    rel = _site_path(root, page, link)
    return rel is not None and (root / rel).is_file()


def _resolve_legacy(root: Path, page: Path, link: str):
    """#191 resolver, behaviour unchanged for crawl(): resolves against the
    real filesystem, as the original crawler did."""
    link, _ = urldefrag(link)
    if not link or _is_external(link):
        return True
    path = unquote(urlparse(link).path)
    base = root if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve()
    if target.is_dir():
        target = target / "index.html"
    return target.is_file()


def crawl(root: Path):
    """Back-compat (#191): (broken links, placeholders). Behaviour unchanged;
    the stricter link check lives in static_checks()."""
    root = root.resolve()
    broken, placeholders = [], []
    for page in sorted(root.rglob("*.html")):
        p = _parse(page)
        rel = page.relative_to(root).as_posix()
        for link in p.links:
            if not _resolve_legacy(root, page, link):
                broken.append((rel, link))
        text = "".join(p.text)
        for rx in PLACEHOLDERS:
            if rx.search(text):
                placeholders.append((rel, rx.pattern))
    return broken, placeholders


def projects(root: Path) -> list[str]:
    return sorted(d.name for d in root.iterdir()
                  if d.is_dir() and d.name not in NON_PROJECT_DIRS and (d / "index.html").is_file())


def tab_pages(root: Path, project: str) -> list[str]:
    """The eight tab URLs of a project (site-relative)."""
    return [f"{project}/index.html"] + [f"{project}/{t}/index.html" for t in TABS]


STATIC_CHECKS = ("links", "fragments", "header", "cross_project", "tabs", "shared_tabs", "size",
                 "placeholders", "diagrams", "feature_lists", "overview_headings")

_SVG_BLOCK = re.compile(r"<svg\b[^>]*>.*?</svg>", re.S)


def diagram_failures(root: Path, rel: str) -> list[str]:
    """Geometry lint (diagram_lint, #268) on every option 6 diagram of a Map or Trace page."""
    parts = rel.split("/")
    if len(parts) < 3 or parts[-2] not in ("map", "trace") or parts[-1] == "index.html":
        return []
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import diagram_render
    html = (root / rel).read_text(encoding="utf-8", errors="replace")
    fails = []
    for svg in _SVG_BLOCK.findall(html):
        if 'class="band ' not in svg:
            continue
        fails += [f"{rel}: {f}" for f in diagram_render.lint_svg(svg)]
    return fails


_FEATURE_TAIL = re.compile(r'<a\b[^>]*?href="([a-z0-9][a-z0-9-]*)\.html"')


def feature_slugs(root: Path, proj: str) -> dict[str, set[str]]:
    """Feature slugs each of Features, Map and Trace lists for one project (#330)."""
    out: dict[str, set[str]] = {}
    f = root / proj / "features" / "index.html"
    if f.is_file():
        out["features"] = set(re.findall(r'<article class="ft-card" data-feature="([^"]+)"',
                                         f.read_text(encoding="utf-8", errors="replace")))
    for tab in ("map", "trace"):
        t = root / proj / tab / "index.html"
        if not t.is_file():
            continue
        html = t.read_text(encoding="utf-8", errors="replace")
        if "refresh" in html[:2000].lower() and "mp-area" not in html and "ts-pick" not in html:
            continue
        out[tab] = set(_FEATURE_TAIL.findall(html.split("mp-area-name", 1)[-1] if "mp-area-name" in html else html)) - {"index"}
    return out


def feature_list_failures(root: Path, proj: str) -> list[str]:
    got = feature_slugs(root, proj)
    if len(got) < 2:
        return []
    ref = got.get("features")
    if ref is None:
        return []
    fails = []
    for tab in ("map", "trace"):
        if tab in got and got[tab] != ref:
            fails.append(f"{proj}: {tab} lists {sorted(got[tab] ^ ref)} differently from Features")
    return fails


_HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1>", re.S)


def overview_heading_failures(root: Path, proj: str) -> list[str]:
    page = root / proj / "index.html"
    if not page.is_file():
        return []
    html = page.read_text(encoding="utf-8", errors="replace")
    html = re.sub(r"<(script|style|header|footer)\b.*?</\1>", "", html, flags=re.S)
    seen: dict[str, int] = {}
    for _, inner in _HEADING.findall(html):
        t = " ".join(re.sub(r"<[^>]+>", "", inner).split()).lower()
        if t:
            seen[t] = seen.get(t, 0) + 1
    return [f"{proj}/index.html: heading {t!r} appears {n} times" for t, n in seen.items() if n > 1]


def static_checks(root: Path) -> dict[str, list[str]]:
    root = root.resolve()
    res: dict[str, list[str]] = {k: [] for k in STATIC_CHECKS}
    projs = projects(root)
    parsed: dict[str, _Page] = {}
    for page in sorted(root.rglob("*.html")):
        rel = page.relative_to(root).as_posix()
        parsed[rel] = _parse(page)
        res["diagrams"] += diagram_failures(root, rel)
        if page.stat().st_size > MAX_PAGE_BYTES:
            res["size"].append(f"{rel}: {page.stat().st_size // 1024} KB > {MAX_PAGE_BYTES // 1024} KB")

    for rel, p in parsed.items():
        page = root / rel
        for link in p.links:
            if not _resolve(root, page, link):
                res["links"].append(f"{rel} -> {link}")
                continue
            base, frag = urldefrag(link)
            if frag and not _is_external(link):
                target = rel if not base else _site_path(root, page, link)
                if target in parsed and frag not in parsed[target].ids:
                    res["fragments"].append(f"{rel} -> {link}")
        text = "".join(p.text)
        for rx in PLACEHOLDERS:
            if rx.search(text):
                res["placeholders"].append(f"{rel}: {rx.pattern}")

        proj = rel.split("/")[0] if "/" in rel or rel.endswith("/index.html") else ""
        if proj in projs and rel != "index.html":
            if p.refresh:
                continue
            if f"current {proj}" not in p.switcher_summary:
                res["header"].append(f"{rel}: switcher says {p.switcher_summary!r}, want current {proj}")
            if not p.header_html_nav:
                res["header"].append(f"{rel}: no header nav")
            for h in p.header_html_nav:
                t = _site_path(root, page, h)
                if t is None or t.split("/")[0] != proj:
                    res["header"].append(f"{rel}: nav link {h} leaves {proj}")
            for h in p.outside_switcher:
                t = _site_path(root, page, h)
                if t and t.split("/")[0] in projs and t.split("/")[0] != proj:
                    res["cross_project"].append(f"{rel} -> {h}")

    for proj in projs:
        res["feature_lists"] += feature_list_failures(root, proj)
        res["overview_headings"] += overview_heading_failures(root, proj)
        for url in tab_pages(root, proj):
            if not (root / url).is_file():
                res["tabs"].append(f"missing {url}")
    for tab in TABS:
        rel = f"{tab}/index.html"
        if rel in parsed and not parsed[rel].refresh:
            res["shared_tabs"].append(f"{rel} is a shared page, not a redirect")
    return res


# ---- browser checks (optional) -------------------------------------------------------------

BROWSER_CHECKS = ("console_errors", "header_one_line", "no_hscroll", "fragment_visible",
                  "nav_keeps_project", "right_gap", "resync_panel", "diagram_fill", "text_overflow")
MAX_RIGHT_GAP = 120
MIN_DIAGRAM_FILL = 0.6
VIEWPORTS = (("1440", 1440, 900), ("1920", 1920, 1080), ("2150", 2150, 1700), ("390", 390, 844))

# Content must reach the right edge (the existing right_gap check) at every wide size.
_JS_FILL = """() => { const ps = [...document.querySelectorAll('[data-ref="map.viewer"], [data-ref="trace.viewer"]')]
  .filter(e => e.getBoundingClientRect().width > 0);
  return ps.map(p => { const pr = p.getBoundingClientRect();
    const svg = [...p.querySelectorAll('svg')].find(x => x.getBoundingClientRect().width > 0 && !x.closest('template'));
    const sr = svg ? svg.getBoundingClientRect() : {width: 0, height: 0};
    return {ref: p.getAttribute('data-ref'), fill: pr.width * pr.height ? (sr.width * sr.height) / (pr.width * pr.height) : 1}; }); }"""

_JS_OVERFLOW = """() => { const bad = [];
  document.querySelectorAll('main.content *, header.shell *').forEach(e => {
    if (e.closest('svg, template, [hidden], script, style, details:not([open]) > :not(summary)')) return;
    const cs = getComputedStyle(e);
    if (cs.display === 'inline' || cs.display === 'none' || cs.visibility === 'hidden') return;
    if (/(auto|scroll|hidden)/.test(cs.overflowX) && cs.overflowX !== 'visible' && e.scrollWidth <= e.clientWidth + 1) return;
    if (/(auto|scroll)/.test(cs.overflowX)) return;
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
    const range = document.createRange(); range.selectNodeContents(e);
    const t = range.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 1 || t.right > r.right + 1 || t.left < r.left - 1 || (cs.overflowX === 'hidden' && e.scrollHeight > e.clientHeight + 1))
      bad.push((e.className || e.tagName) + ': ' + e.textContent.trim().slice(0, 40)); });
  return bad.slice(0, 5); }"""


def playwright_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:
        return False


def browser_checks(root: Path) -> dict[str, list[str]] | None:
    """None when Playwright (or its browser) is unavailable."""
    if not playwright_available():
        return None
    from playwright.sync_api import sync_playwright
    root = root.resolve()
    res: dict[str, list[str]] = {k: [] for k in BROWSER_CHECKS}
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:
            return None
        for label, w, h in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h})
            for proj in projects(root):
                for url in tab_pages(root, proj):
                    if not (root / url).is_file() or _parse(root / url).refresh:
                        continue    # a redirect page: its target is crawled on its own
                    pg = ctx.new_page()
                    errs: list[str] = []
                    pg.on("console", lambda m, e=errs: m.type == "error" and e.append(m.text))
                    pg.on("pageerror", lambda x, e=errs: e.append(str(x)))
                    where = f"{url} @{label}"
                    pg.goto((root / url).as_uri())
                    pg.wait_for_load_state("load")
                    for e in errs:
                        if "URL scheme \"file\" is not supported" in e:
                            continue    # glossary.json is fetched by lookout.js; file:// cannot do that, a server can
                        res["console_errors"].append(f"{where}: {e[:200]}")
                    if w >= 1440:
                        one = pg.evaluate("""() => { const h = document.querySelector('header.shell');
                          if (!h) return true;
                          return h.getBoundingClientRect().height <= 80; }""")
                        if not one:
                            res["header_one_line"].append(where)
                    if w >= 1440 and re.search(r"/(map|trace)/[^/]+\.html$", url):
                        for d in pg.evaluate(_JS_FILL):
                            if d["fill"] < MIN_DIAGRAM_FILL:
                                res["diagram_fill"].append(f"{where}: {d['ref']} diagram fills {round(d['fill'] * 100)}% of its panel")
                    for t in pg.evaluate(_JS_OVERFLOW):
                        res["text_overflow"].append(f"{where}: {t}")
                    if w >= 1440:
                        gap = pg.evaluate("""() => { const m = document.querySelector('main.content');
                          if (!m) return 0; let r = 0;
                          m.querySelectorAll('*').forEach(e => { const b = e.getBoundingClientRect();
                            if (b.width > 0 && b.height > 0) r = Math.max(r, b.right); });
                          return window.innerWidth - r; }""")
                        if gap > MAX_RIGHT_GAP:
                            res["right_gap"].append(f"{where}: {round(gap)} px empty on the right")
                    if pg.query_selector("[data-resync-toggle]"):
                        pg.click("[data-resync-toggle]")
                        vis = pg.evaluate("""() => { const vp = [innerWidth, innerHeight];
                          const ok = s => { const e = document.querySelector(s); if (!e) return false;
                            const r = e.getBoundingClientRect();
                            return r.width > 0 && r.height > 0 && r.top >= 0 && r.left >= 0
                              && r.bottom <= vp[1] + 1 && r.right <= vp[0] + 1; };
                          return ok('#resync-panel .resync-title') && ok('#resync-panel .resync-close'); }""")
                        if not vis:
                            res["resync_panel"].append(where)
                        pg.keyboard.press("Escape")
                    if w <= 390 and pg.evaluate(
                            "() => document.documentElement.scrollWidth > window.innerWidth + 1"):
                        res["no_hscroll"].append(where)
                    frags = pg.evaluate("""() => [...document.querySelectorAll('a[href^="#"]')]
                        .map(a => a.getAttribute('href').slice(1)).filter(Boolean)""")
                    for f in sorted(set(frags)):
                        pg.goto((root / url).as_uri() + "#" + f)
                        ok = pg.evaluate("""(id) => { const e = document.getElementById(id);
                          if (!e) return false; const r = e.getBoundingClientRect();
                          return getComputedStyle(e).display !== 'none' && r.width > 0 && r.height > 0; }""", f)
                        if not ok:
                            res["fragment_visible"].append(f"{where}#{f}")
                    pg.goto((root / url).as_uri())
                    navs = pg.evaluate("""() => [...document.querySelectorAll('header.shell .shell-nav a')]
                        .map(a => a.getAttribute('href'))""")
                    for n in navs:
                        pg.goto((root / url).as_uri())
                        try:
                            pg.click(f'header.shell .shell-nav a[href="{n}"]')
                            pg.wait_for_load_state("load")
                        except Exception as ex:
                            res["nav_keeps_project"].append(f"{where}: click {n}: {str(ex)[:80]}")
                            continue
                        if f"/{proj}/" not in pg.url:
                            res["nav_keeps_project"].append(f"{where}: {n} -> {pg.url}")
                    pg.close()
            ctx.close()
        browser.close()
    return res


# ---- report --------------------------------------------------------------------------------

def _section(name: str, fails: list[str], note: str = "") -> list[str]:
    out = [f"## {name} — {len(fails)} failure(s){note}"]
    out += [f"- {f}" for f in fails[:REPORT_LIMIT]]
    if len(fails) > REPORT_LIMIT:
        out.append(f"- … and {len(fails) - REPORT_LIMIT} more")
    return out + [""]


def build_report(root: Path, static: dict, browser: dict | None, date: str) -> str:
    lines = [f"# Site crawl {date}", "", f"Site: `{root}`", "", "## Counts per check", "",
             "| check | kind | failures |", "|---|---|---|"]
    for k in STATIC_CHECKS:
        lines.append(f"| {k} | static | {len(static[k])} |")
    if browser is None:
        lines.append("| (all) | browser | skipped: Playwright not installed |")
    else:
        for k in BROWSER_CHECKS:
            tag = f" (expected: {EXPECTED_BROWSER[k]})" if k in EXPECTED_BROWSER else ""
            lines.append(f"| {k} | browser | {len(browser[k])}{tag} |")
    lines.append("")
    for k in STATIC_CHECKS:
        lines += _section(k, static[k])
    for k in BROWSER_CHECKS if browser else ():
        note = f" — expected, fixed by {EXPECTED_BROWSER[k]}" if k in EXPECTED_BROWSER and browser[k] else ""
        lines += _section(k, browser[k], note)
    return "\n".join(lines) + "\n"


def run(root: Path, use_browser: bool = True):
    static = static_checks(root)
    browser = browser_checks(root) if use_browser else None
    failed = any(static[k] for k in STATIC_CHECKS)
    if browser:
        failed = failed or any(browser[k] for k in BROWSER_CHECKS if k not in EXPECTED_BROWSER)
    return static, browser, failed


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    repo = Path(__file__).resolve().parent.parent
    root = Path(args[0]) if args else repo / "site"
    static, browser, failed = run(root, "--no-browser" not in argv)
    for k in STATIC_CHECKS:
        for f in static[k][:REPORT_LIMIT]:
            print(f"{k}  {f}")
    print(", ".join(f"{len(static[k])} {k}" for k in STATIC_CHECKS))
    if browser is None:
        print("browser checks skipped (Playwright not installed)")
    else:
        for k in BROWSER_CHECKS:
            exp = " (expected: %s)" % EXPECTED_BROWSER[k] if k in EXPECTED_BROWSER else ""
            print(f"browser {k}: {len(browser[k])}{exp}")
    if "--no-report" not in argv:
        date = datetime.date.today().isoformat()
        out = repo / "vault" / "inbox" / f"site-crawl-{date}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(build_report(root.resolve(), static, browser, date), encoding="utf-8")
        print(f"report: {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
