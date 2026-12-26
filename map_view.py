"""map_view.py — Map view (#133): one feature at a time.

Reads vault/projects/<target>/features/*.json graphs and writes
the per-project map page. Each feature is a left-to-right diagram (columns = step
rank, rows ordered by barycentre sweeps to minimise crossings), nodes carry a
typed tag (FEATURE, API, PY, DB, EXT) instead of coloured borders, edges carry
a verb. Written tables (node `writes`) become DB nodes.

Works with JS off: every feature is a static SVG plus a node list whose detail
(plain-words summary, neighbours as jump links, "Also part of") is in the HTML.
lookout.js only adds tabs and focus mode over that markup.
"""
import json
import re
import sys
from html import escape
from pathlib import Path
from project_urls import project_url
import feature_words
import stage_progress

TAGS = {"ui": "FEATURE", "job": "FEATURE", "api": "API", "python": "PY",
        "llm": "EXT", "external": "EXT", "db": "DB"}
VERBS = {"calls": "calls", "triggers": "triggers", "reads": "reads", "writes": "writes"}
NODE_W, _NODE_H, COL_GAP, ROW_GAP, PAD = 200, 44, 90, 18, 20


def tag_for(n: dict) -> str:
    return TAGS.get(n.get("type"), "PY")


def _key(n):
    return (n.get("file") or "", n.get("symbol") or n.get("title") or n["id"])


def _confirmed_ids(vault, project):
    """Ids of confirmed features (#324: every page lists the same set); None when there is no catalog."""
    p = Path(vault) / "projects" / project / "features.yaml"
    if not p.is_file():
        return None
    try:
        import features_page
        return {f["id"] for f in features_page.confirmed(features_page.load(vault, project))}
    except Exception:
        return None


def load_graphs(vault, project) -> dict:
    d = Path(vault) / "projects" / project / "features"
    out = {}
    keep = _confirmed_ids(vault, project)
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        if p.name.endswith((".files.json", ".trace-failed.json")):
            continue
        try:
            g = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(g, dict) and g.get("nodes"):
            if keep is not None and p.stem not in keep:
                continue
            g["title"] = feature_words.display_name(vault, project, p.stem, g.get("title") or "")
            out[p.stem] = g
    return out


def build_feature(slug: str, g: dict, include_reads: bool = False) -> dict:
    """Nodes (with tag), edges (with verb) and a layout: rank/row per node."""
    nodes = {}
    for n in g["nodes"]:
        nodes[n["id"]] = dict(n, tag=tag_for(n), table=False)
    edges = []
    for e in g.get("edges") or []:
        if e.get("from") in nodes and e.get("to") in nodes:
            edges.append({"from": e["from"], "to": e["to"],
                          "verb": VERBS.get(e.get("kind"), e.get("kind") or "")})
    for n in list(g["nodes"]):
        for verb, names in (("writes", n.get("writes") or []),
                            ("reads", (n.get("reads") or []) if include_reads else [])):
            for t in names:
                tid = f"table:{t}"
                if tid not in nodes:
                    nodes[tid] = {"id": tid, "type": "db", "title": t, "tag": "DB", "table": True,
                                  "summary": f"Table {t}, written by this feature." if verb == "writes"
                                  else f"Table {t}, read by this feature.", "runtime": ""}
                edges.append({"from": n["id"], "to": tid, "verb": verb})
    _layout(g.get("entry_points") or [], nodes, edges)
    return {"slug": slug, "title": g.get("title") or slug, "summary": g.get("summary") or "",
            "nodes": nodes, "edges": edges}


def _layout(entries, nodes, edges):
    out, inn = {}, {}
    for e in edges:
        out.setdefault(e["from"], []).append(e["to"])
        inn.setdefault(e["to"], []).append(e["from"])
    rank = {}

    def walk(i, r, stack):
        if i in stack or rank.get(i, -1) >= r:
            return
        rank[i] = r
        for t in out.get(i, []):
            walk(t, r + 1, stack | {i})
    roots = [i for i in entries if i in nodes] + [i for i in nodes if not inn.get(i)]
    for i in dict.fromkeys(roots):
        walk(i, 0, frozenset())
    for i in nodes:
        rank.setdefault(i, 0)
    cols = {}
    for i in nodes:
        cols.setdefault(rank[i], []).append(i)
    order = {r: list(v) for r, v in cols.items()}

    def pos(r):
        return {i: k for k, i in enumerate(order[r])}
    for _ in range(4):
        for rs, nb in ((sorted(order)[1:], inn), (sorted(order)[::-1][1:], out)):
            for r in rs:
                ref = pos(r - 1 if nb is inn else r + 1)
                cur = {i: k for k, i in enumerate(order[r])}
                def bary(i, ref=ref, nb=nb):
                    xs = [ref[j] for j in nb.get(i, []) if j in ref]
                    return sum(xs) / len(xs) if xs else cur[i]
                order[r].sort(key=bary)
    for r, ids in order.items():
        for k, i in enumerate(ids):
            nodes[i]["rank"], nodes[i]["row"] = r, k


def crossings(f: dict) -> int:
    """Edge crossings between adjacent-rank edges (for tests)."""
    n = f["nodes"]
    es = [(n[e["from"]]["rank"], n[e["from"]]["row"], n[e["to"]]["row"])
          for e in f["edges"] if n[e["to"]]["rank"] == n[e["from"]]["rank"] + 1]
    return sum(1 for a in es for b in es
               if a[0] == b[0] and a[1] < b[1] and a[2] > b[2])


def shared_index(feats: dict) -> tuple:
    """(node key -> [slugs], file -> [slugs])."""
    by_node, by_file = {}, {}
    for slug, f in feats.items():
        for n in f["nodes"].values():
            if n.get("table"):
                continue
            by_node.setdefault(_key(n), set()).add(slug)
            if n.get("file"):
                by_file.setdefault(n["file"], set()).add(slug)
    return ({k: sorted(v) for k, v in by_node.items()},
            {k: sorted(v) for k, v in by_file.items()})


# ---------------------------------------------------------------------------
# #176: the Map page — feature picker, runtime columns, selection panel
# ---------------------------------------------------------------------------
KIND_LABEL = {"ui": "Screen", "job": "Job", "api": "API", "db": "Table", "llm": "External",
              "external": "External"}
_TYPE_KIND = {"ui": "browser", "job": "worker", "db": "database", "api": "web", "python": "web",
              "llm": "external", "external": "external"}


def box_kind(n: dict, entries) -> str:
    """Plain-words kind: Screen, API, Service, Module, Function, Table, Job, External."""
    t = n.get("type")
    if t == "db" and not n.get("table"):  # a function that touches the database
        t = None
    if t in KIND_LABEL:
        return KIND_LABEL[t]
    if n["id"] in entries:
        return "Service"
    return "Function" if n.get("symbol") else "Module"


def _first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", (text or "").strip())
    return m.group(1) if m else (text or "").strip()


def _runtime_labels(project, targets_yaml):
    import project_home as ph
    import system_diagram as sd
    cfg = ph._target(project, targets_yaml)
    rt = cfg.get("runtimes") or {}
    rt = rt if isinstance(rt, dict) else {}
    labels = {str(k): str(v) for k, v in rt.items()
              if isinstance(v, str) and not any(c in str(k) for c in "/*.")}
    labels.setdefault("browser", "Browser")
    return labels, sd._zones(rt), str(cfg.get("github") or "")


def _features_meta(vault, project) -> dict:
    import yaml
    try:
        p = Path(vault) / "projects" / project / "features.yaml"
        feats = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("features") or []
    except Exception:
        return {}
    return {str(f["id"]): f for f in feats if isinstance(f, dict) and f.get("id")}


def _share_key(n):
    if n.get("table"):
        return ("table", str(n["title"]).lower())
    return _key(n)


def page_svg(svg: str) -> str:
    """Pages carry no inline script (the lookout.js behaviour replaces the SVG's own)."""
    return re.sub(r"<script>.*?</script>", "", svg, flags=re.S)


_INDEX_CACHE = {}


def _code_index(vault, project):
    """The code index parsed once per file version; with_routes only reads it (#321)."""
    import feature_catalog
    raw = Path(vault) / "projects" / project / "raw"
    stamp = tuple(sorted((str(p), p.stat().st_mtime_ns) for p in raw.glob("*/code_index.json"))) if raw.is_dir() else ()
    key = (str(vault), project, stamp)
    if key not in _INDEX_CACHE:
        _INDEX_CACHE.clear()
        _INDEX_CACHE[key] = feature_catalog.latest_code_index(vault, project)
    return _INDEX_CACHE[key]


def view_switch(project, slug, vault, current) -> str:
    """Read about it / Map / Trace for one feature (#322, feature.views). Same slug on all three views.
    A wiki page that is not written yet is plain text, not a link."""
    esc = escape
    wiki = vault is not None and (Path(vault) / "projects" / project / "wiki" / f"{slug}.md").is_file()
    items = []
    if wiki:
        items.append(("wiki", f'<a href="../wiki/{esc(slug)}.html">Read about it</a>'))
    else:
        items.append(("wiki", '<span class="fv-off" aria-disabled="true">Read about it: not written yet</span>'))
    items.append(("map", f'<a href="../map/{esc(slug)}.html">Map</a>'))
    items.append(("trace", f'<a href="../trace/{esc(slug)}.html">Trace</a>'))
    out = []
    for k, h in items:
        if k == current:
            h = h.replace("<a ", '<a aria-current="page" ', 1)
        out.append(h)
    return ('<div class="fv" data-ref="feature.views"><div role="group" aria-label="View of this feature">'
            + "".join(out) + "</div></div>")


def _node_panels(g, titles, shared, github, wiki_href) -> str:
    """One side panel per box (#322): plain name, code name with file:line, a sentence, called by, calls,
    reads, writes, where you see it, shared with, Open code, Read about it. All in the HTML; JS shows one."""
    esc = escape
    nodes = {n["id"]: n for n in g["nodes"]}
    ed = [e for e in g.get("edges") or [] if e.get("from") in nodes and e.get("to") in nodes]
    sha = g.get("commit_sha") or "HEAD"
    slug = g.get("slug") or ""
    intro = ('<div class="tp-panel" data-panel-node="" data-ref="map.hint"><div class="tp-kicker">Selected</div>'
             '<p class="mp-muted">Click a box to see what it does, who calls it and what it writes.</p></div>')
    out = [intro]

    def links(ids):
        return ", ".join(f'<a href="#" data-pick-node="{esc(i)}">{esc(nodes[i].get("title") or i)}</a>'
                         for i in ids) or "—"

    def screens_of(i):
        seen, todo, found = {i}, [i], []
        while todo:
            cur = todo.pop()
            for e in ed:
                if e["to"] == cur and e["from"] not in seen:
                    seen.add(e["from"])
                    todo.append(e["from"])
                    if nodes[e["from"]].get("type") == "ui":
                        found.append(nodes[e["from"]].get("title") or e["from"])
        return found
    for n in g["nodes"]:
        i = n["id"]
        if n.get("type") == "external":
            continue
        by = [e["from"] for e in ed if e["to"] == i]
        to = [e["to"] for e in ed if e["from"] == i]
        sym = n.get("symbol") or ""
        where = (n.get("file") or "") + (f':{n["line_start"]}' if n.get("line_start") and n.get("file") else "")
        code = f"{sym} · {where}" if sym and where else (sym or where)
        others = set(shared.get(_key(n), set()))
        for t in list(n.get("reads") or []) + list(n.get("writes") or []):   # a table another feature also touches
            others |= shared.get(("table", str(t).lower()), set())
        others = sorted(others - {slug})
        kind = box_kind(n, set(g.get("entry_points") or []))
        rows = [("Called by", links(by)), ("Calls", links(to)),
                ("Reads", esc(", ".join(n.get("reads") or [])) or "—"),
                ("Writes", ("<b>" + esc(", ".join(n["writes"])) + "</b>") if n.get("writes") else "—"),
                ("You see it", esc(", ".join(dict.fromkeys(screens_of(i)))) or "—"),
                ("Shared with", ", ".join(f'<a href="{esc(o)}.html">{esc(titles.get(o, o))}</a>' for o in others)
                 or "No other feature")]
        btn = ""
        if github and n.get("file"):
            ln = f'#L{n["line_start"]}' if n.get("line_start") else ""
            btn += (f'<a class="btn btn-primary tp-btn" data-act="code" '
                    f'href="https://github.com/{esc(github)}/blob/{esc(sha)}/{esc(n["file"])}{ln}">Open code on GitHub</a>')
        title = g.get("title") or slug
        btn += (f'<a class="btn btn-secondary tp-btn" data-act="wiki" href="{esc(wiki_href)}">Read about {esc(title)}</a>'
                if wiki_href else
                '<span class="btn btn-secondary tp-btn tp-off" aria-disabled="true">Page not written yet</span>')
        out.append(
            f'<div class="tp-panel" data-panel-node="{esc(i)}" hidden>'
            f'<div class="tp-kicker">Selected {esc(kind.lower())}</div><b>{esc(n.get("title") or i)}</b>'
            f'<div class="tp-code">{esc(code)}</div><p>{esc(n.get("summary") or "")}</p><dl>'
            + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
            + f'</dl><div class="tp-links">{btn}</div></div>')
    return ('<aside class="tp" aria-label="Selected box" data-ref="map.panel">'
            '<button type="button" class="tp-close" aria-label="Close panel" hidden>Close</button>'
            + "".join(out) + "</aside>")


def render_map_page(project: str, graphs: dict, vault=None, targets_yaml=None, only=None) -> str:
    """The Map pages (#176, per project since #202). only=None: the index, a picker linking to one page
    per feature; only=<slug>: that feature alone (<project>/map/<slug>.html), drawn as one option 6
    diagram (#266): file boxes with their functions, tinted layer bands, no split into parts."""
    import diagram_model
    import diagram_render
    esc = escape
    labels, zones, github = _runtime_labels(project, targets_yaml)
    meta = _features_meta(vault, project) if vault is not None else {}
    feats = {s: build_feature(s, g, include_reads=True) for s, g in graphs.items()}
    shared_keys = {}
    for s, f in feats.items():
        for n in f["nodes"].values():
            shared_keys.setdefault(_share_key(n), set()).add(s)

    def area_of(s):
        a = str((meta.get(s) or {}).get("area") or "Other")
        return a[:1].upper() + a[1:]
    groups = {}
    for s in feats:
        groups.setdefault(area_of(s), []).append(s)
    side = ['<nav class="mp-picker" aria-label="Pick a feature">'
            '<label class="mp-filter"><input type="search" placeholder="Filter features" '
            'aria-label="Filter features" data-mp-filter></label>']
    for a in sorted(groups):
        side.append(f'<div class="mp-area" data-area><div class="mp-area-name">{esc(a)}</div>')
        side += [f'<a href="{esc(s)}.html"' + (' aria-current="true"' if s == only else "")
                 + f'>{esc(feats[s]["title"])}</a>' for s in groups[a]]
        side.append("</div>")
    side.append("</nav>")
    main = []
    for s, f in feats.items():
        if only is None or s != only:
            continue
        g = dict(graphs[s], slug=s)
        if vault is not None:
            import route_trace
            g = route_trace.with_routes(g, _code_index(vault, project))
        dmodel = diagram_model.build_diagram_model(g, labels)
        svg = page_svg(diagram_render.render_layout_pair(dmodel, f["title"]))
        outline = diagram_render.render_outline_html(dmodel)
        wiki_ok = vault is not None and (Path(vault) / "projects" / project / "wiki" / f"{s}.md").is_file()
        titles = {k: v["title"] for k, v in feats.items()}
        panel = _node_panels(g, titles, shared_keys, github, f"../wiki/{s}.html" if wiki_ok else "")
        main.append(
            f'<section class="mp-feature" id="feature-{esc(s)}" data-mp-feature="{esc(s)}">'
            f'<header class="mp-head"><div><div class="mp-kicker">Map · {esc(area_of(s))}</div>'
            f'<h2>{esc(f["title"])}</h2></div>{view_switch(project, s, vault, "map")}</header>'
            '<div class="mp-layout-diagram" data-panel-host>'
            f'<div class="dg" data-dg data-ref="map.viewer">{outline}<figure class="map-diagram mp-diagram" data-map="{esc(s)}">{svg}</figure></div>'
            f'{panel}</div></section>')
    if only is None:
        intro = ('<p class="mp-muted">Pick a feature to see its map, one feature per page.</p>'
                 if feats else "")
        return (f'<section class="map-view mp" data-mp><h1 class="mp-title">Map: {esc(project)}</h1>{intro}'
                f'<div class="mp-layout">{"".join(side)}<div class="mp-main"></div></div></section>')
    return (f'<section class="map-view mp" data-mp>'
            f'<div class="mp-layout">{"".join(side)}<div class="mp-main">{"".join(main)}</div></div></section>')


def render_map_empty(project: str) -> str:
    esc = escape
    return (f'<section class="map-view mp"><h1 class="mp-title">Map: {esc(project)}</h1><div class="empty-state">'
            f'No map for <strong>{esc(project)}</strong> yet. The map is drawn from the feature graphs, so confirm '
            f'features, then run <code>python3 trace_graph.py {esc(project)} &lt;feature-id&gt;</code> '
            f'or Resync {esc(project)}.</div></section>')


def generate(vault, project, out) -> Path | None:
    graphs = load_graphs(vault, project)
    if not graphs:
        return None
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stage_progress.atomic_write_text(out, render_map_page(project, graphs, vault))
    return out


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    p = generate(a[1] if len(a) > 1 else "vault", a[0], a[2] if len(a) > 2 else "map.html")
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
