"""capture.py — screenshot capture engine (#184).

For a target with a `uat:` block in targets.yaml, resolve routes (screens map
for `routes: auto`, plus explicit routes), fill path parameters from
`uat.samples`, open each route headless at desktop and phone sizes, and store
PNGs + a screens.json manifest under
vault/projects/<project>/screens/<timestamp>/<viewport>/<route-slug>.png.

uat block:
  base_url: http://localhost:3000
  routes: auto | [list]      # auto = derive from the code index screens map
  extra_routes: [/plans/{plan_id}]   # explicit routes added to auto
  pages_root: frontend/pages # stripped from screen paths when deriving routes
  samples: {plan_id: 42}

Playwright is imported lazily inside `playwright_shooter` only.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).parent
VIEWPORTS = {"desktop": (1440, 900), "phone": (390, 844)}
_PARAM = re.compile(r"\{(\w+)\}|\[(\w+)\]|:(\w+)")


class CaptureRefused(Exception):
    pass


def _load_cfg(target, targets_yaml):
    import yaml
    data = yaml.safe_load(Path(targets_yaml).read_text()) or {}
    return data, (data.get("targets") or {}).get(target) or {}


def production_hosts(data, cfg) -> set:
    hosts = set()
    for src in (data, cfg):
        for h in src.get("production_hosts") or []:
            hosts.add(str(h).lower())
        pu = src.get("production_url")
        if pu:
            hosts.add((urlparse(pu).hostname or str(pu)).lower())
    return {h.split("://")[-1].split("/")[0].split(":")[0] for h in hosts}


def check_allowed(data, cfg):
    """Return the uat block or raise CaptureRefused."""
    uat = cfg.get("uat")
    if not uat or not uat.get("base_url"):
        raise CaptureRefused("target has no uat block with base_url")
    host = (urlparse(uat["base_url"]).hostname or "").lower()
    if host in production_hosts(data, cfg):
        raise CaptureRefused(f"base_url host {host} is a production host")
    return uat


def route_slug(route: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", route.lower()).strip("-")
    return s or "index"


def _screen_route(screen: str, root: str) -> str:
    p = screen
    if root and p.startswith(root.strip("/") + "/"):
        p = p[len(root.strip("/")) + 1:]
    return "/" + p.lstrip("/")


def resolve_routes(uat: dict, index: dict | None) -> list:
    routes = []
    spec = uat.get("routes", "auto")
    if spec == "auto":
        for s in (index or {}).get("screens") or []:
            routes.append(_screen_route(s["screen"], uat.get("pages_root", "")))
    else:
        routes.extend(spec or [])
    routes.extend(uat.get("extra_routes") or [])
    seen, out = set(), []
    for r in routes:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def fill_params(route: str, samples: dict):
    """-> (url_path, None) or (None, missing_param_name)."""
    samples = samples or {}
    for m in _PARAM.finditer(route):
        name = next(g for g in m.groups() if g)
        if name not in samples:
            return None, name
    return _PARAM.sub(lambda m: str(samples[next(g for g in m.groups() if g)]), route), None


def playwright_shooter(url: str, width: int, height: int) -> bytes:
    from playwright.sync_api import sync_playwright  # lazy: optional dependency
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(url, wait_until="networkidle")
            return page.screenshot(full_page=True)
        finally:
            browser.close()


def capture(target, vault=None, targets_yaml=None, shooter=None, index=None, now=None):
    vault = Path(vault or REPO_ROOT / "vault")
    data, cfg = _load_cfg(target, targets_yaml or REPO_ROOT / "targets.yaml")
    uat = check_allowed(data, cfg)
    if index is None:
        import feature_catalog
        index = feature_catalog.latest_code_index(vault, target)
    shooter = shooter or playwright_shooter
    stamp = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H-%M-%SZ")
    out = vault / "projects" / target / "screens" / stamp
    base = uat["base_url"].rstrip("/")
    entries = []
    for route in resolve_routes(uat, index):
        path, missing = fill_params(route, uat.get("samples"))
        for vp, (w, h) in VIEWPORTS.items():
            e = {"route": route, "screen": None, "viewport": vp,
                 "status": "captured", "reason": None, "size": None, "sha256": None}
            if missing:
                e.update(status="not captured", reason=f"missing sample for parameter {missing}")
            else:
                try:
                    png = shooter(base + path, w, h)
                    f = out / vp / f"{route_slug(path)}.png"
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(png)
                    e.update(screen=str(f.relative_to(out)), size=len(png),
                             sha256=hashlib.sha256(png).hexdigest())
                except Exception as exc:  # one bad route must not abort the run
                    e.update(status="not captured", reason=f"{type(exc).__name__}: {exc}")
            entries.append(e)
    out.mkdir(parents=True, exist_ok=True)
    (out / "screens.json").write_text(json.dumps(entries, indent=2))
    return out, entries


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target")
    ap.add_argument("--vault")
    ap.add_argument("--targets-yaml")
    a = ap.parse_args(argv)
    try:
        out, entries = capture(a.target, a.vault, a.targets_yaml)
    except CaptureRefused as e:
        print(f"capture refused: {e}", file=sys.stderr)
        return 2
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
