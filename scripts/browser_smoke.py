#!/usr/bin/env python3
"""browser_smoke.py — headless-Chromium smoke test of the Map page and the system diagram (#246).

Usage: python3 scripts/browser_smoke.py [--vault DIR] [--project perf-coach] [--out DIR]

Renders the site from the real vault into a temp dir, opens <project>/map/index.html and
<project>/diagrams/system.html at 1440 and 390 px and fails per page on: console errors,
uncaught exceptions, a blank/empty SVG, text under 11 px, or any non-file/data request.
If the vault has no code_index snapshot for the project, the system page fails with a clear
message (never a silent pass). Screenshots go to docs/qa/<date>/ and are printed.
Needs Playwright (optional dev dependency: requirements-dev.txt); no HTTP, file:// only.
Exit 0 pass, 1 any page failure, 2 Playwright/browser unavailable.
"""
import argparse
import datetime
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
VIEWPORTS = (("1440", 1440, 900), ("390", 390, 844))
MIN_FONT_PX = 11
PAGES = {"map": "{p}/map/index.html", "system": "{p}/diagrams/system.html"}

JS_SVG = """() => [...document.querySelectorAll('svg')].filter(s => !s.closest('[hidden]'))
  .map(s => { const b = s.getBoundingClientRect();
    return {w: b.width, h: b.height, kids: s.querySelectorAll('path,rect,circle,line,text,polygon,use,ellipse,g').length}; })"""
JS_SMALL = """(min) => { const out = [], seen = new Set();
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode; if (!n.textContent.trim()) continue;
    const e = n.parentElement; if (!e || seen.has(e)) continue; seen.add(e);
    const cs = getComputedStyle(e);
    if (['SCRIPT','STYLE','NOSCRIPT'].includes(e.tagName) || cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) continue;
    let px = parseFloat(cs.fontSize);
    const svg = e.closest('svg');
    if (svg && svg.viewBox && svg.viewBox.baseVal && svg.viewBox.baseVal.width) {
      px = px * (svg.getBoundingClientRect().width / svg.viewBox.baseVal.width); }
    if (px < min - 0.01) out.push(n.textContent.trim().slice(0, 40) + ' (' + px.toFixed(1) + 'px)'); }
  return out.slice(0, 5); }"""


def has_code_index(vault: Path, project: str) -> bool:
    raw = Path(vault) / "projects" / project / "raw"
    return raw.is_dir() and any((d / "code_index.json").is_file() for d in raw.iterdir())


def evaluate_svgs(svgs: list[dict]) -> list[str]:
    """Problems for a list of {w,h,kids} svg measurements; a page with no SVG is a problem."""
    if not svgs:
        return ["no SVG on page"]
    bad = [s for s in svgs if s["w"] < 1 or s["h"] < 1 or s["kids"] == 0]
    return [f"blank/empty SVG ({len(bad)} of {len(svgs)})"] if bad else []


def is_network(url: str) -> bool:
    return not url.startswith(("file:", "data:", "blob:", "about:"))


def render(vault: Path, out: Path) -> None:
    import render_site
    render_site.generate_site(Path(vault), Path(out))


def check_page(browser, site: Path, rel: str, shots: Path, name: str) -> list[str]:
    fails: list[str] = []
    if not (site / rel).is_file():
        return [f"{rel}: page was not generated"]
    for label, w, h in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        pg = ctx.new_page()
        errs: list[str] = []
        pg.on("console", lambda m, e=errs: m.type == "error" and e.append(f"console error: {m.text[:160]}"))
        pg.on("pageerror", lambda x, e=errs: e.append(f"uncaught exception: {str(x)[:160]}"))
        pg.on("request", lambda r, e=errs: is_network(r.url) and e.append(f"network request: {r.url[:120]}"))
        pg.goto((site / rel).as_uri())
        pg.wait_for_load_state("load")
        where = f"@{label}"
        fails += [f"{where} {e}" for e in errs]
        svgs = pg.evaluate(JS_SVG)
        fails += [f"{where} {p}" for p in evaluate_svgs(svgs)]
        small = pg.evaluate(JS_SMALL, MIN_FONT_PX)
        if small:
            fails.append(f"{where} text under {MIN_FONT_PX}px: " + "; ".join(small))
        pg.screenshot(path=str(shots / f"{name}-{label}.png"), full_page=True)
        ctx.close()
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(REPO / "vault"))
    ap.add_argument("--project", default="perf-coach")
    ap.add_argument("--out", default=None, help="screenshot dir (default docs/qa/<date>)")
    a = ap.parse_args(argv)
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("SKIP: Playwright not installed (pip install -r requirements-dev.txt; playwright install chromium)")
        return 2
    shots = Path(a.out) if a.out else REPO / "docs" / "qa" / datetime.date.today().isoformat()
    shots.mkdir(parents=True, exist_ok=True)
    results: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory(prefix="lookout-smoke-") as tmp:
        site = Path(tmp) / "site"
        render(Path(a.vault), site)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                for name, tpl in PAGES.items():
                    rel = tpl.format(p=a.project)
                    if name == "system" and not has_code_index(Path(a.vault), a.project):
                        results[name] = [f"no code_index snapshot for {a.project} in "
                                         f"{a.vault}/projects/{a.project}/raw — system diagram cannot be built"]
                        continue
                    results[name] = check_page(browser, site, rel, shots, name)
                browser.close()
        except Exception as e:  # browser binary missing etc.
            print(f"SKIP: cannot launch Chromium ({e})")
            return 2
    for name, fails in results.items():
        print(f"{'FAIL' if fails else 'PASS'} {name}")
        for f in fails:
            print(f"  - {f}")
    print("screenshots:")
    for p in sorted(shots.glob("*.png")):
        print(f"  {p}")
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
