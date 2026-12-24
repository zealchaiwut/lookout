"""screen_diagrams.py — screen diagrams from the screens map (#132).

For each frontend page in the code index `screens` map: page -> scripts -> API
routes -> handlers -> tables, drawn with diagram_render (#131). A page with
several sub-views (perf-coach Training: Week, Log, Trends) gets one diagram per
sub-view plus an overview of view -> API group -> table. A node that reaches an
LLM call site is an `llm` node (the accent); the page marks it in the legend.

Sub-views come from `views` ({name: [script basename, ...]}, configured per
screen under `screen_views` in targets.yaml); without it each script that makes
API calls is its own view.

HTML output is complete with JS off: each diagram is followed by a static
legend and a node list holding file, line and role. lookout.js only reveals
the matching list entry when a node is clicked.

Usage: python3 screen_diagrams.py <target> [--vault D] [--targets-yaml F]
           [--repo DIR] [--out DIR]
"""
import argparse
import ast
import json
import re
import sys
from html import escape
from pathlib import Path

import diagram_render as dr
import wiki_sections as ws

REPO_ROOT = Path(__file__).parent
HOPS = 1
RUNTIME_LABELS = {"browser": "Browser", "render": "Backend", "neon": "Database"}


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def api_group(path: str) -> str:
    parts = [p for p in path.split("/") if p and p != "api" and not p.startswith("{")]
    return parts[0] if parts else "root"


def _names(repo, mods, ref, cache) -> set:
    f = ws._func(mods, ref)
    node = ws._fn_node(repo, ref.split("::")[0], f, cache) if f and repo is not None else None
    if node is None:
        return set()
    return {x.id for x in ast.walk(node) if isinstance(x, ast.Name)}


def _handler_facts(index, repo, ref, cache):
    """(tables, llm_site) reachable from a handler within HOPS calls."""
    py = index.get("python") or {}
    mods = py.get("modules") or {}
    models = {m["class"]: m for m in py.get("models") or []}
    llm_by_file = {}
    for s in py.get("llm_call_sites") or []:
        llm_by_file.setdefault(s["file"], s)
    tables, llm = {}, None
    linked = {}  # function -> {table: (access set, file, line)} from the code index (#292)
    for l in py.get("table_links") or []:
        e = linked.setdefault(l["function"], {}).setdefault(l["table"], [set(), l["file"], l["line"]])
        e[0].add(l["access"])
    for fn in sorted(ws.closure(mods, {ref}, HOPS)):
        for n in _names(repo, mods, fn, cache) & set(models):
            tables[models[n]["table"]] = models[n]
        for t, (acc, f, ln) in linked.get(fn, {}).items():
            tables.setdefault(t, {"file": f, "line": ln, "access": sorted(acc)})
        file = fn.split("::")[0]
        if llm is None and file in llm_by_file and not file.startswith("tests/"):
            llm = llm_by_file[file]
    return tables, llm


def _view_map(screen, views):
    if views:
        return views
    out = {}
    for c in screen.get("api_calls") or []:
        out.setdefault(Path(c["file"]).stem, [Path(c["file"]).name])
    return out


def build_screen(screen: dict, index: dict, repo=None, views=None) -> dict:
    """{screen, views: {name: graph}, overview: graph|None, nodes: {id: info}}"""
    cache = {}
    vmap = _view_map(screen, views)
    page = screen["screen"]
    info = {}
    view_graphs, ov_nodes, ov_edges = {}, {}, {}

    def add(g, nid, title, typ, runtime, file=None, line=None, role=""):
        if nid not in {n["id"] for n in g["nodes"]}:
            g["nodes"].append({"id": nid, "title": title, "type": typ, "runtime": runtime,
                               "file": file, "line_start": line, "summary": role})
        info.setdefault(nid, {"title": title, "file": file, "line": line, "role": role})

    ov = {"title": f"{page} — overview", "entry_points": ["page"], "nodes": [], "edges": []}
    add(ov, "page", Path(page).name, "page", "browser", page, 1, "Frontend page")
    for view, scripts in vmap.items():
        calls = [c for c in screen.get("api_calls") or []
                 if Path(c["file"]).name in scripts and c.get("route")]
        g = {"title": f"{view}", "entry_points": ["page"], "nodes": [], "edges": []}
        add(g, "page", Path(page).name, "page", "browser", page, 1, "Frontend page")
        vid = f"view:{view}"
        add(ov, vid, view, "group", "browser", None, None, f"Sub-view {view}")
        ov["edges"].append({"from": "page", "to": vid})
        for c in calls:
            r = c["route"]
            sid = f"js:{Path(c['file']).name}"
            rid = f"rt:{r['method']} {r['path']}"
            hid = f"h:{r['handler']}"
            add(g, sid, Path(c["file"]).name, "script", "browser", c["file"], c["line"],
                f"Script calling {c['method']} {c['path']}")
            add(g, rid, f"{r['method']} {r['path']}", "api", "render", r["file"], None,
                "API route")
            add(g, hid, r["handler"], "python", "render", r["file"], None,
                f"Handler of {r['method']} {r['path']}")
            g["edges"] += [{"from": "page", "to": sid},
                           {"from": sid, "to": rid, "label": c["method"]},
                           {"from": rid, "to": hid}]
            ref = f"{r['file']}::{r['handler']}"
            tables, llm = _handler_facts(index, repo, ref, cache)
            gid = f"api:{api_group(r['path'])}"
            add(ov, gid, api_group(r["path"]), "api", "render", None, None,
                f"API group /api/{api_group(r['path'])}")
            ov["edges"].append({"from": vid, "to": gid})
            if llm:
                lid = f"llm:{Path(llm['file']).stem}"
                add(g, lid, Path(llm["file"]).stem, "llm", "external", llm["file"],
                    llm["line"], f"LLM call ({llm.get('call', '')})")
                g["edges"].append({"from": hid, "to": lid})
            for t, m in tables.items():
                tid = f"tbl:{t}"
                add(g, tid, t, "db", "neon", m["file"], m["line"], f"Table {t}")
                add(ov, tid, t, "db", "neon", m["file"], m["line"], f"Table {t}")
                acc = "/".join(m.get("access") or [])
                g["edges"].append({"from": hid, "to": tid, **({"label": acc} if acc else {})})
                ov["edges"].append({"from": gid, "to": tid})
        for k in ("edges",):
            seen, uniq = set(), []
            for e in g[k]:
                if (e["from"], e["to"]) not in seen:
                    seen.add((e["from"], e["to"]))
                    uniq.append(e)
            g[k] = uniq
        view_graphs[view] = g
    seen, uniq = set(), []
    for e in ov["edges"]:
        if (e["from"], e["to"]) not in seen:
            seen.add((e["from"], e["to"]))
            uniq.append(e)
    ov["edges"] = uniq
    return {"screen": page, "views": view_graphs, "overview": ov if view_graphs else None,
            "nodes": info}


def render_screen_html(built: dict, runtimes=None) -> str:
    runtimes = dict(RUNTIME_LABELS, **(runtimes or {}))
    runtimes.setdefault("external", "LLM provider")
    out = [f'<section class="screen-diagrams" id="screen-{_slug(built["screen"])}">',
           f'<h2>{escape(built["screen"])}</h2>',
           '<ul class="legend"><li>Dashed boxes: runtime zones</li>'
           '<li>Accent box: LLM node</li>'
           '<li>Arrows: calls, labelled with the HTTP method</li></ul>']
    parts = []
    if built["overview"]:
        parts.append(("Overview", built["overview"]))
    parts += list(built["views"].items())
    for name, g in parts:
        for d in dr.render_diagrams(g, runtimes):
            llm = [n["title"] for n in g["nodes"] if n.get("type") == "llm"]
            out.append(f'<figure data-diagram="{escape(_slug(name + d["name"]))}">'
                       f'<figcaption>{escape(name)}'
                       + (f' — LLM node: {escape(", ".join(llm))}' if llm else "")
                       + f'</figcaption>{d["svg"]}<ul class="node-list">')
            for n in g["nodes"]:
                i = built["nodes"].get(n["id"], {})
                loc = f'{i.get("file")}:{i.get("line")}' if i.get("file") and i.get("line") \
                    else (i.get("file") or "")
                out.append(f'<li data-node="{escape(n["id"])}"><strong>{escape(n["title"])}</strong>'
                           f' — {escape(i.get("role") or "")}'
                           + (f' <code>{escape(loc)}</code>' if loc else "") + '</li>')
            out.append("</ul></figure>")
    out.append("</section>")
    return "\n".join(out)


def generate(target, vault, repo=None, targets_yaml=None, out=None):
    import classify_graph
    import feature_catalog
    import yaml
    vault = Path(vault)
    index = feature_catalog.latest_code_index(vault, target)
    if index is None:
        from extractors.registry import run_adapters
        index = run_adapters(repo)
    ty = targets_yaml or REPO_ROOT / "targets.yaml"
    cfg = (yaml.safe_load(Path(ty).read_text()).get("targets") or {}).get(target) or {}
    views = cfg.get("screen_views") or {}
    runtimes = {k: v for k, v in classify_graph.load_runtimes(target, ty).items()
                if not any(c in k for c in ("/", "*", "."))}
    out = Path(out or vault / "projects" / target / "screens")
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for s in index.get("screens") or []:
        if not any(c.get("route") for c in s.get("api_calls") or []):
            continue
        built = build_screen(s, index, Path(repo) if repo else None, views.get(s["screen"]))
        p = out / f"{_slug(s['screen'])}.html"
        p.write_text(render_screen_html(built, runtimes))
        written.append(p)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--targets-yaml")
    ap.add_argument("--repo")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    for p in generate(a.target, a.vault, a.repo, a.targets_yaml, a.out):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
