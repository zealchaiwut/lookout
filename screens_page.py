"""screens_page.py — the Screens page (#187), site/<project>/screens/index.html.

Design: docs/design/ui-v2/Screens.dc.html. Reads the newest capture under
vault/projects/<project>/screens/<stamp>/screens.json (written by capture.py)
and renders header chips, a Desktop/Phone switch (both grids are in the page;
lookout.js only toggles which is visible, so there is no reload), filters,
shot cards, not-captured cards with reason and fix, a before/after section for
changed routes, and the "How capture works" box. With no captures the page
shows setup steps instead of an empty grid.
"""
import datetime as dt
import html
import json
import shutil
from pathlib import Path

import capture
from project_urls import project_url, show_diagrams

ESC = html.escape

VPS = ("desktop", "phone")
CSS = """
.sc-chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: .6rem 0; font-size: .85rem; }
.sc-chip { padding: .3rem .7rem; border-radius: 999px; border: 1px solid var(--rule-ctl); background: var(--paper-2); color: var(--ink); }
.sc-chip.ok { background: var(--ok-bg); color: var(--ok); border-color: var(--ok-bg); }
.sc-bar { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: 1rem 0; }
.sc-seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 8px; background: var(--rule-soft); }
.sc-seg button { min-height: 38px; padding: 0 14px; border: 0; border-radius: 6px; background: transparent;
  font: inherit; cursor: pointer; color: var(--ink); }
.sc-seg button.on { background: var(--paper-2); font-weight: 600; }
.sc-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 1.1rem; }
.sc-grid[data-vp="phone"] { grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); }
.sc-grid[hidden], .sc-card[hidden] { display: none; }
.sc-card { display: flex; flex-direction: column; gap: .4rem; }
.sc-frame { border: 1px solid var(--rule); border-radius: 10px; overflow: hidden; background: var(--paper-2); }
.sc-url { font: .75rem var(--font-mono, monospace); padding: .35rem .6rem; border-bottom: 1px solid var(--rule);
  color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sc-img { height: 220px; overflow: hidden; }
.sc-grid[data-vp="phone"] .sc-img { height: 360px; }
.sc-img img { width: 100%; height: auto; display: block; }
.sc-cap { font-size: .75rem; color: var(--muted); padding: .3rem .6rem; }
.sc-badge { padding: 2px 8px; border-radius: 999px; background: var(--accent-tint); color: var(--kind-bug); font-size: .75rem; }
.sc-links { display: flex; flex-wrap: wrap; gap: .8rem; font-size: .85rem; }
.sc-missing { border: 1px dashed var(--accent); border-radius: 10px; background: var(--accent-tint-2); padding: 1rem;
  display: flex; flex-direction: column; gap: .4rem; font-size: .85rem; }
.sc-box { border: 1px solid var(--rule); border-radius: 12px; padding: 1.2rem; margin-top: 1.4rem; background: var(--paper-2); }
.sc-cmp { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 1rem; }
.sc-cmp figure { margin: 0; position: relative; }
.sc-cmp img { width: 100%; display: block; height: auto; border: 1px solid var(--rule); }
.sc-outline { position: absolute; border: 2px solid var(--accent); border-radius: 4px; pointer-events: none; }
.sc-box pre { background: var(--paper); border: 1px solid var(--rule); padding: .8rem 1rem; border-radius: 8px; overflow-x: auto; }
"""


def _stamp_label(stamp):
    t = capture._stamp_time(stamp)
    return t.strftime("%-d %b %H:%M") if t else stamp


def latest_capture(vault, project):
    """-> (stamp, dir, entries) of the newest capture with a readable screens.json, or None."""
    sd = Path(vault) / "projects" / project / "screens"
    if not sd.is_dir():
        return None
    for d in sorted((d for d in sd.iterdir() if d.is_dir()), key=lambda d: d.name, reverse=True):
        try:
            entries = json.loads((d / "screens.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(entries, list):
            return d.name, d, entries
    return None


def has_content(vault, project, targets_yaml=None) -> bool:
    if latest_capture(vault, project):
        return True
    try:
        _, cfg = capture._load_cfg(project, targets_yaml or capture.REPO_ROOT / "targets.yaml")
        return bool(cfg.get("uat"))
    except Exception:
        return False


def _uat(project, targets_yaml):
    try:
        _, cfg = capture._load_cfg(project, targets_yaml or capture.REPO_ROOT / "targets.yaml")
        return cfg.get("uat") or {}
    except Exception:
        return {}


def _dims(path):
    """' width="W" height="H"' for a PNG so the page reserves space, or '' when unreadable."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return f' width="{im.size[0]}" height="{im.size[1]}"'
    except Exception:
        return ""


def _copy(src: Path, out_img: Path, rel: str) -> str:
    dest = out_img / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    return "img/" + rel


def _route_features(vault, project, uat, route):
    """(screen name or None, [feature labels]) for a route, via the code index and catalog."""
    try:
        import feature_catalog
        import features_page as fp
        idx = feature_catalog.latest_code_index(Path(vault), project) or {}
        names = [s["screen"] for s in idx.get("screens") or []
                 if capture._screen_route(s["screen"], uat.get("pages_root", "")) == route]
        labels = [f.get("label") or f["id"] for f in fp.visible(fp.load(vault, project))
                  if set(f.get("screens") or []) & set(names)]
        return (names[0] if names else None), labels
    except Exception:
        return None, []


def _title(route):
    parts = [p for p in route.strip("/").split("/") if p]
    if not parts:
        return "Home"
    last = parts[-1].rsplit(".", 1)[0]
    names = ["Detail" if p.startswith("{") else p.rsplit(".", 1)[0].replace("-", " ").replace("_", " ").title()
             for p in parts[:-1] + [last]]
    return " › ".join(names)


def _fix(reason):
    r = reason or ""
    if "missing sample" in r:
        name = r.rsplit(" ", 1)[-1]
        return f"Add a sample for {name} under uat.samples in targets.yaml."
    if "lookout login" in r:
        return r.split(";")[-1].strip().capitalize() + "."
    return "Check the route in the UAT app, then capture again."


def _config_box(project, uat):
    base = uat.get("base_url") or "https://your-uat-app.example"
    login = uat.get("login") or {}
    cfg = ("uat:\n  base_url: %s\n  login:\n    token_env: %s\n    session: %s\n  viewports: [desktop, phone]\n"
           "  routes: %s      # from the screens map\n  samples: %s") % (
        base, login.get("token_env") or "LOOKOUT_UAT_TOKEN",
        login.get("session") or f"vault/.auth/{project}.json", uat.get("routes", "auto"),
        json.dumps(uat.get("samples") or {"plan_id": "your-sample-id"}))
    return ('<section class="sc-box" id="config" aria-labelledby="sc-cfg"><h2 id="sc-cfg">How capture works</h2>'
            '<p>On Resync, a headless browser opens the UAT app, visits every route from the screens map, '
            'and saves a desktop and a phone screenshot.</p>'
            '<p>Login, in order: the UAT test login (token in .env); else your saved session from '
            '<code>lookout login</code>; else the step stops and asks you to log in. Only UAT is ever opened, '
            'never production.</p>'
            + ('' if uat.get("base_url") else '<p class="sc-eg">Example block for targets.yaml. Replace the sample values.</p>')
            + f'<pre>{ESC(cfg)}</pre></section>')


def _setup_steps(project, uat):
    steps = [f"Add a <code>uat:</code> block with <code>base_url</code> to {ESC(project)} in targets.yaml."
             if not uat else "The <code>uat:</code> block is set; nothing captured yet.",
             "Set the test token in <code>.env</code>, or run <code>lookout login %s</code>." % ESC(project),
             "Press Capture now (Resync with capture checked), or run <code>python3 capture.py %s</code>."
             % ESC(project)]
    return ('<section class="empty-state" data-sc-empty><h2>No screens captured yet</h2>'
            f'<p>No Screens data for <strong>{ESC(project)}</strong> yet. Set up capture:</p><ol>'
            + "".join(f"<li>{s}</li>" for s in steps) + "</ol></section>")


def publish(vault, project, out_site):
    """Copy the latest capture's PNGs to <out_site>/projects/<project>/screens/<stamp>/ so every
    board can link to them. Quietly does nothing when there is no capture."""
    cap = latest_capture(vault, project)
    if not cap:
        return 0
    stamp, cdir, _ = cap
    n = 0
    for f in cdir.rglob("*.png"):
        dest = Path(out_site) / "projects" / project / "screens" / stamp / f.relative_to(cdir)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
        n += 1
    return n


def changed_screens(vault, project):
    """[(route, vault-relative desktop shot or None)] for routes flagged changed in the latest capture."""
    cap = latest_capture(vault, project)
    if not cap:
        return []
    stamp, cdir, entries = cap
    out = {}
    for e in entries:
        if e.get("changed") and e.get("route") not in out:
            out[e["route"]] = None
    for e in entries:
        if e.get("route") in out and e.get("viewport") == "desktop" and e.get("screen"):
            out[e["route"]] = (cdir / e["screen"]).relative_to(Path(vault)).as_posix()
    return list(out.items())


def load_crawl(vault, project):
    try:
        d = json.loads((Path(vault) / "projects" / project / "screens" / "crawl.json").read_text())
        return d if isinstance(d.get("pages"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def _pages_section(crawl):
    """Pages found by walking the live app: how to reach each, plus unreachable and dead links."""
    if not crawl:
        return ""
    rows = "".join(
        f'<tr><td>{ESC(p.get("title") or "")}</td><td><code>{ESC(p["path"])}</code></td>'
        f'<td>{ESC(p.get("how") or "")}</td><td>{ESC(str(p.get("status") or "—"))}</td>'
        f'<td>{ESC(p.get("result") or "")}</td>'
        f'<td>{ESC(str(p.get("load_ms")) + " ms" if p.get("load_ms") is not None else "—")}</td>'
        f'<td>{len(p.get("console_errors") or [])}</td>'
        f'<td>{"yes, " + str(p["overflow_390"]) + " px" if p.get("overflow_390") else "no"}</td>'
        f'<td>{ESC(", ".join(p.get("api_calls") or []) or "none")}</td></tr>' for p in crawl["pages"])
    unreach = crawl.get("unreachable_routes") or []
    dead = crawl.get("dead_links") or []
    return ('<section class="sc-box" id="pages" data-sc-pages><h2>Pages found in the live app</h2>'
            '<table><thead><tr><th>Page</th><th>Path</th><th>How to reach it</th><th>Status</th><th>Result</th>'
            '<th>Load</th><th>Console errors</th><th>Sideways scroll at 390 px</th><th>API calls</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
            '<h3>Routes in code that no menu reaches</h3>'
            + ("<ul>" + "".join(f"<li><code>{ESC(r)}</code></li>" for r in unreach) + "</ul>" if unreach else "<p>None.</p>")
            + '<h3>Menu links with no route</h3>'
            + ("<ul>" + "".join(f'<li><code>{ESC(d["path"])}</code> · {ESC(str(d.get("how") or ""))} · status {ESC(str(d.get("status") or "none"))}</li>'
                                for d in dead) + "</ul>" if dead else "<p>None.</p>")
            + '</section>')


def build(vault, project, out_dir, targets_yaml=None) -> str:
    """Body HTML for <project>/screens/index.html; copies the PNGs it shows to <out_dir>/img/."""
    out_dir = Path(out_dir)
    uat = _uat(project, targets_yaml)
    cap = latest_capture(vault, project)
    down = capture.read_run_status(vault, project)
    banner = (f'<p class="sc-chip" data-sc-not-running>Not running · last capture '
              f'{ESC(str(down.get("last_capture") or "never"))}</p>') if down else ""
    capture_btn = ('<a class="btn btn-primary" href="../../resync.html" data-resync-toggle '
                   'data-capture="1">Capture now</a>')
    head = '<h1>Screens</h1><p class="dx-lead">Captured from the running UAT app on every Resync.</p>'
    head += banner
    if not cap:
        # '://' as an entity: same rendering, but the static site stays free of literal http:// (#88)
        return (head + f'<div class="sc-bar">{capture_btn}</div>' + _setup_steps(project, uat)
                + _pages_section(load_crawl(vault, project)) + _config_box(project, uat)).replace("http://", "http&#58;//")
    stamp, cdir, entries = cap
    crawl_html = _pages_section(load_crawl(vault, project))
    routes = []
    for e in entries:
        if e["route"] not in routes:
            routes.append(e["route"])
    by = {(e["route"], e["viewport"]): e for e in entries}
    captured = [r for r in routes if any(by.get((r, v), {}).get("screen") for v in VPS)]
    changed = [r for r in routes if any(by.get((r, v), {}).get("changed") for v in VPS)]
    notcap = [r for r in routes if r not in captured]
    sign = next((e["sign_in"] for e in entries if e.get("sign_in")), None)
    if sign is None:
        try:
            sign = capture.signin_state(project, targets_yaml)
        except Exception:
            sign = None
    chips = ([f'<span class="sc-chip">Source · UAT {ESC(str(uat["base_url"]))}</span>'] if uat.get("base_url") else []) + [
             f'<span class="sc-chip">Last capture · {ESC(_stamp_label(stamp))}</span>',
             f'<span class="sc-chip">{len(captured)} of {len(routes)} screens</span>']
    if sign:
        ok = sign.get("state") in ("token", "session")
        chips.append(f'<span class="sc-chip{" ok" if ok else ""}">'
                     f'{"Signed in" if ok else "Not signed in"} · {ESC(str(sign.get("label") or ""))}</span>')
    img = out_dir / "img"
    base = str(uat.get("base_url") or "").rstrip("/")
    has_cmp = set()
    for r in changed:
        e = next(by[(r, v)] for v in VPS if by.get((r, v), {}).get("changed"))
        if e.get("screen") and (cdir.parent / (e.get("previous") or "") / e["screen"]).is_file():
            has_cmp.add(r)
    meta = {r: _route_features(vault, project, uat, r) for r in routes}
    grids = []
    for vp in VPS:
        cards = []
        for r in routes:
            e = by.get((r, vp))
            if not e:
                continue
            title = _title(r)
            flag = "changed" if e.get("changed") else ("missing" if not e.get("screen") else "ok")
            if not e.get("screen"):
                cards.append(
                    f'<article class="sc-card sc-missing" data-flag="missing"><b>{ESC(title)}</b>'
                    f'<span>Not captured: {ESC(e.get("reason") or "unknown reason")}.</span>'
                    f'<code>{ESC(r)}</code><span>{ESC(_fix(e.get("reason")))}</span>'
                    f'<a href="#config">How capture works</a></article>')
                continue
            src = _copy(cdir / e["screen"], img, f"{stamp}/{e['screen']}")
            _, feats = meta[r]
            links = []
            if vp == "desktop" and r in has_cmp:
                links.append(f'<a href="#cmp-{ESC(capture.route_slug(r))}">Before / after</a>')
            if show_diagrams():
                links.append(f'<a href="{project_url(project, "diagrams", rel_to=f"{project}/screens/index.html")}">Diagram</a>')
            if feats:
                links.append(f'<a href="{project_url(project, "features", rel_to=f"{project}/screens/index.html")}">'
                             f'{ESC(feats[0] if len(feats) == 1 else str(len(feats)) + " features")}</a>')
            badge = '<span class="sc-badge">Changed</span>' if flag == "changed" else ""
            cards.append(
                f'<article class="sc-card" data-flag="{flag}"><div class="sc-frame">'
                f'<div class="sc-url">{ESC(base + r if base else r)}</div>'
                f'<div class="sc-img"><img src="{ESC(src)}" alt="{ESC(title)} on {vp}" loading="lazy" decoding="async"{_dims(cdir / e["screen"])}></div>'
                f'<div class="sc-cap">{vp.title()} · {ESC(_stamp_label(stamp))}</div></div>'
                f'<div><b>{ESC(title)}</b> {badge}</div><span class="sc-links">{"".join(links)}</span></article>')
        grids.append(f'<h2 class="sc-vp-h" data-sc-nojs>{vp.title()}</h2>'
                     f'<div class="sc-grid" data-sc-grid data-vp="{vp}" aria-label="{vp.title()} screens">'
                     + "".join(cards) + "</div>")
    compare = []
    for r in changed:
        e = next(by[(r, v)] for v in VPS if by.get((r, v), {}).get("changed"))
        if r not in has_cmp:
            continue
        prev = cdir.parent / (e.get("previous") or "") / e["screen"]
        a = _copy(prev, img, f"{e['previous']}/{e['screen']}")
        b = _copy(cdir / e["screen"], img, f"{stamp}/{e['screen']}")
        box = ""
        try:
            from PIL import Image
            w, h = Image.open(cdir / e["screen"]).size
            if e.get("bbox") and w and h:
                x0, y0, x1, y1 = e["bbox"]
                box = (f'<span class="sc-outline" aria-hidden="true" style="left:{x0 * 100 / w:.2f}%;'
                       f'top:{y0 * 100 / h:.2f}%;width:{(x1 - x0) * 100 / w:.2f}%;height:{(y1 - y0) * 100 / h:.2f}%"></span>')
        except Exception:
            pass
        commits = ", ".join(f'<span class="mono">{ESC(str(c.get("commit") or "")[:7])}</span> '
                            f'{ESC(str(c.get("title") or ""))}' for c in e.get("commits") or []) or "none recorded"
        compare.append(
            f'<section class="sc-box" id="cmp-{ESC(capture.route_slug(r))}"><h2>{ESC(_title(r))} · before and after</h2>'
            f'<p>Changed area outlined · code changes in between: {commits}</p><div class="sc-cmp">'
            f'<figure><figcaption>{ESC(_stamp_label(e["previous"]))} · BEFORE</figcaption><img src="{ESC(a)}" alt="Before" loading="lazy" decoding="async"{_dims(prev)}></figure>'
            f'<figure><figcaption>{ESC(_stamp_label(stamp))} · AFTER</figcaption><img src="{ESC(b)}" alt="After" loading="lazy" decoding="async"{_dims(cdir / e["screen"])}>{box}</figure>'
            '</div></section>')
    filters = "".join(
        f'<button type="button" class="chip{" on" if k == "all" else ""}" aria-pressed="{"true" if k == "all" else "false"}" data-sc-filter="{k}"{" disabled" if n == 0 else ""}>{lab} · {n}</button>'
        for k, lab, n in (("all", "All", len(routes)), ("changed", "Changed since last capture", len(changed)),
                          ("missing", "Not captured", len(notcap))))
    return (head + '<div class="sc-chips">' + "".join(chips) + "</div>"
            '<div class="sc-bar"><div class="sc-seg" role="group" aria-label="Viewport" data-sc-js hidden>'
            '<button type="button" class="on" aria-pressed="true" data-sc-vp="desktop">Desktop</button>'
            '<button type="button" aria-pressed="false" data-sc-vp="phone">Phone</button></div>' + capture_btn + "</div>"
            f'<div class="sc-bar" role="group" aria-label="Filters" data-sc-filters data-sc-js hidden>{filters}</div>'
            f'<div data-sc>{"".join(grids)}<p class="sc-none" data-sc-none hidden>No screens match this filter. Choose All to see every screen.</p></div>' + "".join(compare) + crawl_html + _config_box(project, uat))
