"""map_view.py — Map view (#133): one feature at a time.

Reads vault/projects/<target>/features/*.json graphs and writes
site/map/index.html. Each feature is a left-to-right diagram (columns = step
rank, rows ordered by barycentre sweeps to minimise crossings), nodes carry a
typed tag (FEATURE, API, PY, DB, EXT) instead of coloured borders, edges carry
a verb. Written tables (node `writes`) become DB nodes.

Works with JS off: every feature is a static SVG plus a node list whose detail
(plain-words summary, neighbours as jump links, "Also part of") is in the HTML.
lookout.js only adds tabs and focus mode over that markup.
"""
import json
import sys
from html import escape
from pathlib import Path

TAGS = {"ui": "FEATURE", "job": "FEATURE", "api": "API", "python": "PY",
        "llm": "EXT", "external": "EXT", "db": "DB"}
VERBS = {"calls": "calls", "triggers": "triggers", "reads": "reads", "writes": "writes"}
NODE_W, NODE_H, COL_GAP, ROW_GAP, PAD = 200, 44, 90, 18, 20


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


def build_feature(slug: str, g: dict) -> dict:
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
        for t in n.get("writes") or []:
            tid = f"table:{t}"
            if tid not in nodes:
                nodes[tid] = {"id": tid, "type": "db", "title": t, "tag": "DB", "table": True,
                              "summary": f"Table {t}, written by this feature.", "runtime": ""}
            edges.append({"from": n["id"], "to": tid, "verb": "writes"})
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
    ns = f["nodes"]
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
        t = n["title"] if len(n["title"]) <= 24 else n["title"][:23] + "…"
        p.append(f'<g class="map-node" id="{escape(uid)}--{escape(i)}-svg" '
                 f'data-node="{escape(uid)}--{escape(i)}" tabindex="0">'
                 f'<rect x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" rx="6" '
                 f'fill="none" stroke="currentColor"/>'
                 f'<text x="{x + 8}" y="{y + 17}" font-size="10" font-weight="700">{n["tag"]}</text>'
                 f'<text x="{x + 8}" y="{y + 34}" font-size="12">{escape(t)}</text></g>')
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


def generate(vault, project, out) -> Path | None:
    graphs = load_graphs(vault, project)
    if not graphs:
        return None
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_map_html(project, graphs))
    return out


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    p = generate(a[1] if len(a) > 1 else "vault", a[0], a[2] if len(a) > 2 else "map.html")
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
