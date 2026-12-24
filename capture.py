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
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).parent
VIEWPORTS = {"desktop": (1440, 900), "phone": (390, 844)}
_PARAM = re.compile(r"\{(\w+)\}|\[(\w+)\]|:(\w+)")


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
DEFAULT_PRODUCTION_PORTS = [8000]   # PRD runs on :8000; UAT apps use other ports
TEST_ACCOUNT_PREFIX = "lookout-"    # only the dedicated lookout-* test accounts may be used
NOT_RUNNING = "not running"


class CaptureRefused(Exception):
    pass


class SessionExpired(Exception):
    """A page redirected to the login page: the saved session is no longer valid."""


class LoginFailed(Exception):
    pass


def _login_cfg(uat):
    return uat.get("login") or {}


def _login_path(uat):
    return _login_cfg(uat).get("login_path") or "/login"


def session_file(uat, target, repo_root=None):
    root = Path(repo_root or REPO_ROOT)
    rel = _login_cfg(uat).get("session") or f"vault/.auth/{target}.json"
    return root / rel.replace("<project>", target)


def session_expiry(path):
    """Earliest future-facing expiry (ISO string) among persistent cookies, or None."""
    try:
        cookies = json.loads(Path(path).read_text()).get("cookies") or []
    except (OSError, ValueError):
        return None
    exp = [c["expires"] for c in cookies if c.get("expires", -1) and c["expires"] > 0]
    if not exp:
        return None
    return dt.datetime.fromtimestamp(min(exp), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def http_login_poster(url, token):
    """POST the token (Bearer header, as perf-coach's /auth/test-login requires) to the
    test-login URL; return cookies [{name, value, url}] (in memory only)."""
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps({"token": token}).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + token}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        out = []
        for h in r.headers.get_all("Set-Cookie") or []:
            nv = h.split(";", 1)[0]
            if "=" in nv:
                n, v = nv.split("=", 1)
                out.append({"name": n.strip(), "value": v.strip(), "url": url})
        if not out:
            raise LoginFailed("test login returned no session cookie")
        return out


def resolve_auth(target, uat, env=None, poster=None, repo_root=None):
    """Login order: 1) token env var -> test login, 2) saved session, 3) needs_login.

    -> {"state": "token"|"session"|"needs_login", "cookies"|"storage_state", "expires", "label"}
    The token value is never stored in the result or logged.
    """
    env = os.environ if env is None else env
    cfg = _login_cfg(uat)
    pw_env = cfg.get("password_env")
    if pw_env and env.get(pw_env):  # shared-password HTTP Basic (viral-radar); memory only
        return {"state": "token", "http_credentials": {"username": cfg["account"],
                                                       "password": env[pw_env]},
                "expires": None, "label": f"{cfg['account']} via shared password"}
    token_env = cfg.get("token_env")
    token = env.get(token_env) if token_env else None
    if token and cfg.get("test_login_path"):
        url = uat["base_url"].rstrip("/") + cfg["test_login_path"]
        try:
            cookies = (poster or http_login_poster)(url, token)
            return {"state": "token", "cookies": cookies, "expires": None,
                    "label": f"{cfg.get('account') or 'test athlete'} via token"}
        except Exception as exc:  # fall through to the saved session; never echo the token
            print(f"test login failed ({type(exc).__name__}); trying saved session", file=sys.stderr)
    sf = session_file(uat, target, repo_root)
    if sf.is_file():
        exp = session_expiry(sf)
        return {"state": "session", "storage_state": str(sf), "expires": exp,
                "label": "saved session" + (f", expires {exp}" if exp else "")}
    return {"state": "needs_login", "expires": None, "label": "needs login"}


def signin_state(target, targets_yaml=None, env=None, repo_root=None):
    """Sign-in state for the Resync panel, without logging in."""
    data, cfg = _load_cfg(target, targets_yaml or REPO_ROOT / "targets.yaml")
    uat = check_allowed(data, cfg)
    c = _login_cfg(uat)
    env = os.environ if env is None else env
    if (c.get("token_env") and env.get(c["token_env"]) and c.get("test_login_path")) \
            or (c.get("password_env") and env.get(c["password_env"])):
        return {"state": "token", "expires": None,
                "label": f"{c.get('account') or 'test athlete'} via {'password' if c.get('password_env') else 'token'}"}
    sf = session_file(uat, target, repo_root)
    if sf.is_file():
        exp = session_expiry(sf)
        return {"state": "session", "expires": exp,
                "label": "saved session" + (f", expires {exp}" if exp else "")}
    return {"state": "needs_login", "expires": None, "label": "needs login"}


def playwright_login(url, login_path, out_file):
    """Visible installed-Chrome window; wait for a logged-in page or window close; save state."""
    from playwright.sync_api import sync_playwright  # lazy
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=False)
        try:
            ctx = browser.new_context()
            page = ctx.new_page()
            page.goto(url.rstrip("/") + login_path)
            try:
                page.wait_for_url(lambda u: urlparse(u).path.rstrip("/") != login_path.rstrip("/"),
                                  timeout=0)
            except Exception:  # window closed
                pass
            state = ctx.storage_state()
        finally:
            try:
                browser.close()
            except Exception:
                pass
    return state


def login(target, targets_yaml=None, repo_root=None, runner=None):
    """`lookout login <project>`: interactive login, saves storage state with mode 600."""
    data, cfg = _load_cfg(target, targets_yaml or REPO_ROOT / "targets.yaml")
    uat = check_allowed(data, cfg)
    sf = session_file(uat, target, repo_root)
    state = (runner or playwright_login)(uat["base_url"], _login_path(uat), sf)
    if not state or not (state.get("cookies") or state.get("origins")):
        raise LoginFailed("no session captured; window closed before login")
    sf.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(sf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(state, f)
    os.chmod(sf, 0o600)
    return sf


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
    u = urlparse(uat["base_url"])
    host = (u.hostname or "").lower()
    if host in production_hosts(data, cfg):
        raise CaptureRefused(f"base_url host {host} is a production host")
    ports = data.get("production_ports", DEFAULT_PRODUCTION_PORTS)
    if host in LOCAL_HOSTS and u.port in {int(p) for p in ports or []}:
        raise CaptureRefused(f"base_url port {u.port} is a production port")
    lg = _login_cfg(uat)
    if lg:
        acct = str(lg.get("account") or "")
        if acct and not acct.startswith(TEST_ACCOUNT_PREFIX):
            raise CaptureRefused(
                f"login account must be a dedicated test account ({TEST_ACCOUNT_PREFIX}*), not the owner's")
    return uat


def http_prober(url, timeout=3):
    """True when something answers at url (any HTTP status). Never raises."""
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=timeout).close()
        return True
    except urllib.error.HTTPError:
        return True  # 401/404/... still means the app is up
    except Exception:
        return False


def last_capture_date(vault, target):
    """Stamp (ISO date-time label) of the newest capture, or None."""
    sd = Path(vault) / "projects" / target / "screens"
    if not sd.is_dir():
        return None
    for d in sorted((d for d in sd.iterdir() if d.is_dir()), key=lambda d: d.name, reverse=True):
        if (d / "screens.json").is_file():
            t = _stamp_time(d.name)
            return t.strftime("%Y-%m-%d") if t else d.name
    return None


def _status_file(vault, target):
    return Path(vault) / "projects" / target / "screens-status.json"


def read_run_status(vault, target):
    """-> {"status": "not running", "last_capture": date|None, "checked": iso} or None when up."""
    try:
        d = json.loads(_status_file(vault, target).read_text())
    except (OSError, ValueError):
        return None
    return d if d.get("status") == NOT_RUNNING else None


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


KEEP_CAPTURES = 10
DEFAULT_THRESHOLD_PCT = 0.5
_STAMP_FMT = "%Y-%m-%dT%H-%M-%SZ"


def _stamp_time(stamp):
    try:
        return dt.datetime.strptime(stamp, _STAMP_FMT).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def diff_images(old: bytes, new: bytes):
    """-> (diff_pct, bbox [x0,y0,x1,y1] | None). Pixels differ if any channel differs.

    Different dimensions count as 100% changed. Undecodable bytes fall back to a byte compare.
    """
    if old == new:
        return 0.0, None
    try:
        import io
        from PIL import Image, ImageChops
        a = Image.open(io.BytesIO(old)).convert("RGB")
        b = Image.open(io.BytesIO(new)).convert("RGB")
    except Exception:
        return 100.0, None
    if a.size != b.size:
        return 100.0, [0, 0, max(a.width, b.width), max(a.height, b.height)]
    r, g, bl = ImageChops.difference(a, b).split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v else 0)
    bbox = mask.getbbox()
    if not bbox:
        return 0.0, None
    return mask.histogram()[255] * 100.0 / (a.width * a.height), list(bbox)


def _previous_capture(screens_dir: Path, stamp: str, route: str, viewport: str):
    """Newest earlier capture of route+viewport -> (stamp, png path) or None."""
    if not screens_dir.is_dir():
        return None
    for d in sorted((d for d in screens_dir.iterdir() if d.is_dir() and d.name < stamp),
                    key=lambda d: d.name, reverse=True):
        try:
            entries = json.loads((d / "screens.json").read_text())
        except (OSError, ValueError):
            continue
        for e in entries:
            if e.get("route") == route and e.get("viewport") == viewport and e.get("screen") \
                    and (d / e["screen"]).is_file():
                return d.name, d / e["screen"]
    return None


def commits_between(project_dir: Path, t0, t1) -> list:
    """History events (history.json) with t0 < timestamp <= t1."""
    try:
        events = json.loads((project_dir / "history.json").read_text()).get("project", [])
    except (OSError, ValueError, AttributeError):
        return []
    out = []
    for ev in events:
        try:
            ts = dt.datetime.fromisoformat(str(ev["timestamp"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=dt.timezone.utc)
        if t0 < ts <= t1:
            out.append({k: ev.get(k) for k in ("commit", "title", "timestamp", "issues", "pr")})
    return out


def prune_captures(screens_dir: Path, keep: int = KEEP_CAPTURES) -> int:
    """Keep the newest `keep` captured PNGs per route+viewport; delete the rest. -> deleted count."""
    seen, removed = {}, 0
    for d in sorted((d for d in screens_dir.iterdir() if d.is_dir()), key=lambda d: d.name,
                    reverse=True) if screens_dir.is_dir() else []:
        mf = d / "screens.json"
        try:
            entries = json.loads(mf.read_text())
        except (OSError, ValueError):
            continue
        dirty = False
        for e in entries:
            if not e.get("screen") or e.get("pruned"):
                continue
            k = (e.get("route"), e.get("viewport"))
            seen[k] = seen.get(k, 0) + 1
            if seen[k] > keep:
                f = d / e["screen"]
                if f.is_file():
                    f.unlink()
                    removed += 1
                e["pruned"] = True
                dirty = True
        if dirty:
            mf.write_text(json.dumps(entries, indent=2))
    return removed


def playwright_shooter(url: str, width: int, height: int, auth=None) -> bytes:
    from playwright.sync_api import sync_playwright  # lazy: optional dependency
    auth = auth or {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            ctx = browser.new_context(viewport={"width": width, "height": height},
                                      storage_state=auth.get("storage_state"),
                                      http_credentials=auth.get("http_credentials"))
            if auth.get("cookies"):
                ctx.add_cookies(auth["cookies"])
            page = ctx.new_page()
            page.goto(url, wait_until="networkidle")
            lp = auth.get("login_path")
            if lp and urlparse(page.url).path.rstrip("/") == lp.rstrip("/") \
                    and urlparse(url).path.rstrip("/") != lp.rstrip("/"):
                raise SessionExpired("redirected to login page")
            return page.screenshot(full_page=True)
        finally:
            browser.close()


def capture(target, vault=None, targets_yaml=None, shooter=None, index=None, now=None,
            env=None, poster=None, repo_root=None, progress=None, viewports=None, prober=None):
    vault = Path(vault or REPO_ROOT / "vault")
    data, cfg = _load_cfg(target, targets_yaml or REPO_ROOT / "targets.yaml")
    uat = check_allowed(data, cfg)
    sf = _status_file(vault, target)
    last = last_capture_date(vault, target)
    # Probe the live app only on the real path; an injected shooter (tests) skips it.
    probe = prober or (http_prober if shooter is None else None)
    if probe and not probe(uat["base_url"]):
        # App is down: keep the previous capture untouched and record why.
        reason = f"{NOT_RUNNING}; last capture {last or 'never'}"
        sf.parent.mkdir(parents=True, exist_ok=True)
        sf.write_text(json.dumps({"status": NOT_RUNNING, "last_capture": last, "reason": reason,
                                  "checked": (now or dt.datetime.now(dt.timezone.utc)).isoformat()}))
        return None, [{"route": None, "screen": None, "viewport": None, "status": NOT_RUNNING,
                       "reason": reason, "last_capture": last}]
    if sf.is_file():
        sf.unlink()
    if index is None:
        import feature_catalog
        index = feature_catalog.latest_code_index(vault, target)
    shooter = shooter or playwright_shooter
    stamp = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H-%M-%SZ")
    project_dir = vault / "projects" / target
    screens_dir = project_dir / "screens"
    out = screens_dir / stamp
    now_t = _stamp_time(stamp)
    try:
        threshold = float(uat.get("change_threshold_pct", DEFAULT_THRESHOLD_PCT))
    except (TypeError, ValueError):
        threshold = DEFAULT_THRESHOLD_PCT
    base = uat["base_url"].rstrip("/")
    entries = []
    auth = None
    if _login_cfg(uat):
        auth = resolve_auth(target, uat, env, poster, repo_root)
        auth["login_path"] = _login_path(uat)
    sign_in = {"state": auth["state"], "expires": auth["expires"], "label": auth["label"]} if auth else None
    halt = None  # (status, reason) once the run cannot continue signed in
    if auth and auth["state"] == "needs_login":
        halt = ("needs_login", "no test token and no saved session; run: lookout login " + target)
    routes = resolve_routes(uat, index)
    vps = {k: v for k, v in VIEWPORTS.items() if not viewports or k in viewports}
    total = len(routes) * len(vps)
    for route in routes:
        path, missing = fill_params(route, uat.get("samples"))
        for vp, (w, h) in vps.items():
            e = {"route": route, "screen": None, "viewport": vp,
                 "status": "captured", "reason": None, "size": None, "sha256": None}
            if sign_in:
                e["sign_in"] = sign_in
            if halt:
                e.update(status=halt[0], reason=halt[1])
            elif missing:
                e.update(status="not captured", reason=f"missing sample for parameter {missing}")
            else:
                try:
                    png = shooter(base + path, w, h, auth) if auth else shooter(base + path, w, h)
                    prev = _previous_capture(screens_dir, stamp, route, vp)
                    f = out / vp / f"{route_slug(path)}.png"
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(png)
                    e.update(screen=str(f.relative_to(out)), size=len(png),
                             sha256=hashlib.sha256(png).hexdigest())
                    if prev:
                        pct, bbox = diff_images(prev[1].read_bytes(), png)
                        changed = pct > threshold
                        e.update(changed=changed, diff_pct=round(pct, 4),
                                 bbox=bbox if changed else None, previous=prev[0],
                                 commits=commits_between(project_dir, _stamp_time(prev[0]), now_t)
                                 if changed and now_t else [])
                    else:
                        e.update(changed=False, diff_pct=None, bbox=None, previous=None, commits=[])
                except SessionExpired:
                    halt = ("session_expired", "saved session expired; run: lookout login " + target)
                    e.update(status=halt[0], reason=halt[1])
                except Exception as exc:  # one bad route must not abort the run
                    e.update(status="not captured", reason=f"{type(exc).__name__}: {exc}")
            entries.append(e)
            if progress:
                progress(len(entries), total)
    out.mkdir(parents=True, exist_ok=True)
    (out / "screens.json").write_text(json.dumps(entries, indent=2))
    prune_captures(screens_dir)
    return out, entries


def crawl_target(target, vault=None, targets_yaml=None, driver=None, index=None, now=None,
                 env=None, poster=None, repo_root=None):
    """Walk the running UAT app read-only, join with the code index, write
    vault/projects/<target>/screens/crawl.json. UAT only (check_allowed); returns the result."""
    import crawler
    vault = Path(vault or REPO_ROOT / "vault")
    data, cfg = _load_cfg(target, targets_yaml or REPO_ROOT / "targets.yaml")
    uat = check_allowed(data, cfg)
    if index is None:
        import feature_catalog
        index = feature_catalog.latest_code_index(vault, target)
    close = None
    if driver is None:
        auth = None
        if _login_cfg(uat):
            auth = resolve_auth(target, uat, env, poster, repo_root)
            if auth.get("state") == "needs_login":
                raise LoginFailed("no test token and no saved session; run: lookout login " + target)
        driver, close = crawler.playwright_driver(uat["base_url"], auth)
    try:
        res = crawler.crawl(driver, uat.get("start_path") or "/", resolve_routes(uat, index))
    finally:
        if close:
            close()
    res["crawled"] = (now or dt.datetime.now(dt.timezone.utc)).isoformat()
    f = vault / "projects" / target / "screens" / "crawl.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(res, indent=2))
    import findings
    findings.record_page_problems(vault, target, res, res["crawled"][:10],
                                  restricted=uat.get("restricted_routes") or (), uat=uat, index=index)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target")
    ap.add_argument("--login", action="store_true", help="interactive login instead of capture")
    ap.add_argument("--crawl", action="store_true", help="walk the UAT app read-only and list its pages")
    ap.add_argument("--vault")
    ap.add_argument("--targets-yaml")
    a = ap.parse_args(argv)
    if a.login:
        try:
            print(login(a.target, a.targets_yaml))
            return 0
        except (CaptureRefused, LoginFailed) as e:
            print(f"login failed: {e}", file=sys.stderr)
            return 2
    if a.crawl:
        try:
            res = crawl_target(a.target, a.vault, a.targets_yaml)
        except (CaptureRefused, LoginFailed) as e:
            print(f"crawl refused: {e}", file=sys.stderr)
            return 2
        print(f"{len(res['pages'])} pages, {len(res['unreachable_routes'])} unreachable, "
              f"{len(res['dead_links'])} dead links")
        return 0
    try:
        out, entries = capture(a.target, a.vault, a.targets_yaml)
    except CaptureRefused as e:
        print(f"capture refused: {e}", file=sys.stderr)
        return 2
    print(out or entries[0]["reason"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
