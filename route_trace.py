"""route_trace.py — the API routes that reach a feature, found by following calls in the code index (#321).

A route reaches the feature when its handler's body calls a function the feature drew. Pure: reads the
code index dict, no I/O, no LLM.
"""
import re


def _fid(s: str) -> str:
    return "route:" + re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def routes_reaching(graph: dict, index: dict) -> list:
    """-> [{id, method, path, file, line, calls: [feature node ids]}], in path order."""
    py = (index or {}).get("python") or {}
    mods, routes = py.get("modules") or {}, py.get("routes") or []
    target = {}
    for n in graph.get("nodes") or []:
        if n.get("file") and n.get("symbol"):
            target[f"{n['file']}::{n['symbol']}"] = n["id"]
    out = []
    for rt in routes:
        mod = mods.get(rt.get("file")) or {}
        fn = next((f for f in mod.get("functions") or [] if f.get("name") == rt.get("handler")
                   and f.get("line") == rt.get("line") or f.get("name") == rt.get("handler")
                   and f.get("line", 0) <= rt.get("line", 0) + 3 and f.get("end_line", 0) >= rt.get("line", 0)), None)
        if not fn:
            continue
        lo, hi = fn.get("line", 0), fn.get("end_line", fn.get("line", 0))
        hit = []
        for c in mod.get("calls") or []:
            nid = target.get(c.get("resolved"))
            if nid and lo <= c.get("line", 0) <= hi and nid not in hit:
                hit.append(nid)
        if hit:
            out.append({"id": _fid(f"{rt['method']} {rt['path']}"), "method": rt["method"], "path": rt["path"],
                        "file": rt["file"], "line": rt["line"], "calls": hit})
    return sorted(out, key=lambda r: (r["path"], r["method"]))


def with_routes(graph: dict, index: dict) -> dict:
    """A copy of the graph with the reaching routes added as api nodes plus a calls edge each."""
    rs = routes_reaching(graph, index)
    if not rs:
        return graph
    have = {n["id"] for n in graph.get("nodes") or []}
    nodes, edges = list(graph.get("nodes") or []), list(graph.get("edges") or [])
    for r in rs:
        if r["id"] in have:
            continue
        nodes.append({"id": r["id"], "type": "api", "title": f"{r['method']} {r['path']}", "file": r["file"],
                      "symbol": None, "line_start": r["line"], "runtime": "render", "reads": [], "writes": []})
        edges += [{"from": r["id"], "to": t, "kind": "calls"} for t in r["calls"]]
    return dict(graph, nodes=nodes, edges=edges)
