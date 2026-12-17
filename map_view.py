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

TAGS = {"ui": "FEATURE", "job": "FEATURE", "api": "API", "python": "PY",
        "llm": "EXT", "external": "EXT", "db": "DB"}
VERBS = {"calls": "calls", "triggers": "triggers", "reads": "reads", "writes": "writes"}
NODE_W, _NODE_H, COL_GAP, ROW_GAP, PAD = 200, 44, 90, 18, 20


def tag_for(n: dict) -> str:
    return TAGS.get(n.get("type"), "PY")


def _key(n):
    return (n.get("file") or "", n.get("symbol") or n.get("title") or n["id"])


def load_graphs(vault, project) -> dict:
    d = Path(vault) / "projects" / project / "features"
    out = {}
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        if p.name.endswith((".files.json", ".trace-failed.json")):
            continue
        try:
            g = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(g, dict) and g.get("nodes"):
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


def _svg(f: dict) -> str:
    import map_layout as ml
    ns = f["nodes"]
    wrapped = {i: ml.wrap_label(n["title"], 24) for i, n in ns.items()}
    NODE_H = _NODE_H + 14 * (max(len(v) for v in wrapped.values()) - 1)
    ncol = max(n["rank"] for n in ns.values()) + 1
    nrow = max(n["row"] for n in ns.values()) + 1
    w = PAD * 2 + ncol * NODE_W + (ncol - 1) * COL_GAP
    h = PAD * 2 + nrow * NODE_H + (nrow - 1) * ROW_GAP

    def xy(i):
        n = ns[i]
        return (PAD + n["rank"] * (NODE_W + COL_GAP), PAD + n["row"] * (NODE_H + ROW_GAP))
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'role="img"><title>{escape(f["title"])}</title>']
    uid = f["slug"]
    for k, e in enumerate(f["edges"]):
        (x1, y1), (x2, y2) = xy(e["from"]), xy(e["to"])
        x1 += NODE_W
        y1 += NODE_H / 2
        y2 += NODE_H / 2
        mx = x1 + COL_GAP / 2 + ((k % 5) - 2) * 6
        d = f"M{x1} {y1} H{mx} V{y2} H{x2}"
        p.append(f'<g class="map-edge" data-from="{escape(uid)}--{escape(e["from"])}" '
                 f'data-to="{escape(uid)}--{escape(e["to"])}">'
                 f'<path d="{d}" fill="none" stroke="currentColor" stroke-opacity=".55"/>'
                 f'<text x="{(x1 + x2) / 2 - 2}" y="{(y1 + y2) / 2 - 3}" font-size="10" '
                 f'text-anchor="middle">{escape(e["verb"])}</text></g>')
    for i, n in ns.items():
        x, y = xy(i)
        tl = "".join(f'<text x="{x + 8}" y="{y + 34 + 14 * k}" font-size="12">{escape(ln)}</text>'
                     for k, ln in enumerate(wrapped[i]))
        p.append(f'<g class="map-node" id="{escape(uid)}--{escape(i)}-svg" '
                 f'data-node="{escape(uid)}--{escape(i)}" tabindex="0">'
                 f'<rect x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" rx="6" '
                 f'fill="none" stroke="currentColor"/>'
                 f'<text x="{x + 8}" y="{y + 17}" font-size="10" font-weight="700">{n["tag"]}</text>'
                 + tl + '</g>')
    p.append("</svg>")
    return "".join(p)


def _nid(slug, i):
    return f"{slug}--{i}"


def _detail(f, i, by_node, by_file):
    n, slug = f["nodes"][i], f["slug"]
    outs = [e for e in f["edges"] if e["from"] == i]
    ins = [e for e in f["edges"] if e["to"] == i]

    def link(j, verb):
        return (f'<li>{escape(verb)} <a href="#{escape(_nid(slug, j))}">'
                f'{escape(f["nodes"][j]["title"])}</a></li>')
    loc = n.get("file") or ""
    if loc and n.get("line_start"):
        loc += f':{n["line_start"]}'
    h = [f'<li class="map-item" id="{escape(_nid(slug, i))}" data-node="{escape(_nid(slug, i))}">',
         f'<strong><span class="tag">{n["tag"]}</span> {escape(n["title"])}</strong>',
         f'<p>{escape(n.get("summary") or "")}</p>']
    if loc:
        h.append(f'<code>{escape(loc)}</code>')
    if n.get("reads"):
        h.append(f'<p>Reads: {escape(", ".join(n["reads"]))}</p>')
    if n.get("writes"):
        h.append(f'<p>Writes: {escape(", ".join(n["writes"]))}</p>')
    if ins or outs:
        h.append('<ul class="neighbours">' + "".join(
            [link(e["from"], "called from" if e["verb"] != "writes" else "written by") for e in ins]
            + [link(e["to"], e["verb"]) for e in outs]) + "</ul>")
    if not n.get("table"):
        others = [s for s in by_node.get(_key(n), []) if s != slug]
        if others:
            h.append('<p class="also">Also part of: ' + ", ".join(
                f'<a href="#feature-{escape(s)}">{escape(s)}</a>' for s in others) + "</p>")
        if n.get("file"):
            files = [s for s in by_file.get(n["file"], []) if s != slug]
            if files:
                h.append(f'<p class="also">{escape(n["file"])} appears in: ' + ", ".join(
                    f'<a href="#feature-{escape(s)}">{escape(s)}</a>' for s in files) + "</p>")
    h.append("</li>")
    return "".join(h)


def render_map_html(project: str, graphs: dict) -> str:
    feats = {s: build_feature(s, g) for s, g in graphs.items()}
    by_node, by_file = shared_index(feats)
    out = [f'<section class="map-view" data-tabs><h1>Map — {escape(project)}</h1>',
           '<p class="legend">Tags: FEATURE, API, PY, DB, EXT. Arrow labels are verbs. '
           'Select a node to focus on what it touches.</p>',
           '<button type="button" data-focus-toggle>Focus mode</button>',
           '<nav class="map-tabs">']
    for s, f in feats.items():
        out.append(f'<button type="button" data-tab="{escape(s)}">{escape(f["title"])}</button>')
    out.append("</nav><ul class='map-tree'>" + "".join(
        f'<li><a href="#feature-{escape(s)}">{escape(f["title"])}</a></li>'
        for s, f in feats.items()) + "</ul>")
    for s, f in feats.items():
        out.append(f'<section class="map-feature" id="feature-{escape(s)}" data-tab-panel="{escape(s)}">'
                   f'<h2>{escape(f["title"])}</h2><p>{escape(f["summary"])}</p>'
                   f'<figure class="map-diagram" data-map="{escape(s)}">{_svg(f)}</figure>'
                   '<ul class="node-list">')
        out += [_detail(f, i, by_node, by_file) for i in f["nodes"]]
        out.append("</ul></section>")
    out.append("</section>")
    return "\n".join(out)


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


def _col_key(n, labels, zones):
    r = n.get("runtime") or ""
    if r in labels:
        return r
    kind = _TYPE_KIND.get(n.get("type"), "web")
    return zones.get(kind, kind)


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


def _columns(f, labels, zones):
    """[(runtime key, [node ids])]: browser first, external last, rest in targets.yaml order."""
    cols = {}
    for i, n in sorted(f["nodes"].items(), key=lambda kv: (kv[1]["rank"], kv[1]["row"])):
        cols.setdefault(_col_key(n, labels, zones), []).append(i)
    order = [k for k in dict.fromkeys(("browser", *labels)) if k in cols and k != "external"]
    order += [k for k in cols if k not in order and k != "external"]
    if "external" in cols:
        order.append("external")
    return [(k, cols[k]) for k in order]


def _band_order(f, labels, zones):
    cols = _columns(f, labels, zones)
    return [k for k, _ in cols], {i: k for k, ids in cols for i in ids}


def _canvas(f, bands, band_of, labels, focal, code_href, trace_href, shot_for, anchor=""):
    """One diagram: layered boxes in runtime bands, one lane per edge (map_layout, #213)."""
    import map_layout as ml
    esc, slug = escape, f["slug"]
    nodes = {i: {"runtime": band_of[i], "rank": n.get("rank", 0), "row": n.get("row", 0), "title": n["title"]}
             for i, n in f["nodes"].items()}
    lay = ml.layout(nodes, f["edges"], bands)
    w, h = lay["width"], lay["height"]
    parts = []
    for b in lay["bands"]:
        parts.append(f'<div class="mp-band" data-runtime="{esc(b["key"])}" '
                     f'style="left:{b["x"]}px;top:{b["y"]}px;width:{b["w"]}px;height:{b["h"]}px">'
                     f'<span class="mp-band-label">{esc(labels.get(b["key"]) or b["key"].title())}</span></div>')
    boxes = []
    for i, n in f["nodes"].items():
        c = lay["cards"][i]
        href = n.get("href") or code_href(n) or trace_href
        cls = "mp-box" + (" mp-focal" if i == focal else "") + (" mp-table" if n["kind"] == "Table" else "")
        name = "<br>".join(esc(l) for l in c["lines"])
        boxes.append(
            f'<a class="{cls}" href="{esc(href)}" data-node="{esc(slug)}--{esc(i)}" '
            f'{(" data-group=" + chr(34) + esc(n["group"]) + chr(34)) if n.get("group") else ""}'
            f'data-kind="{esc(n["kind"])}" data-name="{esc(n["title"])}" title="{esc(n["title"])}" '
            f'data-desc="{esc(_first_sentence(n.get("summary")))}" data-code="{esc(code_href(n))}" '
            f'style="left:{c["x"]}px;top:{c["y"]}px;width:{c["w"]}px;height:{c["h"]}px">'
            f'<span class="mp-kind">{esc(n["kind"])}</span><span class="mp-name">{name}</span>'
            f'{shot_for(n)}</a>')
    edges = []
    for r in lay["routes"]:
        e = f["edges"][r["i"]]
        label = f'From {f["nodes"][e["from"]]["title"]} to {f["nodes"][e["to"]]["title"]}, {e["verb"]}'
        edges.append(f'<path class="mp-edge" d="{ml.rounded(r["pts"])}" marker-end="url(#mp-arrow-{esc(slug)})" '
                     f'data-from="{esc(slug)}--{esc(e["from"])}" data-to="{esc(slug)}--{esc(e["to"])}">'
                     f'<title>{esc(label)}</title></path>')
    svg = (f'<svg class="mp-edges" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
           f'aria-label="{esc(f["title"])} connections"><defs><marker id="mp-arrow-{esc(slug)}" '
           f'orient="auto" markerWidth="6" markerHeight="6" refX="5" refY="3">'
           f'<path d="M0 0 L6 3 L0 6 Z" fill="currentColor"/></marker></defs>{"".join(edges)}</svg>')
    return (f'<div class="mp-canvas"{anchor} style="width:{w}px;height:{h}px">'
            f'{"".join(parts)}{svg}{"".join(boxes)}</div>')


COLLAPSE_MIN = 6  # functions of one file in one runtime before they fold into a single box


def _collapse(f, band_of, expand=None):
    """A service (one file) with many functions folds to one box with its count. Returns
    (feature, band_of, groups{gid: [member ids]}); `expand` is the group id left open."""
    by = {}
    for i, n in f["nodes"].items():
        if n["kind"] == "Function" and n.get("file"):
            by.setdefault((band_of[i], n["file"]), []).append(i)
    groups = {}
    for (b, fl), ids in by.items():
        if len(ids) >= COLLAPSE_MIN:
            groups[f"svc:{fl}"] = ids
    if not groups:
        return f, band_of, {}
    gid = {i: g for g, ids in groups.items() for i in ids}
    shut = {g: ids for g, ids in groups.items() if g != expand}
    gid = {i: g for g, ids in shut.items() for i in ids}
    nodes = {}
    for i, n in f["nodes"].items():
        if i in gid:
            g = gid[i]
            if g not in nodes:
                nodes[g] = dict(n, id=g, title=f'{str(n["file"]).rsplit("/", 1)[-1]} ({len(shut[g])} functions)',
                                kind="Service", summary=f'{len(shut[g])} functions in {n["file"]}. Click to expand.',
                                symbol=None, table=False, group=g, count=len(shut[g]),
                                rank=min(f["nodes"][m]["rank"] for m in shut[g]),
                                row=min(f["nodes"][m]["row"] for m in shut[g]))
        else:
            nodes[i] = n
    seen, edges = set(), []
    for e in f["edges"]:
        a, b = gid.get(e["from"], e["from"]), gid.get(e["to"], e["to"])
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            edges.append(dict(e, **{"from": a, "to": b}))
    bo = {i: (band_of[shut[i][0]] if i in shut else band_of[i]) for i in nodes}
    return dict(f, nodes=nodes, edges=edges), bo, groups


def _diagram(f, labels, zones, code_href, trace_href, shot_for=lambda n: ""):
    esc, slug = escape, f["slug"]
    bands, band_of = _band_order(f, labels, zones)
    focal = next((i for i in f["entries"] if i in f["nodes"]), next(iter(f["nodes"])))
    cf, cb, groups = _collapse(f, band_of)
    focal_c = focal if focal in cf["nodes"] else next(iter(cf["nodes"]))
    html = _canvas(cf, bands, cb, labels, focal_c, code_href, trace_href, shot_for)
    if groups:  # alternates with one service opened; the viewer swaps them on click
        alts = []
        for g in groups:
            ef, eb, _ = _collapse(f, band_of, expand=g)
            alts.append(f'<div class="mp-variant" data-expand="{esc(g)}" hidden>'
                        '<button type="button" class="mp-collapse" data-collapse>Collapse '
                        + esc(g[4:].rsplit("/", 1)[-1]) + '</button>'
                        + _canvas(ef, bands, eb, labels, focal, code_href, trace_href, shot_for) + "</div>")
        html = f'<div class="mp-variant" data-expand="">{html}</div>' + "".join(alts)
    unused = [labels[k] for k in labels if k not in bands and k not in ("browser", "external")]
    note = (f'<p class="mp-unused">{esc(", ".join(unused))}: not used by this feature</p>' if unused else "")
    return f'{html}{note}', focal


def _panel(n, code, wiki, trace) -> str:
    esc = escape
    links = (f'<a data-act="code" href="{esc(code)}">Open code</a>' if code else "") + \
            (f'<a data-act="wiki" href="{esc(wiki)}">Wiki</a>' if wiki else "") + \
            f'<a data-act="trace" href="{esc(trace)}">Trace from here</a>'
    return (f'<div class="mp-kicker">Selected · <span data-p="kind">{esc(n["kind"].lower())}</span></div>'
            f'<b data-p="name">{esc(n["title"])}</b>'
            f'<span data-p="desc">{esc(_first_sentence(n.get("summary")))}</span>'
            f'<span class="mp-links">{links}</span>')


def render_map_page(project: str, graphs: dict, vault=None, targets_yaml=None, only=None) -> str:
    """The Map pages (#176, per project since #202). only=None: the index, a picker linking to one page
    per feature; only=<slug>: that feature alone (<project>/map/<slug>.html)."""
    esc = escape
    labels, zones, github = _runtime_labels(project, targets_yaml)
    meta = _features_meta(vault, project) if vault is not None else {}
    feats = {}
    for s, g in graphs.items():
        f = build_feature(s, g, include_reads=True)
        f["entries"] = [i for i in (g.get("entry_points") or []) if i in f["nodes"]]
        for n in f["nodes"].values():
            n["kind"] = box_kind(n, f["entries"])
        feats[s] = f
    shared = {}
    for s, f in feats.items():
        for n in f["nodes"].values():
            shared.setdefault(_share_key(n), set()).add(s)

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
    def shot_for(n):
        """Hover/focus preview of the screen a Screen box stands for; empty when never captured."""
        if n.get("kind") != "Screen" or vault is None:
            return ""
        try:
            import features_page
            shot = features_page.screen_capture(vault, project, n.get("file") or n.get("title") or "")
        except Exception:
            shot = None
        return (f'<img class="mp-shot" src="../../{esc(shot)}" alt="Screenshot of {esc(n["title"])}" loading="lazy">'
                if shot else "")
    main = []
    for s, f in feats.items():
        if only is None or s != only:
            continue
        def code_href(n):
            if github and n.get("file"):
                ln = f'#L{n["line_start"]}' if n.get("line_start") else ""
                return f'https://github.com/{github}/blob/HEAD/{n["file"]}{ln}'
            return ""
        trace_href = project_url(project, "trace", s, rel_to=f"{project}/map/{s}.html")
        wiki = ""
        for sub in ("wiki", "atlas"):
            if vault is not None and (Path(vault) / "projects" / project / sub / f"{s}.md").is_file():
                wiki = project_url(project, "wiki", s, rel_to=f"{project}/map/{s}.html") if sub == "wiki" else f"../../notes/projects/{project}/{sub}/{s}.html"
                break
        diagram, focal = _diagram(f, labels, zones, code_href, trace_href, shot_for)
        chips = [f'<a class="mp-chip" href="{esc(o)}.html">{esc(n["title"])} → {esc(feats[o]["title"])}</a>'
                 for n in f["nodes"].values() for o in sorted(shared[_share_key(n)] - {s})]
        also = "".join(chips) or '<span class="mp-muted">No box here is used by another feature.</span>'
        main.append(
            f'<section class="mp-feature" id="feature-{esc(s)}" data-mp-feature="{esc(s)}">'
            f'<header class="mp-head"><div><div class="mp-kicker">Map · {esc(area_of(s))}</div>'
            f'<h2>{esc(f["title"])}</h2></div>'
            '<div role="group" aria-label="View" class="mp-switch">'
            '<button type="button" data-view="all" aria-pressed="true">Whole feature</button>'
            '<button type="button" data-view="focus" aria-pressed="false">Focus on selected</button>'
            '</div></header>'
            f'<figure class="map-diagram mp-diagram" data-map="{esc(s)}">{diagram}</figure>'
            '<div class="mp-panels"><section class="mp-selected" aria-label="Selected box" '
            f'data-wiki="{esc(wiki)}" data-trace="{esc(trace_href)}">'
            f'{_panel(f["nodes"][focal], code_href(f["nodes"][focal]), wiki, trace_href)}</section>'
            '<section class="mp-also" aria-label="Also part of"><b>Also part of</b>'
            '<span class="mp-muted">Boxes here that other features use too.</span>'
            f'<span class="mp-chips">{also}</span></section></div></section>')
    if only is None:
        intro = ('<p class="mp-muted">Pick a feature to see its map, one feature per page.</p>'
                 if feats else "")
        return (f'<section class="map-view mp" data-mp><h1 class="mp-title">Map — {esc(project)}</h1>{intro}'
                f'<div class="mp-layout">{"".join(side)}<div class="mp-main"></div></div></section>')
    return (f'<section class="map-view mp" data-mp><p><a href="index.html">← Map — {esc(project)}</a></p>'
            f'<div class="mp-layout">{"".join(side)}<div class="mp-main">{"".join(main)}</div></div></section>')


def render_map_empty(project: str) -> str:
    esc = escape
    return (f'<section class="map-view mp"><h1 class="mp-title">Map — {esc(project)}</h1><div class="empty-state">'
            f'No map for <strong>{esc(project)}</strong> yet. The map is drawn from the feature graphs, so confirm '
            f'features, then run <code>python3 trace_graph.py {esc(project)} &lt;feature-id&gt;</code> '
            f'or Resync {esc(project)}.</div></section>')


def generate(vault, project, out) -> Path | None:
    graphs = load_graphs(vault, project)
    if not graphs:
        return None
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_map_page(project, graphs, vault))
    return out


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    p = generate(a[1] if len(a) > 1 else "vault", a[0], a[2] if len(a) > 2 else "map.html")
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
