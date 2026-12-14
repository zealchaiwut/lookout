"""diagrams_index.py — the Diagrams index page (#173), site/<project>/diagrams/index.html.

Design: docs/design/ui-v2/Diagrams.dc.html. Title, explanation, filter chips
(All, System, Screens, Features, each with a count), one section per screen
with a card per sub-view, and a System and features grid. Every card links to a
full diagram page written next to the index (screen-*.html, feature-*.html) or
to the project home (system). All sections are visible with JS off; the chips
in lookout.js only hide cards.
"""
import html
import re
from pathlib import Path

import diagram_render as dr
import features_page as fp
import screen_diagrams as sd

ESC = html.escape
CSS = """
.dx-lead { max-width: 46rem; color: var(--muted); }
.dx-chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: 1rem 0; }
.dx-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 1rem; }
.dx-card { display: flex; flex-direction: column; border: 1px solid var(--rule); border-radius: 12px;
  overflow: hidden; text-decoration: none; color: var(--ink); background: var(--paper-2); }
.dx-card[hidden], .dx-section[hidden] { display: none; }
.dx-card .dx-thumb { height: 110px; display: flex; align-items: center; justify-content: center;
  border-bottom: 1px solid var(--rule-soft); }
.dx-card .dx-body { padding: .8rem 1rem; display: flex; flex-direction: column; gap: .25rem; }
.dx-card .dx-kind { font-size: .7rem; text-transform: uppercase; color: var(--muted); }
.dx-card .dx-sum { font-size: .85rem; color: var(--muted); }
.dx-card.dx-missing { border: 1px dashed var(--accent); }
.dx-card:target { outline: 3px solid var(--accent); outline-offset: 2px; }
.dx-card .dx-reason { font-size: .9rem; color: var(--ink); }
.dx-card form { margin: 0; }
.dx-shot { float: right; width: 160px; margin: 0 0 .6rem 1rem; border: 1px solid var(--rule); border-radius: 8px; }
.dx-thumb svg { max-width: 100%; height: 90px; }
"""

_ORDER = {"page": 0, "script": 1, "api": 2, "python": 3, "llm": 4, "db": 5}


def _slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "x"


def thumbnail(graph: dict, runtimes=None) -> str:
    """Scaled-down copy of the real diagram: same boxes and edges, every label hidden."""
    try:
        parts = dr.render_diagrams(graph, runtimes or {})
    except Exception:
        parts = []
    if not parts:
        return ""
    svg = parts[0]["svg"]
    svg = re.sub(r'<g class="edge-label".*?</g>', "", svg, flags=re.S)
    svg = re.sub(r"<text\b.*?</text>", "", svg, flags=re.S)
    svg = re.sub(r"<title\b.*?</title>", "", svg, flags=re.S)
    svg = svg.replace(' role="img"', ' aria-hidden="true" focusable="false"', 1)
    svg = re.sub(r' aria-labelledby="[^"]*"', "", svg, count=1)
    svg = re.sub(r'(<svg\b[^>]*?) style="[^"]*"', r"\1", svg, count=1)
    return svg


def _card(kind, title, summary, href, graph=None, missing=False, cid=None, build=None, runtimes=None):
    thumb = thumbnail(graph, runtimes) if graph and not missing else ""
    form = ""
    if missing and build:  # enabled only under serve_site (data-needs-server is stripped there)
        form = (f'<form method="post" action="{ESC(build)}"><button type="submit" class="btn dx-build" '
                f'disabled data-needs-server="1" title="Needs the local server (serve_site.py)">Build diagram</button></form>')
    kindhtml = "" if kind == "Screen" else f'<span class="dx-kind">{ESC(kind)}</span>'
    if missing:
        inner = (f'<div class="dx-thumb dx-band"><span class="dx-reason">{ESC(summary)}</span>{form}</div>'
                 f'<div class="dx-body">{kindhtml}<b>{ESC(title)}</b></div>')
    else:
        inner = (f'<div class="dx-thumb" aria-hidden="true">{thumb}</div>'
                 f'<div class="dx-body">{kindhtml}<b>{ESC(title)}</b>'
                 f'<span class="dx-sum">{ESC(summary)}</span></div>')
    idattr = f' id="{ESC(cid)}"' if cid else ""
    if missing or not href:
        return f'<div class="dx-card dx-missing"{idattr} data-kind="{kind.lower()}">{inner}</div>'
    return f'<a class="dx-card"{idattr} data-kind="{kind.lower()}" href="{ESC(href)}">{inner}</a>'


def _reason(s, scripts):
    """Plain-words reason a screen view has no diagram, naming the unresolved call."""
    if not scripts:
        return "Not built yet: the code index found no scripts or API calls for this page."
    names = set(scripts)
    bad = [c for c in s.get("api_calls") or []
           if Path(c.get("file", "")).name in names and not c.get("route")]
    if bad:
        c = bad[0]
        return ("Not built yet: " + f"{Path(c['file']).name} calls {c.get('method', '')} {c.get('path', '')}".replace("  ", " ")
                + ", which the code index could not resolve to a backend route.")
    verb = "make" if len(scripts) > 1 else "makes"
    return (f"Not built yet: {', '.join(scripts)} {verb} no API calls the code index could resolve. "
            "Check the run log, then build it.")


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _view_summary(g):
    t = {}
    for n in g["nodes"]:
        t[n["type"]] = t.get(n["type"], 0) + 1
    return (f'{_plural(t.get("script", 0), "script")} → {_plural(t.get("api", 0), "API")} → '
            f'{_plural(t.get("db", 0), "table")}')


def _load(vault, project, targets_yaml):
    import feature_catalog
    import yaml
    idx = feature_catalog.latest_code_index(vault, project) or {}
    ty = Path(targets_yaml) if targets_yaml else Path(__file__).parent / "targets.yaml"
    cfg = {}
    try:
        cfg = (yaml.safe_load(ty.read_text()).get("targets") or {}).get(project) or {}
    except Exception:
        pass
    return idx, cfg, ty


def _screens(idx, cfg):
    """[(screen, {view: [scripts]})] from the code index screens map plus targets.yaml screen_views.

    A screen with no resolvable API calls still gets one entry per view, so it shows as a card
    with the reason it is not built (#215)."""
    views_cfg = cfg.get("screen_views") or {}
    out, seen = [], set()
    for s in idx.get("screens") or []:
        if not s.get("screen"):
            continue
        name = str(s["screen"])
        seen.add(name)
        vmap = sd._view_map(s, views_cfg.get(name)) or {Path(name).stem: []}
        out.append((s, vmap))
    for name, views in views_cfg.items():
        if str(name) not in seen and views:
            out.append(({"screen": str(name), "api_calls": []}, dict(views)))
    return out


def valid_ids(vault, project, targets_yaml=None):
    """Page filenames the index would link or build for this project (missing ones included)."""
    out = set()
    idx, cfg, _ = _load(Path(vault), project, targets_yaml)
    for s, vmap in _screens(idx, cfg):
        for view in vmap:
            out.add(f"screen-{_slug(s['screen'])}-{_slug(view)}.html")
    for f in fp.visible(fp.load(Path(vault), project)):
        if f.get("status") == "confirmed":
            out.add(f"feature-{_slug(f['id'])}.html")
    return out


def has_content(vault, project, targets_yaml=None) -> bool:
    return bool(fp.visible(fp.load(vault, project))) or bool(
        (_index_screens(vault, project, targets_yaml))) or _has_system(vault, project)


def _has_system(vault, project) -> bool:
    try:
        import system_diagram
        return bool(system_diagram.build_graph(vault, project)["graph"]["nodes"])
    except Exception:
        return False


def _index_screens(vault, project, targets_yaml=None):
    import feature_catalog
    try:
        idx, cfg, _ = _load(Path(vault), project, targets_yaml)
        return [s for s, _v in _screens(idx, cfg)]
    except Exception:
        return []


def build(vault, project, targets_yaml=None, only=None):
    """-> (index_body_html, {filename: (title, body_html)}).

    only = (kind, id) builds just that diagram's page (the index is always rebuilt)."""
    want = ("system.html" if only[0] == "system" else f"{only[0]}-{only[1]}.html") if only else None
    import classify_graph
    vault = Path(vault)
    idx, cfg, ty = _load(vault, project, targets_yaml)
    runtimes = {k: v for k, v in classify_graph.load_runtimes(project, ty).items()
                if not any(c in k for c in ("/", "*", "."))}
    local = Path(str(cfg.get("local") or "")).expanduser()
    repo = local if cfg.get("local") and local.is_dir() else None
    views_cfg = cfg.get("screen_views") or {}
    pages, screen_secs, grid = {}, [], []

    for s, vmap in _screens(idx, cfg):
        name = str(s["screen"])
        cards = []
        for view, scripts in vmap.items():
            built = sd.build_screen(s, idx, repo, {view: scripts})
            g = built["views"][view]
            fname = f"screen-{_slug(name)}-{_slug(view)}.html"
            if not any(n["type"] == "api" for n in g["nodes"]):
                cards.append(_card("Screen", view, _reason(s, scripts), None, missing=True,
                                   cid=fname[:-5], build=f"/build/diagram/{project}/screen/{fname[7:-5]}"))
                continue
            if want is None or want == fname:
                pages[fname] = (f"{view} — {name}", sd.render_screen_html(built, runtimes))
            cards.append(_card("Screen", view, _view_summary(g), fname, g, runtimes=runtimes))
        title = Path(name).stem.replace("-", " ").title()
        shot = fp.screen_capture(vault, project, name)
        shot_html = (f'<img class="dx-shot" src="../../{ESC(shot)}" alt="Screenshot of the {ESC(title)} screen" '
                     f'loading="lazy">' if shot else "")
        screen_secs.append(f'<section class="dx-section" data-kind="screen" aria-labelledby="dx-{_slug(name)}">'
                           f'<h2 id="dx-{_slug(name)}">{ESC(title)}</h2>{shot_html}<div class="dx-grid">'
                           + "".join(cards) + "</div></section>")

    try:
        import project_home
        boxes = project_home.runtime_boxes(vault, project, targets_yaml)
    except Exception:
        boxes = []
    sysg, sysrt, sysparts, why = None, {}, [], ""
    try:
        import system_diagram
        built = system_diagram.build_graph(vault, project, targets_yaml)
        sysg, sysrt = built["graph"], built["runtimes"]
        sysparts = system_diagram.render(vault, project, targets_yaml)
        if not sysparts:
            why = "The code index has no screens, routes or tables to draw yet."
    except Exception as exc:
        why = f"The system diagram could not be built: {exc}"
    if sysparts and (want is None or want == "system.html"):
        pages["system.html"] = (f"How {project} runs", system_diagram.render_html(vault, project, targets_yaml))
    if sysparts:
        grid.append(_card("System", f"How {project} runs",
                          ", ".join(b["title"] for b in boxes) or "Where each part runs",
                          "system.html", sysg, cid="system", runtimes=sysrt))
    else:
        grid.append(_card("System", f"How {project} runs", why, None, missing=True, cid="system",
                          build=f"/build/diagram/{project}/system/system"))
    nfeat = 0
    for f in fp.visible(fp.load(vault, project)):
        if f.get("status") != "confirmed":
            continue
        nfeat += 1
        g = fp._graph(vault, project, f["id"])
        nodes = g.get("nodes") or []
        fname = f"feature-{_slug(f['id'])}.html"
        label = f.get("label") or f["id"]
        if nodes:
            body = "".join(f'<figure>{d["svg"]}</figure>' for d in dr.render_diagrams(g, runtimes))
            summ = _plural(len(nodes), "node")
        else:
            body = "<p>No diagram has been traced for this feature yet.</p>"
            summ = "Not traced yet"
        if want is None or want == fname:
            pages[fname] = (label, body)
        grid.append(_card("Feature", label, summ, fname, g if nodes else None, runtimes=runtimes))

    scr = "".join(screen_secs)
    n_screens = scr.count('class="dx-card')
    n_sys = sum(1 for c in grid if 'data-kind="system"' in c)
    miss = lambda html_, k: html_.count(f'class="dx-card dx-missing"') if k is None else sum(
        1 for c in re.findall(r'<(?:a|div) class="dx-card[^>]*>', html_) if "dx-missing" in c and f'data-kind="{k}"' in c)
    gridh = "".join(grid)
    m_sys, m_feat, m_scr = miss(gridh, "system"), miss(gridh, "feature"), miss(scr, "screen")
    total = n_screens + len(grid)

    def _n(n, m):  # "built of total" only when something is missing
        return f"{n - m} of {n}" if m else str(n)
    chips = [("all", "All", _n(total, m_sys + m_feat + m_scr)), ("system", "System", _n(n_sys, m_sys)),
             ("screen", "Screens", _n(n_screens, m_scr)), ("feature", "Features", _n(nfeat, m_feat))]
    chip_html = "".join(
        f'<button type="button" class="filter-chip{" filter-chip--active" if k == "all" else ""}" '
        f'aria-pressed="{"true" if k == "all" else "false"}" data-dx-filter="{k}">{lab} · {n}</button>'
        for k, lab, n in chips)
    body = (f'<h1 class="page-title">Diagrams</h1><p class="dx-lead">Every screen and confirmed feature gets one. '
            'Pick a card to open it full size; each box in a diagram links to its code.</p>'
            f'<div class="dx-chips" role="group" aria-label="Filter diagrams" data-dx-chips>{chip_html}</div>'
            + "".join(screen_secs)
            + '<section class="dx-section" data-kind="grid" aria-labelledby="dx-sys"><h2 id="dx-sys">'
              'System and features</h2><div class="dx-grid">' + "".join(grid) + "</div></section>")
    return body, pages
