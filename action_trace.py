"""action_trace.py — the actions that start a feature, with their ordered steps (#328).

An action is one thing a person does in the app (or a job that runs by itself):
a page control in the frontend -> API route -> functions. For each feature this
module lists its actions and, per action, the ordered steps with file:line, the
tables each step reads and writes, and one plain sentence per step.

Pure: reads the feature graph and the code index (frontend `screens` and python
`routes`/`modules`), no I/O, no LLM. Sentences are the node summaries the
existing trace pass already wrote; a caller may pass `sentences` {node id: text}
(a stubbed LLM answer) to override them.

Stored by `generate()` as vault/projects/<project>/actions/<feature>.json.
"""
import json
import re
from pathlib import Path

import route_trace

MAX_DEPTH = 2          # callee levels below the first function an action reaches
MAX_STEPS = 12
NO_SCREEN = "Screen not linked yet"


def _segs(path: str) -> list:
    return ["*" if s.startswith("{") else s for s in (path or "").strip("/").split("/") if s]


def _same_path(call_path: str, route_path: str) -> bool:
    a, b = _segs(call_path.split("?")[0]), _segs(route_path)
    if a and a[0] == "api" and not (b and b[0] == "api"):
        a = a[1:]
    if b and b[0] == "api" and not (a and a[0] == "api"):
        b = b[1:]
    if len(a) != len(b):
        return False
    return all(x == y or "*" in (x, y) for x, y in zip(a, b))


def _human(name: str) -> str:
    words = re.sub(r"[_\W]+", " ", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name or "")).strip().lower()
    return words


def _page(screen: str) -> str:
    stem = Path(screen).name.rsplit(".", 1)[0]
    return _human(re.sub(r"^v\d+-", "", stem)).capitalize()


def find_screen_call(index: dict, method: str, path: str):
    """The page control that calls this route: {screen, function, file, line} or None."""
    calls = []
    for s in (index or {}).get("screens") or []:
        for c in s.get("api_calls") or []:
            calls.append((s.get("screen"), c))
    for c in (index or {}).get("unmatched_calls") or []:
        calls.append((c.get("screen"), c))
    hits = [(sc, c) for sc, c in calls if sc and (c.get("method") or "").upper() == method.upper()
            and _same_path(c.get("path") or "", path)]
    if not hits:
        return None
    sc, c = sorted(hits, key=lambda h: (h[1].get("file") or "", h[1].get("line") or 0, h[0]))[0]
    return {"screen": sc, "function": c.get("function"), "file": c.get("file"), "line": c.get("line")}


def _walk(roots, out_edges, nodes):
    order, seen = [], set()

    def go(i, d):
        if i in seen or i not in nodes or len(order) >= MAX_STEPS:
            return
        seen.add(i)
        order.append(i)
        if d < MAX_DEPTH:
            for c in out_edges.get(i, []):
                go(c, d + 1)
    for r in roots:
        go(r, 0)
    return order


def _fn_step(n, sentences):
    return {"kind": "job" if n.get("type") == "job" else "function", "node": n["id"],
            "title": n.get("title") or n["id"], "symbol": n.get("symbol"), "file": n.get("file"),
            "line": n.get("line_start"),
            "reads": list(n.get("reads") or []), "writes": list(n.get("writes") or []),
            "sentence": (sentences or {}).get(n["id"]) or n.get("summary") or n.get("title") or ""}


def actions_for(graph: dict, index: dict, sentences: dict = None, names: dict = None) -> list:
    """-> [{id, name, starts, screen, screen_note, steps:[{n, kind, ...}]}]. Routes first (path order), then jobs."""
    nodes = {n["id"]: n for n in graph.get("nodes") or []}
    out_edges = {}
    for e in graph.get("edges") or []:
        if e.get("from") in nodes and e.get("to") in nodes and e["from"] != e["to"]:
            out_edges.setdefault(e["from"], []).append(e["to"])
    actions = []
    for rt in route_trace.routes_reaching(graph, index):
        ids = _walk(rt["calls"], out_edges, nodes)
        steps = []
        sc = find_screen_call(index, rt["method"], rt["path"])
        if sc:
            steps.append({"kind": "screen", "node": None, "title": _page(sc["screen"]),
                          "symbol": sc["function"], "file": sc["file"], "line": sc["line"],
                          "reads": [], "writes": [],
                          "sentence": f"On the {_page(sc['screen'])} page you use the control that runs "
                                      f"{_human(sc['function'])}." if sc["function"] else
                                      f"You use a control on the {_page(sc['screen'])} page."})
        route_path = rt["path"]
        if sc:   # show the address the page really sends to, when the page names it
            call_paths = [c.get("path") for s in (index or {}).get("screens") or [] for c in s.get("api_calls") or []
                          if s.get("screen") == sc["screen"] and c.get("line") == sc["line"] and c.get("file") == sc["file"]]
            route_path = next((p for p in call_paths if p and _same_path(p, rt["path"])), route_path)
        steps.append({"kind": "route", "node": rt["id"], "title": f"{rt['method']} {route_path}",
                      "symbol": None, "file": rt["file"], "line": rt["line"], "reads": [], "writes": [],
                      "sentence": "The app sends the request to the server." if sc else
                                  "The server receives the request."})
        steps += [_fn_step(nodes[i], sentences) for i in ids]
        for k, s in enumerate(steps, 1):
            s["n"] = k
        aid = rt["id"]
        handler = next((r["handler"] for r in ((index or {}).get("python") or {}).get("routes") or []
                        if r["method"] == rt["method"] and r["path"] == rt["path"] and r["file"] == rt["file"]), "")
        actions.append({"id": aid, "name": (names or {}).get(aid) or _human(handler).capitalize() or rt["path"],
                        "starts": "route", "route": f"{rt['method']} {route_path}",
                        "screen": sc["screen"] if sc else None,
                        "screen_note": None if sc else NO_SCREEN, "steps": steps})
    called = {t for ts in out_edges.values() for t in ts}
    for n in graph.get("nodes") or []:
        if n.get("type") == "job" and n["id"] not in called:
            steps = [_fn_step(nodes[i], sentences) for i in _walk([n["id"]], out_edges, nodes)]
            for k, s in enumerate(steps, 1):
                s["n"] = k
            aid = f"job:{n['id']}"
            actions.append({"id": aid, "name": (names or {}).get(aid) or n.get("title") or n["id"],
                            "starts": "job", "route": None, "screen": None, "screen_note": None, "steps": steps})
    return actions


def _dir(vault, project):
    return Path(vault) / "projects" / project / "actions"


def load(vault, project, slug):
    """Stored actions for a feature, or None."""
    p = _dir(vault, project) / f"{slug}.json"
    try:
        return json.loads(p.read_text())["actions"]
    except (OSError, ValueError, KeyError):
        return None


def generate(vault, project, graphs: dict, index: dict, sentences: dict = None) -> list:
    """Write actions/<feature>.json for every graph; returns the feature ids written."""
    d = _dir(vault, project)
    d.mkdir(parents=True, exist_ok=True)
    done = []
    for slug, g in sorted(graphs.items()):
        acts = actions_for(g, index, (sentences or {}).get(slug))
        (d / f"{slug}.json").write_text(json.dumps({"feature": slug, "actions": acts}, indent=2) + "\n")
        done.append(slug)
    return done


def main(argv=None) -> int:
    import argparse
    import feature_catalog
    import map_view
    ap = argparse.ArgumentParser(description="Write the actions of every feature (#328)")
    ap.add_argument("project")
    ap.add_argument("--vault", default="vault")
    a = ap.parse_args(argv)
    index = feature_catalog.latest_code_index(Path(a.vault), a.project) or {}
    done = generate(a.vault, a.project, map_view.load_graphs(a.vault, a.project), index)
    print(f"wrote actions for {len(done)} features")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
