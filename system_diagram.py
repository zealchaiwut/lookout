"""system_diagram.py — the per-project System diagram (#175).

One zone per runtime from targets.yaml (browser, web service, database, worker,
external), boxes for the main parts from the code index (screens group, API
service, database tables, worker jobs, external LLM provider) and arrows for
calls. Rendered with diagram_render, so the geometry lint and the overview plus
detail split above 9 boxes apply unchanged. A project without runtimes gets a
single "System" zone.

Usage: python3 system_diagram.py <target> [--vault D] [--targets-yaml F] [--out DIR]
Renders, lints, optionally writes SVGs, exits 1 on any lint failure.
"""
import argparse
import sys
from pathlib import Path

import diagram_render as dr
import project_home as ph

REPO_ROOT = Path(__file__).parent
SINGLE = "system"


def _zones(runtimes: dict) -> dict:
    """{kind: zone key}: runtime keys classified like the project home strip."""
    out = {}
    for k, v in (runtimes or {}).items():
        if not isinstance(v, str):
            continue
        if "*" in str(k) or "/" in str(k):
            if v == "browser":
                out.setdefault("browser", "browser")
            continue
        kind = "external" if k == "external" else ph._kind_of(str(k), v)
        if kind and kind not in out:
            out[kind] = str(k)
    return out


def build_graph(vault, project, targets_yaml=None) -> dict:
    """-> {graph, runtimes}; graph has no nodes when the code index has nothing."""
    vault = Path(vault)
    cfg = ph._target(project, targets_yaml)
    rt = cfg.get("runtimes") or {}
    zone = _zones(rt if isinstance(rt, dict) else {})
    idx = ph._code_index(vault, project)
    py = idx.get("python") or {}
    labels = {k: v for k, v in (rt.items() if isinstance(rt, dict) else [])
              if isinstance(v, str) and not any(c in k for c in "/*.")}
    labels.setdefault("browser", "Browser")
    labels[SINGLE] = "System"

    def z(kind):
        return zone.get(kind, kind) if zone else SINGLE

    screens = [s for s in idx.get("screens") or [] if s.get("screen")]
    routes = py.get("routes") or []
    tables = list(dict.fromkeys(m["table"] for m in py.get("models") or [] if m.get("table")))
    jobs = list(dict.fromkeys(j["name"] for j in idx.get("jobs") or [] if j.get("name")))
    llm = py.get("llm_call_sites") or []
    queue = any(Path(m).stem == "job_queue" for m in py.get("modules") or {})

    nodes, edges = [], []

    def add(nid, title, typ, kind, summary):
        nodes.append({"id": nid, "title": title, "type": typ, "runtime": z(kind), "summary": summary})

    if screens:
        n = len(screens)
        add("screens", f"{n} screen{'s' * (n != 1)}", "page", "browser",
            "Pages: " + ph._more([str(s["screen"]).rsplit("/", 1)[-1] for s in screens]))
    if routes or tables or llm or queue:
        g = len({ph._api_group(r.get("path", "")) for r in routes})
        add("api", "API service", "api", "web", f"{len(routes)} routes in {g} API group{'s' * (g != 1)}")
    for t in tables:
        add(f"tbl:{t}", t, "db", "database", f"Table {t}")
    for j in jobs:
        add(f"job:{j}", j, "python", "worker", f"Job {j}")
    if llm:
        add("llm", "LLM provider", "llm", "external", "Model calls from the API service")

    ids = {n["id"] for n in nodes}
    if "screens" in ids and "api" in ids:
        edges.append({"from": "screens", "to": "api", "label": "calls"})
    for t in tables:
        if "api" in ids:
            edges.append({"from": "api", "to": f"tbl:{t}", "label": "reads/writes"})
    if "llm" in ids:
        edges.append({"from": "api", "to": "llm", "label": "calls"})
    if queue and jobs:
        edges.append({"from": "api", "to": f"job:{jobs[0]}", "label": "job_queue"})
    for j in jobs:  # jobs write to the same database
        for t in tables[:1]:
            if queue and j == jobs[0]:
                edges.append({"from": f"job:{j}", "to": f"tbl:{t}", "label": "writes"})
    graph = {"title": f"{project} — system", "entry_points": ["screens" if "screens" in ids else "api"],
             "nodes": nodes, "edges": edges}
    return {"graph": graph, "runtimes": labels}


def render(vault, project, targets_yaml=None) -> list:
    """[{kind, name, title, nodes, svg}] — empty when there is nothing to draw."""
    b = build_graph(vault, project, targets_yaml)
    if not b["graph"]["nodes"]:
        return []
    return dr.render_diagrams(b["graph"], b["runtimes"])


def render_html(vault, project, targets_yaml=None) -> str:
    parts = render(vault, project, targets_yaml)
    if not parts:
        return "<p>No runtimes or code index entries to draw yet.</p>"
    return "".join(f'<figure data-diagram="system-{p["name"]}"><figcaption>{p["title"]}</figcaption>'
                   f'{p["svg"]}</figure>' for p in parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--targets-yaml", default=str(REPO_ROOT / "targets.yaml"))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    bad = 0
    for p in render(a.vault, a.target, a.targets_yaml):
        fails = dr.lint_svg(p["svg"])
        bad += len(fails)
        print(f"{p['name']}: {p['nodes']} nodes, {len(fails)} lint failure(s)")
        for f in fails:
            print(f"  {f}")
        if a.out:
            Path(a.out).mkdir(parents=True, exist_ok=True)
            (Path(a.out) / f"system-{p['name']}.svg").write_text(p["svg"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
